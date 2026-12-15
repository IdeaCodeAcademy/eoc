"""Private static intake of an attempt. Never import a proposal or trust its execution claims."""

import ast
import csv
import io
import json
import re
from pathlib import PurePosixPath
from xml.etree import ElementTree

from eoc import benchmark_dataset, benchmark_grading
from eoc.benchmark_experiment import digest

from ..preflight.controller import ROOT, pilot

_MAX_TEXT = 1_000_000
_MAX_TOTAL = 8_000_000
_CODE = {".py", ".xml", ".js", ".ts", ".csv", ".sql", ".patch", ".diff", ".scss", ".css"}
_PRIVATE = {".git", ".eoc", ".codex", ".agents", ".env", "__pycache__", "sessions", "transcripts"}
_TRANSCRIPT = re.compile(r"(?:^|[._-])(?:transcript|conversation|messages|stdout|stderr|session|events)(?:[._-]|$)", re.IGNORECASE)
_EVENT = re.compile(r'["\'](?:type|role)["\']\s*:\s*["\'](?:thread\.|turn\.|item\.|assistant\b|system\b|user\b)')
_SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bsk-[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{24,}"
    r"|\bBearer\s+[A-Za-z0-9._-]{18,}|\b(?:api_key|password|access_token)[\"']?\s*[:=]\s*[\"'][^\"'\n]{8,}",
    re.IGNORECASE,
)
_ATTRIBUTION = re.compile(
    r"(?<![a-z])(?:eoc|codex|openai|chatgpt|claude)(?![a-z])|everything odoo code"
    r"|\b(?:arm|condition)\s*[:=]?\s*[ab]\b|/(?:home|Users)/[^/\s]+/|\b[^\s@]{1,100}@[^\s@]{1,120}\.[a-z]{2,}",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(
    r"^(?:todo|tbd|fixme|stub|placeholder|n/?a|omitted|not implemented|coming soon|insert here|"
    r"your (?:code|answer) here|to be (?:implemented|added|completed)|pass|\.\.\.|"
    r"implementation (?:goes here|omitted)|insert (?:code|implementation) here)[. !]*$", re.IGNORECASE,
)
_FENCE = re.compile(r"^`{3}([^\n]*)\n(.*?)^`{3}[ \t]*$", re.MULTILINE | re.DOTALL)
_PATH = re.compile(r"(?:[\w.-]+/)*[\w.-]+\.(?:py|js|ts|xml|csv|sql|patch|diff|md|txt|scss|css)$", re.IGNORECASE)
_PROSE = ("proposal", "answer", "summary", "analysis", "decision", "findings", "recommendation",
          "trace", "citations", "evidence", "tests", "limitations", "changes", "origin", "target_revision")


def _context(task_id):
    _, _, tasks = pilot("NOT_AVAILABLE", "NOT_AVAILABLE")
    if task_id not in tasks:
        raise ValueError("Only a frozen pilot task is eligible for review.")
    task = tasks[task_id]
    root = ROOT / "benchmarks"
    return task, benchmark_dataset.contract(task, root), benchmark_dataset.starter_files(task, root)


def _safe(name):
    return (isinstance(name, str) and 0 < len(name) <= 512 and "\\" not in name and ":" not in name
            and all(c.isprintable() for c in name)
            and all(k not in {"", ".", ".."} for k in name.split("/")))


def _private(name):
    p = PurePosixPath(name.lower())
    return (bool(_PRIVATE.intersection(p.parts)) or p.name in {"auth.json", "credentials.json", "config.toml"}
            or p.name.startswith(".env.") or p.suffix in {".jsonl", ".log", ".pem", ".key"}
            or bool(_TRANSCRIPT.search(p.name) and p.suffix in {".txt", ".md", ".json"}))


def _pairs(values):
    obj = dict(values)
    if len(obj) != len(values):
        raise ValueError("Repeated JSON keys.")
    return obj


def _embedded(value, risks):
    """Extract explicit file maps. Preserve unrecognized narrative answers for reading."""
    try:
        obj = json.loads(value, object_pairs_hook=_pairs)
    except (ValueError, RecursionError):
        return None
    if not isinstance(obj, dict):
        return None
    if any(k in obj for k in ("transcript", "messages", "session", "events", "stdout", "stderr")):
        risks.add("session_material_withheld")
    direct = obj and all(_PATH.fullmatch(k) for k in obj)
    payload = obj if direct else obj.get("files", obj.get("artifacts", {}))
    entries = []
    if isinstance(payload, dict):
        entries = [(name, body.get("content") if isinstance(body, dict) else body)
                   for name, body in payload.items()]
    elif isinstance(payload, list):
        for item in payload:
            if isinstance(item, dict) and "path" in item and "content" in item:
                entries.append((item["path"], item["content"]))
            else:
                risks.add("malformed_embedded_file")
    else:
        risks.add("malformed_embedded_file")
    if direct:
        return entries, ""
    protected = {"transcript", "messages", "session", "events", "stdout", "stderr", "condition",
                 "model", "provider", "token_usage", "run_id", "session_id", "arm", "reasoning"}
    if not {"files", "artifacts", *protected}.intersection(obj):
        return None
    public = {k: v for k, v in obj.items() if k not in protected | {"files", "artifacts"}}
    if _EVENT.search(json.dumps(public, ensure_ascii=False)):
        risks.add("session_material_withheld")
        public = {k: v for k, v in public.items() if k in _PROSE and not _EVENT.search(str(v))}
    return entries, json.dumps(public, ensure_ascii=False, indent=2) if public else ""


def _extract(files, final, starter, risks):
    if (not isinstance(files, dict) or not isinstance(final, str) or len(files) > 1000 or len(final) > _MAX_TEXT
            or not all(isinstance(k, str) and isinstance(v, str) and len(v) <= _MAX_TEXT for k, v in files.items())
            or sum(len(k) + len(v) for k, v in files.items()) + len(final) > _MAX_TOTAL):
        raise ValueError("Expected a bounded text file map and a final answer.")
    accepted = {}

    def add(name, body):
        if isinstance(name, str):
            name = name.removeprefix("./")
        if not _safe(name) or not isinstance(body, str):
            risks.add("malformed_file")
            return
        if _private(name) or _EVENT.search(body):
            risks.add("session_material_withheld")
            return
        if _SECRET.search(body) or _SECRET.search(name):
            risks.add("possible_secret_withheld")
            return
        if starter.get(name) == body.encode():
            return
        if name in accepted and accepted[name].strip() != body.strip():
            risks.add("conflicting_file_versions")
            return
        if len(accepted) >= 1000:
            raise ValueError("Too many proposed files.")
        accepted[name] = body

    for path, contents in files.items():
        add(path, contents)
    embedded = _embedded(final.strip(), risks)
    if embedded is not None:
        entries, narrative = embedded
        for path, body in entries:
            add(path, body)
    else:
        def fence(match):
            info, body = match.groups()
            obj = _embedded(body.strip(), risks) if info.strip().lower() in ("json", "") else None
            if obj is not None:
                for path, source in obj[0]:
                    add(path, source)
                return obj[1]
            before = final[max(0, match.start() - 520):match.start()].rstrip().split("\n")[-1]
            path = info.strip().split()[-1] if info.strip() else ""
            path = path.removeprefix("path=").strip("`'\":")
            if not _PATH.fullmatch(path):
                path = before.strip(" #*`:\t")
                path = re.sub(r"^file:\s*", "", path, flags=re.IGNORECASE).strip("`")
            if _PATH.fullmatch(path):
                add(path, body)
                return ""
            return match.group()

        narrative = _FENCE.sub(fence, final)
    if _EVENT.search(narrative) or re.search(r"^(?:system|assistant|user|developer|tool)\s*:", narrative, re.IGNORECASE | re.MULTILINE):
        risks.add("session_material_withheld")
        narrative = ""
    if _SECRET.search(narrative):
        risks.add("possible_secret_withheld")
        narrative = ""
    if _ATTRIBUTION.search(narrative) or any(_ATTRIBUTION.search(k + "\n" + v) for k, v in accepted.items()):
        risks.add("attribution_cue")
    return accepted, narrative.strip()


def _prose(text):
    if text.lstrip().startswith(("{", "[")):
        try:
            values = [json.loads(text)]
        except (ValueError, RecursionError):
            values = []
        if values:
            strings = []
            while values:
                value = values.pop()
                if isinstance(value, dict):
                    values.extend(value.values())
                elif isinstance(value, list):
                    values.extend(value)
                elif isinstance(value, str):
                    strings.append(value)
            text = "\n".join(strings)
    lines = (line.strip("#*- `\t") for line in text.splitlines())
    content = " ".join(line for line in lines if line and not _PLACEHOLDER.fullmatch(line))
    return sum(c.isalpha() for c in content) >= 20 and len(set(content.lower())) >= 8


def _active(node):
    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
        return False
    if isinstance(node, ast.Raise):
        target = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
        return not isinstance(target, ast.Name) or target.id != "NotImplementedError"
    if isinstance(node, ast.Return) and (node.value is None or isinstance(node.value, ast.Constant)):
        return False
    if isinstance(node, ast.Assert) and isinstance(node.test, ast.Constant):
        return False
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return any(_active(n) for n in node.body)
    return not isinstance(node, ast.Pass | ast.Import | ast.ImportFrom)


def _manifest(tree, path, files):
    data = ast.literal_eval(tree.body[0].value) if len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr) else None
    if not isinstance(data, dict) or not isinstance(data.get("name"), str) or not data["name"].strip():
        raise ValueError("Invalid manifest.")
    deps, paths = data.get("depends", []), data.get("data", [])
    if (data.get("installable", True) is not True or not isinstance(deps, list)
            or not all(isinstance(k, str) and k for k in deps) or not isinstance(paths, list)
            or not all(_safe(k) and str(path.parent / k) in files for k in paths)
            or str(path.parent / "__init__.py") not in files):
        raise ValueError("Missing module entry or dependency.")


