"""Offline operator commands. Planning a native study never launches a model."""

import hashlib
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

from .distribution import VERSION

ACTIONS = ("list", "datasets", "validate", "inspect", "plan", "dry-run", "calibrate", "status",
           "results", "compare", "report", "export", "replay", "clean")
FROZEN_CONTROLS = {
    "evaluators/suite.json": "67b84d8f402bcee1ac14b99853055bc7dd0c626704e4089a1d023ce1a568c349",
    "calibration/controls.json": "7bdfeee6801ce13fb4ce6564315d39ab92c6b74391f008ee2f0175ed1306d95b",
}


def register(groups):
    group = groups.add_parser("benchmark", help="offline operator benchmark lab")
    actions = group.add_subparsers(dest="action", required=True)
    for name in ACTIONS:
        cmd = actions.add_parser(name, allow_abbrev=False)
        cmd.add_argument("--registry", type=Path, help="reviewed operator benchmarks directory")
        cmd.add_argument("--store", type=Path, default=Path.cwd() / ".eoc/benchmark-runs")
        formats = {"export": ["json", "csv"], "report": ["json", "html", "csv"]}.get(name, ["json"])
        cmd.add_argument("--format", choices=formats, default="json")
        cmd.add_argument("--explain", action="store_true")
        if name == "inspect":
            cmd.add_argument("task_id")
        if name == "replay":
            cmd.add_argument("run_id")
        if name in ("clean", "results"):
            cmd.add_argument("--run-id", required=name == "clean")
        if name in ("list", "plan", "dry-run", "report", "export", "compare"):
            cmd.add_argument("--dataset", choices=["all", "development", "validation", "held-out"], default="all")
            cmd.add_argument("--category")
            cmd.add_argument("--difficulty", choices=["easy", "medium", "hard", "expert"])
            cmd.add_argument("--limit", type=int)
        if name in ("list", "plan", "dry-run", "calibrate", "report", "export", "compare"):
            cmd.add_argument("--version")
        if name in ("plan", "dry-run", "report", "export", "compare"):
            cmd.add_argument("--seed", type=int, default=42)
            cmd.add_argument("--repetitions", type=int, default=1)
            cmd.add_argument("--condition", type=str.upper, choices=["A", "B"])
            cmd.add_argument("--project-mode", choices=["cold", "warm"], default="cold")
            cmd.add_argument("--budget", type=json.loads, help="JSON object of equal budget overrides")
            cmd.add_argument("--usage", type=json.loads, help="JSON assumptions per execution, no default prices")
            for field in ("model", "snapshot", "effort"):
                cmd.add_argument("--" + field, default="NOT_AVAILABLE")
        if name == "plan":
            cmd.add_argument("--mode", type=str.lower, choices=["plan", "pilot", "full"], default="plan")
        if name in ("dry-run", "calibrate"):
            cmd.add_argument("--sources", type=Path, help="local pinned Community archive root")
        if name == "calibrate":
            choice = cmd.add_mutually_exclusive_group()
            choice.add_argument("--runtime", action="store_true", help="execute the closed Community reference matrix")
            choice.add_argument("--observations", type=Path, help="trusted operator collection from benchmark_runtime.collect")
            cmd.add_argument("--sha256", help="independently retained observation file digest")
            cmd.add_argument("--authorize-disposable", action="store_true")


def _inventory(root):
    from . import benchmark_dataset as dataset
    from .benchmark_experiment import digest
    from .benchmark_grading import validate_rubric

    if not (root / "registry.yaml").is_file():
        raise ValueError("Select the separate operator dataset using --registry /path/to/benchmarks.")
    validation = dataset.validate(root)
    if validation["status"] != "PASS":
        raise ValueError("Dataset did not pass frozen validation.")
    tasks = dataset.load(root)
    contracts = {}
    for task in tasks:
        rule = dataset.contract(task, root)
        validate_rubric(task, rule)
        contracts[task["id"]] = digest(rule)
    for name, expected in FROZEN_CONTROLS.items():
        path = root / name
        if path.resolve(strict=True) != path or path.stat().st_size > 1_000_000 or (
            hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError("Frozen calibration assets changed.")
    engine = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(Path(__file__).parent.glob("benchmark_*.py"))}
    validation["controls"] = FROZEN_CONTROLS
    validation["engine"] = engine
    validation["protocol_sha256"] = digest([VERSION, validation["sha256"], contracts, FROZEN_CONTROLS, engine])
    return validation, {t["id"]: t for t in tasks}


