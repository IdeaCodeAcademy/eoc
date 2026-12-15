"""Replay the Phase 6.1 purchase context against an authorized Community checkout."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from measure_workflow_context import (
    ROOT,
    StageBlocked,
    _build_context,
    load_project,
    load_workflow_catalog,
    plan_workflow,
    previous_artifacts,
    source_status,
    stages_for,
)

from eoc.memory_store import MemoryStore
from eoc.source_index import scan

CONFIG = "eoc.local.yaml"
ALLOWED = {"knowledge_read", "code_proposal", "test_generation", "source_read", "source_discovery"}


def measure(project, stage, task, previous, budget):
    start = perf_counter()
    try:
        package = _build_context(ROOT, project, stage, {**task, "budget": budget}, previous, ALLOWED)
    except StageBlocked as error:
        return {"budget": budget, "status": error.code, **error.details}
    duration = round(1000 * (perf_counter() - start), 2)
    body = package["context"].encode()
    report = package.get("memory_report", {})
    used = package["estimated_units"]
    if used != (len(body) + 4) // 4 or used > budget:
        raise ValueError("inconsistent packet measurement")
    return {
        "budget": budget, "status": "OK", "context_ms": duration, "estimated_units": used,
        "remaining": budget - used, "context_bytes": len(body),
        "memory_status": report.get("status", "disabled"), "memory_units": report.get("estimated_units", 0),
        "selected": len(report.get("selected", [])), "excluded": len(report.get("excluded", [])),
        "sha256": hashlib.sha256(body).hexdigest(),
    }


def replay(project, checkout):
    config = {"discovery": {"version": "20.0", "edition": "community", "sources": [
        {"name": "community", "type": "community", "path": str(checkout.resolve(strict=True)),
         "addons": ["odoo/addons", "addons"]},
        *({"name": name, "type": name, "path": name, "optional": True} for name in ("enterprise", "custom", "oca")),
    ]}}
    (project / CONFIG).write_text(json.dumps(config))
    source = load_project(project, config=CONFIG)
    catalog = load_workflow_catalog(ROOT)
    task, published = stages_for("purchase", catalog, project, CONFIG)
    if (len(source.sources) != 1 or source.sources[0].revision != task["source_revision"]
            or source.sources[0].dirty is not False):
        raise ValueError("expected the clean Community revision recorded in the purchase fixture")
    scan(source)
    status = source_status(source)
    if status["state"] != "CURRENT":
        raise ValueError("source index is not current")
    stages = {stage["id"]: stage for stage in plan_workflow(catalog, task, "feature-development")["stages"]}
    stage = stages["design"]
    previous = previous_artifacts(stage, stages, published)
    baseline = measure(project, stage, task, previous, 8000)
    store = MemoryStore(project, root=ROOT)
    store.initialize()
    row = store.add({
        "type": "engineering_lesson", "title": "Purchase approval boundary fixture",
        "problem": "Approval behavior may differ at equality.",
        "resolution": "Test below, equal and above the threshold for each company.",
        "summary": "Synthetic replay of the purchase approval boundary criteria.",
        "models": ["purchase.order"], "editions": ["community"], "versions": ["20.0"],
        "evidence": [{"origin": "catalog", "path": "examples/phase-6-purchase-workflow/task.json"}],
    }, origin="fixture")
    for action in ("review", "approve", "activate"):
        store.transition(row["id"], action, actor="fixture-reviewer", reason="Isolated purchase replay")
    (project / ".eoc/recall.json").write_text(json.dumps({"enabled": True}))
    trials = [measure(project, stage, task, previous, cap) for cap in (7983, 7984, 8000, 16000)]
    # An admitted synthetic memory carries a fresh local UUID on each run.
    for trial in trials:
        if trial.get("selected"):
            del trial["sha256"]
    return {
        "stage": "feature-development/design", "profile": task["profile"], "revision": task["source_revision"],
        "index": status["state"], "module_count": status["counts"]["by_kind"]["module"],
        "method": "Single offline builds. Timings include context construction and rendering, exclude scan and fixture creation.",
        "fixture": "Temporary project, isolated approval lifecycle, Community static index, no native invocation.",
        "baseline": baseline, "with_recall": trials,
        "same_packet_at_8000": baseline["sha256"] == trials[2]["sha256"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--community", required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        print(json.dumps(replay(Path(tmp), args.community), sort_keys=True, indent=2))
