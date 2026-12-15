"""Measure Phase 7 offline execution and optionally verify trusted local QA timing."""

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark_agents import hardware
from benchmark_workflows import measure

ROOT = Path(__file__).resolve().parents[1]
MODULE = "demo_quality_benchmark"
MODULE_ROOT = f"addons/{MODULE}"


def _fixture(project):
    content = {
        f"{MODULE_ROOT}/__manifest__.py": repr({
            "name": "Quality Benchmark Fixture", "version": "20.0.1.0.0",
            "depends": ["base"], "data": ["records.xml", "status.csv"], "license": "LGPL-3",
        }),
        f"{MODULE_ROOT}/__init__.py": "from . import item\n",
        f"{MODULE_ROOT}/item.py": "from odoo import fields, models\n\nclass Item(models.Model):\n"
                                  "    _name = 'benchmark.item'\n    name = fields.Char()\n",
        f"{MODULE_ROOT}/records.xml": "<odoo><record id='state' model='benchmark.item'>"
                                      "<field name='name'>Pending</field></record></odoo>\n",
        f"{MODULE_ROOT}/status.csv": "id,name\npending,Pending\nactive,Active\n",
    }
    for name, raw in content.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
    return tuple(content)


def _qa_workflow(project, relevant_files):
    from eoc.runner_contract import PINNED_COMMUNITY_REVISION
    from eoc.workflow_catalog import load_workflow_catalog
    from eoc.workflow_engine import (
        decide_approval,
        normalize_task,
        resume_workflow,
        start_workflow,
    )
    from eoc.workflow_store import WorkflowStore

    stage_defaults = {"required_capabilities": [], "max_attempts": 1, "retryable_errors": [], "backoff_seconds": 0}
    definition = {
        "id": "bench-qa", "version": "1.0", "title": "Measure local request generation",
        "purpose": "Exercise request registration with an approved synthetic addon.",
        "selection": {"triggers": ["measure quality"], "tasks": ["testing"], "agents": ["odoo-qa-engineer"]},
        "stages": [
            {**stage_defaults, "id": "review", "title": "Approve synthetic candidates", "type": "approval",
             "action": "approve-candidate", "depends_on": [], "required_outputs": []},
            {**stage_defaults, "id": "qa", "title": "Prepare offline verification", "type": "agent",
             "agent": "odoo-qa-engineer", "task": "testing", "depends_on": ["review"],
             "required_outputs": ["verification"], "required_capabilities": ["test_execution"]},
        ],
        "terminal_states": ["COMPLETED", "FAILED", "CANCELLED", "REJECTED"], "max_rework_attempts": 1,
    }
    config = "workflows.local.yaml"
    (project / config).write_text(json.dumps({
        "schema_version": 1, "namespace": "bench", "workflows": ["bench-qa.yaml"],
    }), encoding="utf-8")
    (project / "bench-qa.yaml").write_text(json.dumps(definition), encoding="utf-8")
    task = normalize_task({
        "objective": "Measure quality request generation.",
        "task": "testing", "version": "20.0", "edition": "community", "source_revision": PINNED_COMMUNITY_REVISION,
        "workflow_config": config, "relevant_files": sorted(relevant_files),
        "acceptance_criteria": [{"id": "register", "text": "Register an approved synthetic candidate."}],
    })
    store = WorkflowStore(project)
    catalog = load_workflow_catalog(ROOT, project=project, extension_config=config)
    initial, _ = start_workflow(catalog, store, task, workflow="bench-qa", mode="MANUAL", permissions={
        "scope": "disposable", "available": ["test_execution"], "authorized": ["test_execution"],
    })
    run_id = initial["id"]
    resume_workflow(ROOT, store, catalog, run_id)
    decide_approval(store, run_id, "review", "APPROVE", reason="Approve synthetic metadata benchmark only.")
    resume_workflow(ROOT, store, catalog, run_id)
    return run_id


def _runtime_time(result):
    def parse(timestamp):
        return datetime.fromisoformat(timestamp)

    durations = {step["operation"]: round(step["duration_seconds"] * 1000, 3) for step in result["steps"]}
    return {
        "status": result["status"],
        "samples": 1,
        "duration_ms": round((parse(result["ended_at"]) - parse(result["started_at"])).total_seconds() * 1000, 3),
        "step_duration_ms": durations,
        "checks": result["checks"],
        "test_counts": {phase: {key: counts[key] for key in ("total", "native_methods", "failures", "errors")}
                        for phase, counts in result["test_counts"].items()},
    }