def _select(args, tasks):
    if args.limit is not None and not 1 <= args.limit <= 100:
        raise ValueError("Select 1 to 100 tasks.")
    rows = [t for t in tasks.values() if args.dataset in ("all", t["split"]) and all(
        getattr(args, col) in (None, t[col]) for col in ("version", "category", "difficulty"))]
    if not rows:
        raise ValueError("No tasks match the requested filters.")
    return rows


def _summaries(records):
    return [{"run_id": rec["id"], "timestamp": rec["stamp"], "kind": rec["kind"],
             "status": rec["payload"]["status"], "sha256": rec["sha256"]} for rec in records]


def _record(journal, action, validation, payload):
    result = {"product": VERSION, "protocol_sha256": validation["protocol_sha256"], **payload}
    return {**result, **journal.save(action, result)}


def _calibrate(args, root, journal, validation, tasks):
    from . import benchmark_runtime as runtime
    from .benchmark_grading import calibrate

    if args.runtime and not (args.authorize_disposable and args.sources and args.sources.is_absolute()):
        raise ValueError("Local runtime calibration requires --authorize-disposable and absolute --sources.")
    if not args.runtime and (args.authorize_disposable or args.sources):
        raise ValueError("Runtime flags require --runtime.")
    if bool(args.observations) != bool(args.sha256):
        raise ValueError("Provide an operator collection together with its SHA-256.")
    controls = calibrate(root, args.version)
    observed = {"status": "NOT_RUN", "rows": []}
    collection = None
    if args.runtime or args.observations:
        versions = [args.version] if args.version else list(runtime.REFERENCES)
        if args.observations:
            collection = runtime.read_collection(args.observations, args.sha256)
        else:
            with tempfile.TemporaryDirectory(prefix="reference-") as folder:
                collection = runtime.collect(Path(folder).resolve() / "project", args.sources, versions, authorized=True)
        observed = runtime.evaluate(collection, {runtime.REFERENCES[v]: tasks[runtime.REFERENCES[v]] for v in versions})
    status = controls["status"] if observed["status"] in ("PASS", "NOT_RUN") else observed["status"]
    payload = {"status": status, "version": args.version, "calibration": controls, "runtime": observed,
               "native_comparison": "NOT_RUN", "collection": collection}
    recorded = _record(journal, args.action, validation, payload)
    recorded.pop("collection")
    return recorded


