"""Prepare the fixed validation pilot. A plan or diagnostic receipt can never authorize a turn."""

import json
import os
import sqlite3
import subprocess
import tempfile
import uuid
from collections import Counter
from pathlib import Path

from eoc.benchmark_cli import _inventory
from eoc.benchmark_dataset import starter_files
from eoc.benchmark_experiment import digest, plan
from eoc.benchmark_isolation import endpoints, fingerprint, public_sources, safe_name

from . import host, telemetry, treatment
from .host import require

ROOT = Path(__file__).resolve().parents[2]
PILOT = "8ce9b1eca2d6a9a42d14dde40c7824dd8c83244481b1774b853071289f1ac336"
PROTOCOL = "1e449b1b8d6a322ce9154df16a9f0fc459d40a116ccdda9c96df081cc5fc8aa0"
FREEZE = "d6daa222dee67dac97bd9d1e541b87ee71e494c8fec26284757687c0ff42189d"


def pilot(model, effort):
    root = ROOT / "benchmarks"
    require(host.sha(root / "freeze.json") == FREEZE, "Unexpected registry baseline.")
    checked, pool = _inventory(root)
    require(checked == json.loads((root / "freeze.json").read_bytes()) and checked["protocol_sha256"] == PROTOCOL,
            "Phase 12A freeze mismatch.")
    design = plan(list(pool.values()), mode="pilot")
    require(design["schedule_sha256"] == PILOT, "Pilot selection differs from the accepted schedule.")
    settings = plan(list(pool.values()), mode="pilot", model=model, effort=effort)
    require(settings["order"] == design["order"] and len(settings["order"]) == 20, "Pilot assignment drift.")
    tasks = {key: pool[key] for key in settings["tasks"]}
    require(len(tasks) == 10 and {t["split"] for t in tasks.values()} == {"validation"}, "Invalid pilot split.")
    return checked, settings, tasks


def _input_files(task, sources):
    starter = starter_files(task, ROOT / "benchmarks")
    require(fingerprint(starter) == task["snapshot"], "Wrong starter.")
    refs = {f"{version}/{safe_name(rel)}": sources[version][rel] for version, src in endpoints(task)
            for rel in src["files"]} if sources else {}
    return starter, refs