def run(args, scratch):
    from eoc.change_detection import detect_changes, snapshot
    from eoc.hooks import load_registry, make_event, select_hooks
    from eoc.local_runner import Runner
    from eoc.quality import run_quality
    from eoc.quality_catalog import aggregate

    def timing(function):
        return measure(lambda _: function(), args.samples, args.memory_samples)

    project = scratch / "project"
    _fixture(project)
    qa_project = scratch / "qa-project"
    plan = _qa_workflow(qa_project, _fixture(qa_project))
    runner = Runner(ROOT, qa_project, state_directory=scratch / "operator")
    clean = snapshot(project)
    changed_path = f"{MODULE_ROOT}/item.py"
    original = (project / changed_path).read_text(encoding="utf-8")
    (project / changed_path).write_text(original + "\n", encoding="utf-8")
    changes = detect_changes(project, baseline=clean)
    unchanged = snapshot(project)
    board = {}
    board["registry_initialization"], registry = timing(lambda: load_registry(ROOT))
    event = make_event(project, "after_python_edit", changes=changes, version="20.0", edition="community")
    board["hook_selection"], selected = timing(lambda: select_hooks(registry, event, profile="FAST"))
    if [hook.id for hook in selected] != ["python-quality"]:
        raise ValueError("benchmark fixture did not select the expected source-local hook")
    for name, suffix in (("single_python", "item.py"), ("single_xml", "records.xml"), ("single_csv", "status.csv")):
        board[name], report = timing(lambda suffix=suffix: run_quality(project, changes=[f"{MODULE_ROOT}/{suffix}"]))
        board[name]["quality_status"] = report["status"]
        board[name]["executed_gates"] = report["metrics"]["executed_gates"]
    board["incremental_validation"], incremental = timing(lambda: run_quality(project, changes=detect_changes(
        project, baseline=clean)))
    board["no_change_validation"], no_change = timing(lambda: run_quality(project, changes=detect_changes(
        project, baseline=unchanged)))
    board["full_module_validation"], full = timing(lambda: run_quality(project, module=MODULE))
    for name, report in (("incremental_validation", incremental), ("no_change_validation", no_change),
                         ("full_module_validation", full)):
        board[name]["quality_status"] = report["status"]
        board[name]["files_selected"] = report["metrics"]["selected_files"]
        board[name]["files_read"] = report["metrics"]["read_files"]
    board["aggregation"], _ = timing(lambda: aggregate(full["results"]))
    board["runner_request_generation"], request = timing(lambda: runner.request(
        module=MODULE, profile="strict", run_id=plan, stage_id="qa"))
    board["runner_request_generation"]["authority_state"] = runner.status(request["request_id"])["state"]
    first = run_quality(project, changes=changes, persist=True)
    board["warm_cache_validation"], warm = timing(lambda: run_quality(project, changes=changes, persist=True))
    board["warm_cache_validation"].update(
        cold_executed_gates=first["metrics"]["executed_gates"],
        warm_executed_gates=warm["metrics"]["executed_gates"],
        cache_hits=warm["metrics"]["cache_hits"],
    )
    board["python_startup"], _ = timing(lambda: subprocess.run(
        [sys.executable, "-c", "pass"], check=True, capture_output=True))
    runtime = {"status": "NOT RUN", "reason": "An existing trusted result was unavailable to the benchmark."}
    board["trusted_result_verification"] = runtime
    if args.trusted_project is not None:
        trusted = Runner(ROOT, args.trusted_project, state_directory=args.trusted_runner_state)
        board["trusted_result_verification"], result = timing(lambda: trusted.results(args.trusted_request))
        board["trusted_result_verification"]["verified_status"] = result["status"]
        runtime = _runtime_time(result)
    return {"schema_version": 1, "environment": hardware(), "operations": board, "runtime_execution": runtime,
            "methodology": {
                "latency_samples_per_operation": args.samples, "python_allocation_samples_per_operation": args.memory_samples,
                "percentile": "p95 uses the nearest rank in sorted latency measurements.",
                "fixture": "Static checks and request generation use an isolated synthetic addon and workflow.",
                "allocations": "Python tracemalloc measures parent-process allocations separately from latency. "
                               "It excludes Python child and Docker process memory.",
                "startup": "Interpreter launch is measured separately and excluded from in-process timings.",
                "runtime": "Elapsed time uses a single existing trusted runner result. Dedicated runtime was not repeated.",
            }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--memory-samples", type=int, default=3)
    parser.add_argument("--trusted-project", type=Path)
    parser.add_argument("--trusted-request")
    parser.add_argument("--trusted-runner-state", type=Path)
    args = parser.parse_args()
    if not 1 <= args.samples <= 200 or not 1 <= args.memory_samples <= 50:
        parser.error("latency samples must be 1 to 200 and allocation samples must be 1 to 50")
    if bool(args.trusted_project) != bool(args.trusted_request) or (args.trusted_runner_state and not args.trusted_project):
        parser.error("supply both a trusted project and request when measuring a local result")
    sys.path.insert(0, str(ROOT))
    with TemporaryDirectory(prefix="eoc-phase7-benchmark-") as directory:
        report = run(args, Path(directory))
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