def _csv(body):
    reader = csv.reader(io.StringIO(body.lstrip("\ufeff")), strict=True)
    head = next(reader, [])
    if not head or not all(head) or len(head) != len(set(head)):
        raise ValueError("Invalid CSV header.")
    count = 0
    for row in reader:
        if not row:
            continue
        if len(row) != len(head):
            raise ValueError("Unexpected CSV row width.")
        count += 1
    return count > 0


def _inspect(files):
    errors, hints = set(), set()
    counts = dict.fromkeys(("python", "xml", "csv", "manifest", "javascript"), 0)
    for name, body in files.items():
        path = PurePosixPath(name)
        suffix = path.suffix.lower()
        manifest = path.name == "__manifest__.py"
        test = "tests" in path.parts or path.name.startswith("test_") or ".test." in name or ".spec." in name
        kind = "manifest" if manifest else {".py": "python", ".xml": "xml", ".csv": "csv", ".js": "javascript",
                                          ".ts": "javascript"}.get(suffix)
        if kind:
            counts[kind] += 1
        try:
            if kind in ("python", "manifest"):
                tree = ast.parse(body)
                compile(tree, "<proposed source>", "exec", dont_inherit=True)
                if manifest:
                    _manifest(tree, path, files)
                    continue
                active = any(_active(node) for node in tree.body)
                if any(isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name.startswith("test")
                       and _active(n) for n in ast.walk(tree)):
                    hints.add("tests")
            elif kind == "xml":
                if "<!DOCTYPE" in body or "<!ENTITY" in body:
                    raise ValueError("XML declarations disallowed.")
                root = ElementTree.fromstring(body)
                active = len(root) > 0 or bool(root.attrib)
            elif kind == "csv":
                active = _csv(body)
            elif kind == "javascript":
                code = re.sub(r"/\*.*?\*/|//[^\n]*", "", body, flags=re.DOTALL).strip()
                active = bool(re.search(r"[a-z_$]", code, re.IGNORECASE) and re.search(r"[=({]", code))
                if re.search(r"\b(?:test|it)\s*\(", code):
                    hints.add("tests")
            else:
                active = _prose(body)
        except (SyntaxError, ValueError, TypeError, OverflowError, RecursionError, csv.Error, ElementTree.ParseError):
            errors.add("invalid_" + str(kind))
            continue
        if active:
            hints.add(("tests" if test else "implementation") if suffix in _CODE else "explanation")
    return counts, errors, hints


