"""Measure local workflow planning, persistence, approval and context overhead."""

import argparse
import gc
import json
import math
import statistics
import sys
import tempfile
import tracemalloc
from itertools import count
from pathlib import Path
from time import perf_counter

from benchmark_agents import hardware

ROOT = Path(__file__).resolve().parents[1]
QUERY = "Add a computed monetary field to purchase.order"
MODE = "DRY_RUN"
WORKFLOW = "feature-development"
GATE = "design-approval"
SOURCE_BASELINE = 7777


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def units(text):
    return (len(text.encode("utf-8")) + 3) // 4


def measure(action, count_time, count_memory, *, setup=lambda: None):
    """Keep independent setup and memory tracing outside latency samples."""
    times, peaks = [], []
    for _ in range(count_time):
        fixture = setup()
        start = perf_counter()
        result = action(fixture)
        times.append((perf_counter() - start) * 1000)
    for _ in range(count_memory):
        fixture = setup()
        gc.collect()
        tracemalloc.start()
        try:
            action(fixture)
            peaks.append(tracemalloc.get_traced_memory()[1])
        finally:
            tracemalloc.stop()
    times.sort()
    return {
        "median_ms": round(statistics.median(times), 3),
        "p95_ms": round(times[math.ceil(0.95 * len(times)) - 1], 3),
        "python_peak_median_bytes": int(statistics.median(peaks)),
        "python_peak_range_bytes": [min(peaks), max(peaks)],
    }, result


