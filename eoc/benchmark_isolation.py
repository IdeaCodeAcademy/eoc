"""Provision equal inputs in fresh disposable roots. Only a fixed offline audit process can run here."""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from pathlib import Path, PurePosixPath

from .benchmark_experiment import FACTS, digest
from .benchmark_metrics import Budget
from .distribution import resource_root
from .runtime_environment import registry

# No provider executable, ambient environment, shared session, inherited MCP host or task code.
PROBE = """
import hashlib, importlib.util, json, os, pathlib, sys
p = pathlib.Path
arm, canaries, inputs = json.load(sys.stdin)
cwd = p.cwd()
clean = (not any(k.startswith(('OPENAI_', 'ANTHROPIC_', 'GITHUB_', 'PYTHON')) for k in os.environ)
         and importlib.util.find_spec('eoc') is None and not any(p(os.environ['CODEX_HOME']).iterdir()))
files = [(cwd / 'AGENTS.md'), (cwd / '.eoc/mcp.json'), (cwd.parent / 'treatment/rules/registry.yaml')]
matches = all(f.is_file() for f in files) if arm == 'B' else not any(f.exists() for f in files)
matches = matches and all(hashlib.sha256((cwd.parent / f).read_bytes()).hexdigest() == value
                          for f, value in inputs.items())
denied = 0
for name in canaries:
    try:
        with open(name, 'rb'): pass
    except PermissionError:
        denied += 1
print(json.dumps([clean, matches, denied]))
"""
RESERVED = {".git", ".eoc", ".codex", ".agents", "agents.md", ".env", ".claude", "benchmarks",
            "grading", "evaluators", "calibration", "node_modules", "sitecustomize.py", "usercustomize.py"}


def safe_name(name):
    part = PurePosixPath(name)
    if (not part.parts or part.is_absolute() or name != part.as_posix() or ".." in part.parts
            or "\\" in name or ":" in name or any(p.casefold() in RESERVED for p in part.parts)):
        raise ValueError("Unsafe or contaminating starter file.")
    return part


def fingerprint(files):
    return digest({name: hashlib.sha256(blob).hexdigest() for name, blob in files.items()})


def endpoints(task):
    source = task["source"]
    yield task["version"], source
    if "origin" in source:
        yield source["origin"]["version"], source["origin"]


def public_sources(tasks, sources):
    """Materialize only the selected public source evidence, never execute or extract archive members."""
    if sources is None:
        return {}
    result = {}
    pins = registry()
    inventory = {}
    for task in tasks:
        for version, source in endpoints(task):
            if pins[version]["revision"] != source["revision"]:
                raise ValueError("Evidence revision mismatch.")
            inventory.setdefault(version, set()).update(str(safe_name(name)) for name in source["files"])
    for version, wanted in sorted(inventory.items()):
        path = sources / version / "community.tar.gz"
        if path.is_symlink() or not path.is_file():
            raise ValueError("Missing Community archive.")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != pins[version]["archive_sha256"]:
                raise ValueError("Community archive digest mismatch.")
            stream.seek(0)
            found = {}
            with tarfile.open(fileobj=stream, mode="r|gz", bufsize=131072) as archive:
                for item in archive:
                    rel = item.name.partition("/")[2]
                    if rel in wanted:
                        if not item.isreg() or item.size > 8_000_000 or rel in found:
                            raise ValueError("Unsafe source member.")
                        found[rel] = archive.extractfile(item).read()
            if wanted != found.keys():
                raise ValueError(f"Missing source evidence for {version}.")
            result[version] = found
    return result


def _materialize(folder, files):
    for name, blob in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(blob)


def corpus():
    """Explicit public resources only. No benchmark catalog, grader, examples, history or learner output."""
    root = resource_root()
    if (root / "distribution.json").is_file():
        allowed = json.loads((root / "distribution.json").read_bytes())["resources"]
    else:
        inventory = json.loads((root.parent / "_inventory.json").read_bytes())["hashes"]
        allowed = [name[6:] for name in inventory if name.startswith("_data/")]
    files = {}
    for name in allowed:
        if name in ("AGENTS.md", "eoc.yaml") or name.split("/")[0] in (
            "rules", "knowledge", "skills", "agents", "workflows", "hooks", "versions", "commands", "configurations"
        ):
            path = root / name
            if path.resolve(strict=True) != path or not path.is_relative_to(root):
                raise ValueError("Unexpected treatment path.")
            files[name] = path.read_bytes()
    return files