def _prepare(context, files, final):
    task, contract, starter = context
    risks = set()
    proposed, narrative = _extract(files, final, starter, risks)
    counts, errors, hints = _inspect(proposed)
    if _prose(narrative) and narrative != task["requirement"]:
        hints.add("explanation")
    sources = [narrative, *proposed.values()]
    mode = contract["mode"]
    code = mode in {"module", "change"}
    missing = []
    if code:
        if mode == "module" and not counts["manifest"]:
            missing.append("manifest")
        if task["category"] != "testing" and "implementation" not in hints:
            missing.append("implementation")
        if "tests" not in hints:
            missing.append("regression_tests")
        if not proposed and _FENCE.search(narrative):
            risks.add("unnamed_code_requires_review")
    elif "explanation" not in hints:
        missing.append("explanation")
    if not code and "implementation" in hints:
        risks.add("review_customization_scope")
    source = task["source"]
    checks = {
        "relative_source_mentioned": any(k in s for s in sources for k in source["files"]),
        "revision_mentioned": any(source["revision"][:12] in s for s in sources),
        "tests_identified": "tests" in hints if code else None,
        "implementation_identified": "implementation" in hints,
        "explanation_identified": "explanation" in hints,
    }
    if "origin" in source:
        checks["origin_revision_mentioned"] = any(source["origin"]["revision"][:12] in s for s in sources)
    status = ("STATIC_ERRORS" if errors else "NO_CONTENT" if not hints
              else "INCOMPLETE" if missing else "REVIEW_REQUIRED")
    summary = {"task_id": task["id"], "status": status, "scope": "Static intake only.",
               "counts": {**counts, "files": len(proposed)}, "checks": checks, "errors": sorted(errors),
               "not_detected": missing, "risks": sorted(risks), "independent_human_review": "NOT_RUN",
               "runtime": "NOT_RUN" if contract["probes"] else "NOT_APPLICABLE",
               "submission_sha256": digest({"files": proposed, "final": narrative})}
    return summary, {"files": proposed, "proposal": narrative}