def run_benchmark(args, scratch):
    from eoc.agent_cli import references
    from eoc.context import ContextRequest, build_context
    from eoc.handoff import create_handoff, validate_handoff
    from eoc.workflow_adapters import execute_stage
    from eoc.workflow_catalog import load_workflow_catalog, plan_workflow
    from eoc.workflow_engine import (
        _binding,
        decide_approval,
        normalize_task,
        resume_workflow,
        start_workflow,
        workflow_report,
    )
    from eoc.workflow_store import WorkflowStore, approval_status, digest

    samples, memory_samples = args.samples, args.memory_samples
    sequence = count(1)

    def project():
        path = scratch / f"fixture-{next(sequence)}"
        path.mkdir()
        return path

    def timing(action, setup=lambda: None):
        return measure(action, samples, memory_samples, setup=setup)

    catalog_initialization, catalog = timing(lambda _: load_workflow_catalog(ROOT))
    normalized = normalize_task({
        "objective": QUERY, "task": "backend", "model": "purchase.order",
        "gap_classification": "EXTENSION",
    }, budget=args.budget, profile="minimal")
    synthetic = {**normalized, "synthetic": True}
    planning, plan = timing(lambda _: plan_workflow(catalog, synthetic, WORKFLOW))
    initial_state = {
        "state": "PLANNED", "mode": MODE, "task": {"objective": QUERY},
        "plan": {"stages": [{"id": "measure", "depends_on": []}]},
        "stages": {"measure": {"state": "PLANNED", "attempts": 0}},
    }

    def seed():
        store = WorkflowStore(project())
        run, _ = store.create(initial_state)
        return store, run["id"]

    def create_workflow(store):
        return start_workflow(catalog, store, synthetic, workflow=WORKFLOW, mode=MODE)[0]

    run_initialization, _ = timing(create_workflow, lambda: WorkflowStore(project()))
    sqlite_initialization, _ = timing(lambda store: store.create(initial_state), lambda: WorkflowStore(project()))
    initial_store, initial_run_id = seed()
    sqlite_read, _ = timing(lambda _: initial_store.snapshot(initial_run_id))

    def transition(pair):
        store, run_id = pair

        def update(run, tx):
            run["state"] = "READY"
            run["stages"]["measure"]["state"] = "READY"

        store.transact(run_id, update, reason="Synthetic benchmark transition")

    stage_transition, _ = timing(transition, seed)

    def at_approval():
        store = WorkflowStore(project())
        run = create_workflow(store)
        ready = resume_workflow(ROOT, store, catalog, run["id"])
        if ready["stages"][GATE]["state"] != "WAITING_APPROVAL":
            raise RuntimeError("benchmark feature fixture did not reach its approval gate")
        return store, run["id"]

    def approval_commit(pair):
        store, run_id = pair
        return decide_approval(store, run_id, GATE, "APPROVE", actor="benchmark operator",
                               reason="Approve the isolated synthetic fixture")

    approval_write, approved = timing(approval_commit, at_approval)
    if approved["stages"][GATE]["state"] != "APPROVED":
        raise RuntimeError("benchmark approval did not persist")

    def after_approval():
        pair = at_approval()
        approval_commit(pair)
        return pair

    validator_store, validator_run = after_approval()
    approval_stage = next(spec for spec in plan["stages"] if spec["id"] == GATE)

    def validate_approval(_):
        def check(snapshot, tx):
            return approval_status(tx.approvals(GATE), _binding(snapshot, tx, approval_stage))

        return validator_store.transact(validator_run, check)

    approval_validation, outcome = timing(validate_approval)
    if outcome != "APPROVED":
        raise RuntimeError("benchmark approval did not validate against its bound inputs")

    def resume(pair):
        return resume_workflow(ROOT, pair[0], catalog, pair[1])

    resume_latency, completed = timing(resume, after_approval)
    if completed["state"] != "COMPLETED":
        raise RuntimeError("benchmark synthetic resume did not finish")

    receipt_store, receipt_run = after_approval()
    bytes_before_resume = receipt_store.path.stat().st_size
    resume((receipt_store, receipt_run))
    artifacts = receipt_store.artifacts(receipt_run)
    audit_latency, audit_text = timing(lambda _: compact(receipt_store.history(receipt_run)))
    workflow_report_latency, _ = timing(lambda _: workflow_report(receipt_store, receipt_run))

    known = references(ROOT, catalog.agents)
    handoff_task = {
        "task_id": "benchmark-fixture", "project_id": receipt_store.project_id,
        "target_version": "20.0", "target_edition": "community", "objective": QUERY,
        "related_rules": ["EOC-ODO-008"], "selected_skills": ["odoo-computed-fields"],
    }
    handoff_generation, handoff = timing(
        lambda _: create_handoff(catalog.agents, "odoo-backend-developer", "odoo-code-reviewer", handoff_task, **known),
    )
    handoff_validation, verdict = timing(lambda _: validate_handoff(
        catalog.agents, handoff, project_id=receipt_store.project_id, target_version="20.0", target_edition="community", **known,
    ))
    if not verdict["valid"]:
        raise RuntimeError("benchmark Phase 5 handoff was not accepted")

    # No native invocation or source reader is enabled for this context fixture.
    context_root = project()
    context_task = {**normalized, "available": ["knowledge_read", "code_proposal", "test_generation"],
                    "authorized": ["knowledge_read", "code_proposal", "test_generation"], "target_scope": "local"}
    details = {spec["id"]: spec for spec in plan["stages"]}

    def prior_artifacts(spec):
        return {
            parent: {
                "id": f"fixture-{parent}",
                "content": [{"sequence": number, "note": f"Synthetic predecessor note {number:03d} for {parent}."}
                            for number in range(128)],
            }
            for parent in spec.get("depends_on", ()) if details[parent].get("included") and details[parent]["type"] != "approval"
        }

    def bench_context(spec, prior):
        return timing(lambda _: execute_stage(ROOT, context_root, spec, context_task, prior, mode="MANUAL"))

    context_results = {}
    for spec in plan["stages"]:
        if spec["type"] != "agent" or not spec["included"]:
            continue
        previous = prior_artifacts(spec)
        for item in previous.values():
            item["hash"] = digest(item["content"])
        interval, result = bench_context(spec, previous)
        package = result.get("outputs", {}).get("manual_package")
        row = {**interval, "agent": spec["agent"], "result": result["status"], "error": result.get("error_code"),
               "required_units": result.get("required_units"), "estimated_units": None,
               "predecessor_refs": len(previous), "execution": result.get("actual_invocation", "NOT RUN")}
        if package is not None:
            metadata = package["metadata"]
            oversized_metadata = {**metadata, "inline_predecessors": {key: item["content"] for key, item in previous.items()}}
            row.update(estimated_units=package["estimated_units"], envelope_units=units(json.dumps(metadata, ensure_ascii=False)),
                       metadata_with_inline_predecessor_units=units(json.dumps(oversized_metadata, ensure_ascii=False)))
            if any(item["content"][0]["note"] in package["context"] for item in previous.values()):
                raise RuntimeError("a whole predecessor artifact was copied into the context")
        context_results[spec["id"]] = row

    phase5_request = ContextRequest(
        "backend", QUERY, "20.0", "community", args.budget, format="markdown", agent="odoo-backend-developer",
        include_skills=True, profile="minimal", agent_profile_explicit=True, project=context_root,
    )
    phase5_latency, phase5_packet = timing(lambda _: build_context(ROOT, phase5_request))

    return {
        "environment": hardware(),
        "sample_counts": {"latency_per_operation": samples, "traced_runs_per_operation": memory_samples},
        "workload": {"objective": QUERY, "edition": "community", "version": "20.0", "profile": "minimal",
                     "workflow": WORKFLOW, "context_budget": args.budget, "engine_resume_mode": MODE},
        "methodology": {
            "latency": "In-process wall clock, nearest-rank p95. Fixture creation for measured operations is excluded unless the operation is expressly an initialization.",
            "memory": "Separate tracemalloc runs after garbage collection and fixture setup. Reports Python allocation peaks, not process RSS, SQLite native allocations, or filesystem cache.",
            "context": "Manual package generation with an isolated local fixture and no source index. References represent synthetic predecessor artifacts, whose bodies are never loaded into the context. No model is invoked.",
        },
        "operations": {
            "catalog_initialization": catalog_initialization, "workflow_planning": planning,
            "workflow_initialization_with_plan_and_sqlite": run_initialization, "sqlite_initialize_and_persist": sqlite_initialization,
            "sqlite_snapshot_read": sqlite_read, "stage_transition_and_audit_commit": stage_transition,
            "human_approval_commit": approval_write, "approval_binding_read_and_validation": approval_validation,
            "handoff_generation": handoff_generation, "handoff_validation": handoff_validation, "resume_after_approval": resume_latency,
            "audit_read_and_export": audit_latency, "workflow_report": workflow_report_latency,
        },
        "stage_context": context_results,
        "context_reference": {
            "historical_phase5_pinned_source_units": SOURCE_BASELINE,
            "phase5_format_same_local_task": {**phase5_latency, "status": phase5_packet["status"],
                                              "estimated_units": phase5_packet["estimated_units"]},
            "historical_comparison": "The Phase 5 published figure uses pinned indexed source. This benchmark does not use source. The historical number is a reference, not a paired saving.",
        },
        "artifact_storage": {
            "workflow_db_bytes_before_resume": bytes_before_resume,
            "workflow_db_bytes_after_resume": receipt_store.path.stat().st_size,
            "artifact_rows": len(artifacts),
            "artifact_content_json_bytes": sum(len(compact(row["content"]).encode("utf-8")) for row in artifacts),
            "audit_event_rows": len(receipt_store.history(receipt_run)), "audit_json_bytes": len(audit_text.encode("utf-8")),
            "final_state": completed["state"], "hosted_invocation": "NOT RUN", "odoo_runtime": "NOT RUN",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=20)
    parser.add_argument("--memory-samples", type=int, default=3)
    parser.add_argument("--budget", type=int, default=8000)
    args = parser.parse_args()
    if min(args.samples, args.memory_samples, args.budget) < 1:
        parser.error("sample counts and context budget must be positive")
    sys.path.insert(0, str(ROOT))
    with tempfile.TemporaryDirectory(prefix="eoc-phase6-benchmark-") as scratch:
        report = run_benchmark(args, Path(scratch))
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
