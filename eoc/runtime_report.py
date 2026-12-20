"""Offline compatibility matrix with inert, per-run redacted evidence."""

import base64
import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from html import escape

from .distribution import resource_root
from .mcp_contract import redact
from .runtime_fixture import SERIES

STATUSES = ("PASS", "FAIL", "PARTIAL", "BLOCKED", "NOT_RUN", "UNVERIFIED")
STAGES = {
    "source": "Source identity", "environment": "Runtime identity", "database": "Database",
    "static": "Static guidance", "install": "Clean install", "seed": "Seed records", "upgrade": "Addon upgrade",
    "preservation": "Data preservation", "security": "Access control", "companies": "Multi-company",
    "concurrency": "Concurrency", "browser": "Browser", "purchase": "Purchase approval",
    "standard": "Community modules", "transfer": "Mapping rehearsal", "cleanup": "Cleanup",
}


def _status(item):
    value = item.get("status") if isinstance(item, dict) else item
    return value if value in STATUSES else "UNVERIFIED"


def _public_receipt(run):
    """Keep only reviewed, literal container paths visible after ordinary redaction."""
    clean = redact(run)
    if not isinstance(run, dict) or run.get("edition") != "community" or run.get("version") not in SERIES:
        return clean
    from .runtime_matrix import _module_files

    paths = _module_files(run["version"])
    stages = _mapping(run.get("stages"))
    cleaned = _mapping(clean.get("stages"))
    for original, dest in ((run, clean), (stages, cleaned)):
        key = "identity" if original is run else "environment"
        if _mapping(original.get(key)).get("release") == paths["odoo.release"]:
            dest[key]["release"] = paths["odoo.release"]
    if _mapping(stages.get("standard")).get("module_paths") == paths:
        cleaned["standard"]["module_paths"] = paths
    return clean


def _clean(report):
    result = {}
    for key, value in report.items():
        if isinstance(value, list):
            result[key] = [_public_receipt(row) if key == "runs" else redact(row) for row in value]
        else:
            result[key] = redact(value)
    return result


def _started(run):
    value = run.get("started")
    return value if isinstance(value, str) else ""


def _latest(rows):
    return max(enumerate(rows), key=lambda item: (_started(item[1]), item[0]))[1] if rows else None


def _host(identity):
    os_name = identity.get("host_os")
    return " · ".join(str(v) for v in ("macOS" if os_name == "Darwin" else os_name, identity.get("host_cpu")) if v)


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _observations(attempt, counts):
    """Count affected attempts once per layer, and individual initial badge samples separately."""
    backend = attempt.get("problem") in ("orm_state", "orm_unknown", "orm_identity")
    frontend = False
    samples = (("rendered", "beforeReload"), ("reload", "persisted"), ("reopen", "reopened"))
    states = attempt.get("states")
    for transition in states if isinstance(states, list) else ():
        row = _mapping(transition)
        expected = row.get("expected")
        if expected not in ("active", "retired"):
            continue
        for key in ("orm", "final_orm"):
            value = _mapping(row.get(key)).get("state")
            if isinstance(value, str):
                counts["orm_samples"] += 1
                backend |= value != expected
        for key, field in samples:
            sample = _mapping(row.get(key))
            initial = sample.get("initial")
            if initial in ("draft", "active", "retired"):
                counts["initial_samples"] += 1
                counts["initial_stale_samples"] += initial != expected
            # A final timeout can be unresolved even when the last DOM read matched.
            values = [v for v in (sample.get("value"), row.get(field)) if isinstance(v, str)]
            if values:
                counts["frontend_samples"] += 1
                frontend |= any(value != expected for value in values)
    counts["backend_inconsistencies"] += backend
    counts["frontend_inconsistencies"] += frontend
    return backend or frontend