def execute(args):
    from . import benchmark_metrics as metrics
    from .benchmark_experiment import plan
    from .benchmark_store import Journal

    root = (args.registry or args.root / "benchmarks").resolve()
    journal = Journal(args.store, root)
    if args.action == "clean":
        return journal.remove(args.run_id)
    if args.action == "status":
        return {"runs": _summaries(journal.read()), "native_comparison": "NOT_RUN"}
    if args.action == "results":
        return {"runs": journal.read(args.run_id)}
    validation, tasks = _inventory(root)
    if args.action == "validate":
        return validation
    if args.action == "datasets":
        from collections import Counter

        return {"dataset": validation, "counts": {k: dict(Counter(t[k] for t in tasks.values()))
                                                  for k in ("split", "version", "category", "difficulty", "language")}}
    if args.action == "inspect":
        if args.task_id not in tasks:
            raise ValueError("Unknown benchmark task.")
        return tasks[args.task_id]
    if args.action == "calibrate":
        return _calibrate(args, root, journal, validation, tasks)
    if args.action == "replay":
        from .benchmark_grading import calibrate
        from .benchmark_isolation import summarize
        from .benchmark_runtime import REFERENCES, evaluate

        rec, = journal.read(args.run_id)
        item = rec["payload"]
        if item["protocol_sha256"] != validation["protocol_sha256"]:
            raise ValueError("Benchmark protocol changed. Use the matching frozen operator bundle.")
        if rec["kind"] == "dry-run":
            original = item["plan"]
            if original != plan([tasks[k] for k in item["pool"]], **item["options"]):
                raise ValueError("Schedule replay mismatch.")
            isolation = item["isolation"]
            match = summarize(isolation["rows"], isolation["public_source_access"] == "PASS", original) == isolation
        else:
            match = calibrate(root, item["version"]) == item["calibration"]
            if item["collection"]:
                bindings = {REFERENCES[v]: tasks[REFERENCES[v]] for v in item["collection"]["protocol"]}
                match &= evaluate(item["collection"], bindings) == item["runtime"]
        return {"run_id": rec["id"], "sha256": rec["sha256"], "status": "PASS" if match else "FAIL",
                "original_status": item["status"], "scope": "Verified replay without model calls or Docker changes."}
    selected = _select(args, tasks)
    if args.action == "list":
        return {"tasks": selected[:args.limit]}
    options = {name: getattr(args, name) for name in ("condition", "seed", "limit", "repetitions", "budget", "usage",
                                                     "project_mode", "model", "snapshot", "effort")}
    if args.action == "plan":
        return plan(selected, mode=args.mode, **options)
    if args.action == "dry-run":
        from .benchmark_isolation import dry_run

        schedule = plan(selected, **options)
        evidence = dry_run(schedule, tasks, root, args.sources)
        return _record(journal, args.action, validation, {"plan": schedule, "options": options,
                       "pool": [row["id"] for row in selected], "isolation": evidence, "status": evidence["status"]})
    # Only dry runs and controls may enter this journal. Account for the planned
    # but unobserved pairs explicitly, without using either as native outcomes.
    schedule = plan(selected, **options)
    comparison = metrics.compare([{**row, "status": "NOT_RUN"} for row in schedule["order"]],
                                 seed=args.seed, repetitions=args.repetitions)
    if args.action == "compare":
        return comparison
    records = [r["payload"] for r in journal.read()
               if r["payload"]["protocol_sha256"] == validation["protocol_sha256"]]
    relevant = [item for item in records if "calibration" in item and item["version"] == args.version]
    calibrated = next((x["calibration"] for x in relevant), {"status": "NOT_RUN", "cases": []})
    runtime = next((x["runtime"] for x in relevant if x["collection"]), {"status": "NOT_RUN", "rows": []})
    isolation = next((x["isolation"] for x in records if "isolation" in x and
                      x["plan"]["schedule_sha256"] == schedule["schedule_sha256"]), {"status": "NOT_RUN"})
    return {"product": VERSION, "dataset": validation, "tasks": [tasks[key] for key in sorted(schedule["tasks"])],
            "calibration": calibrated, "plan": schedule, "isolation": isolation, "runtime": runtime,
            "comparison": comparison, "metrics": metrics.metrics([]),
            "resources": schedule["resources"], "native_comparison": "NOT_RUN",
            "independent_human_review": "NOT_RUN",
            "scope": "Operator evidence. Calibration is version-wide. Isolation requires the exact schedule."}


def run(args):
    from . import benchmark_report

    try:
        data = execute(args)
    except sqlite3.Error as exc:
        raise ValueError("Cannot read or update the selected private benchmark journal.") from exc
    if args.explain:
        data["explanation"] = "Offline Phase 12A only. No provider execution. Missing telemetry is NOT_AVAILABLE."
    if args.format == "html":
        output = benchmark_report.html(data)
    elif args.format == "csv":
        output = benchmark_report.csv_report(data)
    else:
        output = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    if not output.endswith("\n"):
        output += "\n"
    if hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write(output.encode("utf-8"))
    else:
        sys.stdout.write(output)
    return {"FAIL": 1, "PARTIAL": 4, "BLOCKED": 3}.get(data.get("status"), 0)