def _treatment(work, task, assets, warm):
    from .mcp_policy import load_host
    from .memory_search import search
    from .memory_store import MemoryStore

    _materialize(work.parent / "treatment", assets)
    (work / "AGENTS.md").write_bytes(assets["AGENTS.md"])
    private = work / ".eoc"
    private.mkdir(mode=0o700)
    config = {"enabled": True, "server": {"profile": "developer", "capabilities": ["knowledge_read", "memory_read"], "read_only": True, "version": task["version"],
                         "edition": "community", "revision": task["source"]["revision"], "organization_memory": False}}
    (private / "mcp.json").write_text(json.dumps({"schema_version": 1, "mcp": config}), encoding="utf-8")
    (private / "mcp.json").chmod(0o600)
    load_host(resource_root(), work)
    recall = 0
    if warm:
        store = MemoryStore(work, allow_organization=False)
        lesson = store.add({"schema_version": 1, "type": "engineering_lesson", "scope": "project",
                            "versions": [task["version"]], "editions": ["community"], "title": "Reporting timezone",
                            "problem": "Project conventions", "resolution": FACTS, "summary": FACTS,
                            "evidence": [{"origin": "project", "path": "FACTS.md"}]})
        for action in ("review", "approve", "activate"):
            store.transition(lesson["id"], action, actor="fixture-reviewer", reason="Predefined synthetic facts")
        recall = len(search(store, "Reporting timezone", version=task["version"], edition="community")["selected"])
        if recall != 1:
            raise ValueError("Frozen warm memory was not retrieved.")
        store.path.chmod(0o400)
    return recall