def stability(group):
    """Summarize recorded browser attempts for one edition and series in execution order."""
    counts = dict.fromkeys((
        "attempted", "first_passes", "failures", "timeouts", "retries", "unverified", "legacy_runs",
        "backend_inconsistencies", "frontend_inconsistencies", "initial_stale_samples", "initial_samples",
        "orm_samples", "frontend_samples", "final_consecutive",
    ), 0)
    databases, durations = set(), []
    for run in sorted(group, key=_started):
        browser = _mapping(_mapping(run.get("stages")).get("browser"))
        attempts = browser.get("attempts")
        # The stage copies one result for compatibility. Only its attempts are independent.
        if not isinstance(attempts, list):
            if "attempts" in browser:
                counts["unverified"] += 1
                counts["final_consecutive"] = 0
            elif browser.get("status") in ("PASS", "FAIL", "PARTIAL"):
                counts["legacy_runs"] += 1
            continue
        for item in attempts:
            if not isinstance(item, dict) or not item:
                counts["unverified"] += 1
                counts["final_consecutive"] = 0
                continue
            counts["attempted"] += 1
            db = run.get("database")
            if isinstance(db, str) and db and db != "[REDACTED]":
                databases.add(db)
            duration = item.get("duration_s")
            if type(duration) in (int, float) and 0 <= duration < math.inf:
                durations.append(duration)
            retries = item.get("retries")
            known_retries = type(retries) is int and retries >= 0
            if known_retries:
                counts["retries"] += retries
            status = _status(item)
            counts["failures"] += status == "FAIL"
            counts["timeouts"] += item.get("timeout") is True
            conflict = _observations(item, counts)
            reliable = known_retries and not conflict and not item.get("timeout")
            passed = status == "PASS" and reliable and retries == 0
            counts["unverified"] += status not in ("PASS", "FAIL") or (status == "PASS" and not reliable)
            counts["first_passes"] += passed
            counts["final_consecutive"] = counts["final_consecutive"] + 1 if passed else 0
    durations.sort()
    size = len(durations)
    return {**counts, "database_count": len(databases), "timed": size,
            "median_s": durations[math.ceil(size * 0.50) - 1] if size else None,
            "p95_s": durations[math.ceil(size * 0.95) - 1] if size else None}


def _matrix(data):
    registry = data.get("registry", {})
    registry = registry.get("community", registry)
    grouped = defaultdict(list)
    for run in data.get("runs", []):
        grouped[(run.get("version"), run.get("edition"))].append(run)
    matrix = []
    for edition in ("community", "enterprise"):
        private = edition == "enterprise"
        absent = private and not any(k[1] == edition for k in grouped)
        for version in (("16.0–20.0",) if absent else SERIES):
            group = grouped[version, edition]
            run = _latest(group)
            profile = {} if private else registry.get(version, {})
            item = run or {}
            identity = item.get("identity") or {}
            stages = item.get("stages") or {}
            status = _status(run) if run else "BLOCKED" if private else "NOT_RUN"
            checks = {key: _status(stages.get(key, "NOT_RUN")) for key in STAGES}
            checks["cleanup"] = _status(item.get("cleanup", "NOT_RUN"))
            cause = item.get("reason") or item.get("blocker") or item.get("error")
            if not run:
                cause = ("No authorized Enterprise runtime evidence." if private else
                         "No local execution receipt for this series.")
            matrix.append({
                "version": version, "edition": edition, "status": status, "checks": checks, "reason": cause,
                "host": _host(identity), "cpu": identity.get("architecture") or identity.get("odoo", {}).get("architecture"),
                "python": identity.get("python"), "postgres": identity.get("postgres_version"),
                "minimum_python": profile.get("python_min"), "minimum_postgres": profile.get("postgres_min"),
                "revision": item.get("revision"), "expected_revision": profile.get("revision"),
                "run_count": len(group), "stability": stability(group), "evidence": item,
            })
    return matrix


def _csv_cell(value):
    text = "" if value is None else str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def _csv(data, matrix):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["scope", "version", "edition", "platform", "check", "status", "source_revision", "evidence"])
    for row in matrix:
        common = ["runtime", row["version"], row["edition"], row["host"]]
        for label, status in {"overall": row["status"], **row["checks"]}.items():
            stage = row["evidence"].get("stages", {}).get(label, {})
            if label == "overall":
                stage = {k: v for k, v in row.items() if k != "evidence"}
            if label == "cleanup":
                stage = row["evidence"].get("cleanup", {})
            writer.writerow(map(_csv_cell, [*common, label, status, row["revision"], json.dumps(stage, sort_keys=True)]))
    for key, rows in (("platform", data.get("platforms", [])), ("coverage", data.get("coverage", {}).get("directions", [])),
                      ("reconciliation", data.get("reconciliation", {}).get("findings", []))):
        for item in rows:
            writer.writerow(map(_csv_cell, [key, item.get("version", item.get("source")), item.get("edition"),
                                          item.get("name"), item.get("id", item.get("target")), item.get("status", "PARTIAL"),
                                          item.get("revision"), json.dumps(item, sort_keys=True)]))
    return stream.getvalue()