def _stage(base, task, starter, refs):
    workspace = base / "workspace"
    public = json.dumps(task, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    files = {base / "TASK.json": public}
    files.update({workspace / safe_name(k): v for k, v in starter.items()})
    files.update({base / "source" / safe_name(k): v for k, v in refs.items()})
    for path, blob in files.items():
        path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
        with path.open("xb") as stream:
            stream.write(blob)
    return workspace, files


def _session(lab, task, entry, sources, binary, kit, model, effort, record):
    starter, refs = _input_files(task, sources)
    identifier = uuid.uuid4().hex
    receipt = {**entry, "session": identifier, "source_files": len(refs), "source_sha256": fingerprint(refs),
               "host": {"status": "NOT_RUN"}}
    with tempfile.TemporaryDirectory(dir=lab) as folder:
        base = Path(folder)
        work, files = _stage(base, task, starter, refs)
        db = sqlite3.connect(base / "sentinel.sqlite3")
        try:
            with db:
                db.execute("CREATE TABLE sessions (id TEXT PRIMARY KEY)")
                db.execute("INSERT INTO sessions VALUES (?)", (identifier,))
        finally:
            db.close()
        if binary:
            try:
                receipt["host"] = host.inspect_session(binary, kit, base, work, task, entry["condition"],
                                                       model, effort, ROOT, files, record)
            except (ValueError, OSError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as error:
                # No child diagnostics, local paths or configuration contents in an operator receipt.
                receipt["host"] = {"status": "FAIL", "error": type(error).__name__}
        require(all(f.is_file() and not f.is_symlink() and f.read_bytes() == v for f, v in files.items()),
                "The prepared inputs changed.")
        receipt["inputs_sha256"] = fingerprint({k.relative_to(base).as_posix(): v for k, v in files.items()})
        receipt["restored_sha256"] = fingerprint({k: (work / k).read_bytes() for k in starter})
    receipt["removed"] = not base.exists()
    return receipt


def summarize(rows, schedule):
    require(len(rows) == len(schedule["order"]) == len({r["session"] for r in rows}) == 20, "Missing session.")
    for row, expected in zip(rows, schedule["order"], strict=True):
        require(all(row.get(k) == value for k, value in expected.items()) and row["removed"]
                and row["snapshot"] == row["restored_sha256"], "Schedule or cleanup mismatch.")
        require(row["host"].get("status") in ("NOT_RUN", "FAIL", "BLOCKED", "PASS"), "Invalid host result.")
    common = ("task_id", "budget", "snapshot", "source_sha256", "inputs_sha256", "revision", "mode", "task_sha256")
    for a, b in zip(rows[::2], rows[1::2], strict=True):
        require(all(a[k] == b[k] for k in common) and {a["condition"], b["condition"]} == {"A", "B"},
                "Pair inputs differ.")
        if any(row["host"]["status"] == "FAIL" for row in (a, b)):
            continue
        for key in ("version", "policy_sha256", "system_skills_sha256", "catalog_record_sha256"):
            require(a["host"].get(key) == b["host"].get(key), "Codex configuration parity unavailable.")
    return {arm: dict(Counter(row["host"]["status"] for row in rows if row["condition"] == arm)) for arm in "AB"}


def _reserve(entries):
    for item in entries:
        budget = telemetry.RunBudget(item["budget"])
        limits = item["budget"]
        reservation = {"timeout_s": limits["seconds"], "tools": limits["tools"], "usage": limits["usage"],
                       "storage_mb": limits["storage_mb"], "interventions": limits["interventions"]}
        require(budget.reserve(**reservation) and not budget.reserve(**reservation), "Budget refusal failed.")
    return {"status": "PASS", "checked": len(entries), "native_supervision": "NOT_RUN"}


def preflight(*, sources=None, binary=None, kit=None, model="NOT_AVAILABLE", effort="NOT_AVAILABLE", catalog=None):
    require((binary is None) == (kit is None), "Provide both reviewed paths for local diagnostics.")
    if binary:
        require(sources and model != "NOT_AVAILABLE" and effort != "NOT_AVAILABLE",
                "Native diagnostics need source archives, a model identifier and reasoning effort.")
        require(not any(x.is_relative_to(kit) or kit.is_relative_to(x) for x in (ROOT, sources)),
                "Keep the treatment separate from the operator and source directories.")
    if model != "NOT_AVAILABLE" or effort != "NOT_AVAILABLE":
        host._config(Path("workspace"), model, effort)
    require(not catalog or binary, "A detached model catalog requires local native diagnostics.")
    record = host.read_catalog(catalog, model, effort) if catalog else None
    checked, schedule, tasks = pilot(model, effort)
    inventory = host.verify_tools(binary, kit) if binary else None
    selected = list(tasks.values())
    from . import observers  # Only present in an authorized operator checkout.

    observer = observers.preflight(selected, ROOT / "benchmarks")
    meter = telemetry.self_check()
    limits = _reserve(schedule["order"])
    evidence = public_sources(selected, sources)
    capabilities = {}
    rows = []
    with tempfile.TemporaryDirectory(prefix="preflight-") as folder:
        lab = Path(folder).resolve()
        (lab / "sibling").write_bytes(os.urandom(32))
        for task in selected:
            with tempfile.TemporaryDirectory(dir=lab) as case:
                local = Path(case)
                _, refs = _input_files(task, evidence)
                if refs:
                    for name, blob in refs.items():
                        member = local / "source" / safe_name(name)
                        member.parent.mkdir(parents=True, exist_ok=True)
                        member.write_bytes(blob)
                probe = local / "fixture"
                probe.mkdir(mode=0o700)
                capabilities[task["id"]] = treatment.verify(probe, task, local / "source" if refs else None)
        for entry in schedule["order"]:
            rows.append(_session(lab, tasks[entry["task_id"]], entry, evidence, binary, kit, model, effort, record))
    states = summarize(rows, schedule)
    failures = sorted({key for row in rows for key, ok in row["host"].get("checks", {}).items() if not ok})
    statuses = [observer["status"], meter["status"], *(r["status"] for r in capabilities.values()),
                *(row["host"]["status"] for row in rows)]
    overall = "FAIL" if "FAIL" in statuses else "PASS" if set(statuses) == {"PASS"} else "BLOCKED"
    result = {
        "phase": "12B.0", "status": overall, "scope": "Local preparation only. No model turns.",
        "protocol_sha256": PROTOCOL, "dataset_sha256": checked["sha256"], "selection_sha256": PILOT,
        "preflight_sha256": fingerprint({p.name: p.read_bytes() for p in Path(__file__).parent.glob("*.py")}),
        "schedule": schedule, "provider_snapshot": "NOT_AVAILABLE", "codex": inventory, "host_results": states,
        "host_parity": "NOT_RUN" if not binary else "BLOCKED" if any("FAIL" in s for s in states.values()) else "PASS",
        "checks_unconfirmed": failures, "inputs": "PASS", "sources": "PASS" if sources else "NOT_RUN",
        "sessions": rows, "treatment": capabilities, "observers": observer, "telemetry": meter, "budgets": limits,
        "execution": {"native_comparison": "NOT_RUN", "provider_usage": "NOT_AVAILABLE",
                      "subscription_capacity": "NOT_AVAILABLE", "human_review": "NOT_RUN", "launch": "BLOCKED",
                      "pending": ["Separate native pilot authorization and isolated authentication",
                                  "Verify the effective model snapshot, role visibility and subscription limits",
                                  "Qualify runtime collectors and independent reviewers for each task",
                                  "Enforce live stop limits and verify true session isolation before scoring"]},
    }
    return {**result, "receipt_sha256": digest(result)}