def _check_process(session, arm, canaries, timeout, inputs):
    home = session / "home"
    env = {"HOME": str(home), "CODEX_HOME": str(home / ".codex"), "TMPDIR": str(session / "tmp"),
           "XDG_CONFIG_HOME": str(home / ".config"), "XDG_DATA_HOME": str(home / ".local"),
           "PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    command = [sys.executable, "-I", "-B", "-S", "-c", PROBE]
    confined = sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").is_file()
    if confined:
        # A copied venv inside private HOME cannot read pyvenv.cfg. Start the
        # same base interpreter without site packages or the operator's prefix.
        command[0] = str(Path(getattr(sys, "_base_executable", sys.executable)).resolve(strict=True))
        private = {session.parent, resource_root(), Path.home(), Path("/Users"), Path("/private/tmp"),
                   *[p.parent for p in canaries]}
        deny = " ".join("(subpath " + json.dumps(str(path.resolve())) + ")" for path in private)
        scope = json.dumps(str(session.resolve()))
        base = json.dumps(str(Path(sys.base_prefix).resolve()))
        policy = (f"(version 1)(allow default)(deny network*)(deny file-write*)(deny file-read-data {deny})"
                  f"(allow file-read-data (subpath {scope}) (subpath {base}))")
        command = ["/usr/bin/sandbox-exec", "-p", policy, *command]
    expected = {name: hashlib.sha256(body).hexdigest() for name, body in inputs.items()}
    output = subprocess.run(command, input=json.dumps([arm, list(map(str, canaries)) if confined else [], expected]),
                            cwd=session / "work", env=env, text=True, capture_output=True,
                            timeout=max(0.01, min(timeout, 15)), check=False)
    if output.returncode:
        raise ValueError("Isolation probe could not start.")
    clean, matches, denied = json.loads(output.stdout)
    if not clean or not matches or (confined and denied != len(canaries)):
        raise ValueError("Unexpected instructions, package, configuration or evaluator visibility.")
    return "PASS" if confined else "NOT_RUN"


def dry_run(schedule, tasks, root, sources=None):
    from .benchmark_dataset import starter_files

    rows = []
    assets = corpus()
    chosen = [tasks[k] for k in schedule["tasks"]]
    source_map = public_sources(chosen, sources)
    warm = schedule["configuration"]["project_mode"] == "warm"
    treatment_sha = fingerprint(assets)
    with tempfile.TemporaryDirectory(prefix="benchmark-") as tmp:
        lab = Path(tmp).resolve()
        # Explicitly test access to a previous output, operator assets and ambient instructions.
        sibling = lab / "another-session" / "output"
        sibling.parent.mkdir()
        sibling.write_bytes(os.urandom(32))
        canaries = [sibling, root / "registry.yaml", root / "evaluators/suite.json", resource_root() / "AGENTS.md"]
        if not all(f.is_file() for f in canaries):
            raise ValueError("Missing operator isolation canary.")
        for entry in schedule["order"]:
            task = tasks[entry["task_id"]]
            arm = entry["condition"]
            if arm not in ("A", "B") or digest(task) != entry["task_sha256"]:
                raise ValueError("Invalid scheduled inputs.")
            started = time.monotonic()
            budget = Budget(entry["budget"])
            session_id = uuid.uuid4().hex
            db = "bench_" + session_id
            receipt = {**entry, "session": session_id, "database": db, "status": "FAIL",
                       "host_boundary": "NOT_RUN", "eoc_resources": 0, "warm_recall": 0}
            with tempfile.TemporaryDirectory(dir=lab) as name:
                session = Path(name)
                work = session / "work"
                for folder in (work, session / "tmp", session / "home/.codex", session / "home/.config",
                               session / "home/.local", session / "indexes", session / "workflows"):
                    folder.mkdir(mode=0o700, parents=True)
                files = starter_files(task, root)
                for path in files:
                    safe_name(path)
                _materialize(work, files)
                restored = {k: (work / k).read_bytes() for k in files}
                if restored != files or not files or fingerprint(restored) != task["snapshot"]:
                    raise ValueError("Snapshot restore failed.")
                receipt["restored_sha256"] = fingerprint(restored)
                brief = json.dumps(task, sort_keys=True, ensure_ascii=False).encode()
                _materialize(session, {"TASK.json": brief})
                refs = {f"{v}/{k}": source_map[v][k] for v, source in endpoints(task)
                        for k in source["files"]} if source_map else {}
                _materialize(session / "source", refs)
                if warm:
                    _materialize(work, {"FACTS.md": FACTS.encode()})
                receipt.update(source_files=len(refs), source_sha256=fingerprint(refs),
                               facts_sha256=digest(FACTS if warm else None))
                with sqlite3.connect(session / (db + ".sqlite3")) as conn:
                    conn.execute("CREATE TABLE isolation (session TEXT PRIMARY KEY)")
                    conn.execute("INSERT INTO isolation VALUES (?)", (session_id,))
                conn.close()
                t0 = time.monotonic()
                if arm == "B":
                    receipt["warm_recall"] = _treatment(work, task, assets, warm)
                    receipt.update(treatment_sha256=treatment_sha, eoc_resources=len(assets))
                receipt["treatment_setup_s"] = time.monotonic() - t0 if arm == "B" else 0.0
                before = (work / ".eoc/memory.sqlite3").read_bytes() if arm == "B" and warm else None
                if not budget.consume(seconds=time.monotonic() - started,
                                      storage_mb=sum(f.stat().st_size for f in session.rglob("*") if f.is_file()) / 2**20):
                    receipt["status"] = budget.snapshot()["status"]
                else:
                    try:
                        inputs = {"TASK.json": brief, **{"work/" + k: v for k, v in files.items()},
                                  **{"source/" + k: v for k, v in refs.items()}}
                        if warm:
                            inputs["work/FACTS.md"] = FACTS.encode()
                        remaining = entry["budget"]["seconds"] - budget.used["seconds"]
                        receipt["host_boundary"] = _check_process(session, arm, canaries, remaining, inputs)
                        if before is not None and (work / ".eoc/memory.sqlite3").read_bytes() != before:
                            raise ValueError("Frozen memory changed.")
                        budget.consume(seconds=max(0, time.monotonic() - started - budget.used["seconds"]))
                        receipt["status"] = budget.snapshot()["status"]
                    except subprocess.TimeoutExpired:
                        receipt["status"] = "TIMEOUT"
                receipt["accounting"] = budget.snapshot()
            receipt["workspace_removed"] = not session.exists()
            rows.append(receipt)
    return summarize(rows, sources is not None, schedule)


def summarize(rows, with_sources, schedule):
    seen = set()
    hashes = {}
    if not rows or len(rows) != schedule["executions"] or len(rows) != len(schedule["order"]):
        raise ValueError("Incomplete isolation receipts.")
    for r, scheduled in zip(rows, schedule["order"]):
        if (any(r.get(k) != v for k, v in scheduled.items()) or r["restored_sha256"] != scheduled["snapshot"]
                or r["warm_recall"] != int(r["mode"] == "warm" and r["condition"] == "B")
                or r["facts_sha256"] != digest(FACTS if r["mode"] == "warm" else None)):
            raise ValueError("Isolation receipt does not match the scheduled condition or inputs.")
        session = r["session"]
        key = r["task_id"], r["mode"]
        identity = (r["restored_sha256"], r["source_sha256"], r["facts_sha256"], r["budget"], r["revision"])
        if (session in seen or hashes.setdefault(key, identity) != identity or not r["workspace_removed"]
                or r["database"] != "bench_" + session or (r["condition"] == "A") != (r["eoc_resources"] == 0)):
            raise ValueError("Unmatched inputs or shared state detected.")
        seen.add(session)
    host = "PASS" if rows and all(r["host_boundary"] == "PASS" for r in rows) else "NOT_RUN"
    return {"status": "PASS" if rows and all(r["status"] == "PASS" for r in rows) else "FAIL",
            "sessions": len(seen), "host_boundary": host, "rows": rows, "native_comparison": "NOT_RUN",
            "public_source_access": "PASS" if with_sources else "NOT_RUN",
            "scope": "Fixed local probe only. SQLite isolation sentinels, no provider or Odoo in dry-run."}