def _md(value):
    text = escape(str(value or "—")).replace("\n", " ").replace("\r", " ")
    return text.translate({ord(c): f"&#{ord(c)};" for c in "|`[]\\"})


def _markdown(data, matrix):
    lines = [f"# EOC {_md(data['product'])} compatibility matrix", "", "Production remains BLOCKED.",
             "Each row summarizes the latest available receipt. A registry pin alone cannot verify a runtime.", "",
             "| Version | Edition | Host | Python | PostgreSQL | Result |",
             "| --- | --- | --- | --- | --- | --- |"]
    for row in matrix:
        lines.append("| " + " | ".join(_md(row[key]) for key in (
            "version", "edition", "host", "python", "postgres", "status")) + " |")
    for row in matrix:
        lines.extend(["", f"## {_md(row['version'])} {_md(row['edition'])}", "",
                      f"Observed revision {_md(row['revision'])}. Expected revision {_md(row['expected_revision'])}.",
                      "", "| Check | Result |", "| --- | --- |",
                      *[f"| {label} | {row['checks'][k]} |" for k, label in STAGES.items()]])
        if row["reason"]:
            lines.extend(["", _md(row["reason"])])
    for title, rows in (("Platforms", data.get("platforms", [])),
                        ("Coverage", data.get("coverage", {}).get("directions", [])),
                        ("Reconciliation", data.get("reconciliation", {}).get("findings", []))):
        lines.extend(["", f"## {title}", ""])
        lines.extend("    " + json.dumps(row, sort_keys=True).replace("<", "\\u003c") for row in rows)
    return "\n".join(lines) + "\n"


def _html(data, matrix):
    folder = resource_root() / "templates"
    template = (folder / "runtime-report.html").read_text(encoding="utf-8")
    script = (folder / "runtime-report.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode("ascii")
    payload = {"product": data["product"], "rows": matrix, "platforms": data.get("platforms", []),
               "coverage": data.get("coverage", {}).get("directions", []),
               "reconciliation": data.get("reconciliation", {}), "stages": STAGES, "statuses": STATUSES}
    encoded = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    encoded = encoded.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return template.replace("{{HASH}}", digest).replace("{{SCRIPT}}", script).replace("{{DATA}}", encoded)


def render(report, fmt="json"):
    """Render an offline report. Use structured evidence only. Raw process logs do not belong here."""
    data = _clean(report)
    if fmt == "json":
        return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    if fmt not in ("markdown", "csv", "html"):
        raise ValueError("Select html, json, csv or markdown.")
    return {"markdown": _markdown, "csv": _csv, "html": _html}[fmt](data, _matrix(data))


def compact_receipt(run):
    """Small context for triage. Preserve stage failures and every browser outcome."""
    from .runtime_matrix import MAPPING, STAGES

    stages = run["stages"]
    browser = stages.get("browser", {})
    directions = stages.get("transfer", {}).get("directions", {})
    return {
        **{key: run.get(key) for key in ("id", "version", "edition", "revision", "status")},
        "cleanup": run["cleanup"]["status"],
        "outcomes": {key: stages.get(key, {}).get("status", "NOT_RUN") for key in STAGES},
        "native_methods": {
            "install": stages.get("install", {}).get("native_methods"),
            "upgrade": stages.get("upgrade", {}).get("suite", {}).get("native_methods"),
        },
        "browser_attempts": [
            {key: item.get(key) for key in ("iteration", "status", "addon_errors", "console_errors",
                                                "offline_cache", "push_delivery")}
            for item in browser.get("attempts", [])
        ],
        "transfer_sources": {v: {key: directions[v].get(key) for key in ("status", "source_run")}
                             for v in MAPPING if v in directions},
    }