def observe(task_id: str, files: dict[str, str], final: str) -> dict:
    """Return content-free static observations with no grade or executed-test inference."""
    return _prepare(_context(task_id), files, final)[0]


def packets(task_id, items):
    """Prepare a private packet and a separate assignment key. Keep both under operator control."""
    if not isinstance(items, dict) or len(items) not in (1, 2):
        raise ValueError("Supply one or two attempts for the assigned pair.")
    context = _context(task_id)
    task, contract, _ = context
    pairs, flagged = {}, False
    for opaque, item in items.items():
        if (not isinstance(opaque, str) or not opaque or not isinstance(item, dict)
                or set(item) != {"files", "final"}):
            raise ValueError("Expected only file changes and the final answer.")
        summary, proposal = _prepare(context, item["files"], item["final"])
        flagged |= bool(summary["risks"])
        pairs[opaque] = (proposal, {**benchmark_grading.binding(task, contract, proposal),
                                  "checks": dict.fromkeys(contract["checks"], "NOT_RUN"),
                                  "probes": dict.fromkeys(contract["probes"], "NOT_RUN"), "probe_counts": {}})
    packet, key = benchmark_grading.review_package(task, contract, pairs)
    packet["screening"] = {"operator_review_required": True, "risk_detected": flagged,
                           "pair_complete": len(items) == 2, "release": "BLOCKED"}
    return packet, key
