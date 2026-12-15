"""Measure exact context categories for Phase 6.1 stage packets."""
import argparse
import copy
import hashlib
import json
import re
import statistics
import sys
import tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc import context
from eoc.source_index import status as source_status
from eoc.source_project import load_project
from eoc.workflow_adapters import StageBlocked, _build_context
from eoc.workflow_catalog import load_workflow_catalog, plan_workflow
from eoc.workflow_engine import normalize_task
from eoc.workflow_store import digest

URL = re.compile(r"https://[^\s)>'\"]+")


def units(value):
    return (len(value.encode("utf-8")) + 3) // 4


def body_identity(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def stages_for(label, catalog, purchase_path, source_config):
    if label == "computed":
        return normalize_task({
            "objective": "Add a computed monetary field to purchase.order",
            "model": "purchase.order", "gap_classification": "EXTENSION",
        }, budget=8000, profile="minimal"), {}
    case = ROOT / "examples/phase-6-purchase-workflow"
    task = normalize_task(json.loads((case / "task.json").read_text()), budget=8000,
                          profile="minimal", source_config=source_config if purchase_path else None)
    published = json.loads((case / "observed.json").read_text())
    return task, published["artifacts"]


def previous_artifacts(stage, definitions, published):
    previous = {}
    for parent in stage["depends_on"]:
        if not definitions[parent]["included"] or definitions[parent]["type"] == "approval":
            continue
        if published:
            if parent in published:
                previous[parent] = {"id": f"recorded-{parent}", "hash": published[parent]["content_sha256"]}
        else:
            content = [{"sequence": number, "note": f"Synthetic predecessor note {number:03d} for {parent}."}
                       for number in range(128)]
            previous[parent] = {"id": f"fixture-{parent}", "hash": digest(content)}
    return previous


def breakdown(packet):
    base = context.render(packet, "markdown")
    def without(overrides):
        return units(base) - units(context.render({**packet, **overrides}, "markdown"))
    exclusive = {}
    for name, key, empty in (
        ("agent_instructions", "agent_instructions", None),
        ("mandatory_rules", "mandatory_rules", []),
        ("optional_rules", "rules", []),
        ("knowledge", "knowledge", []),
        ("skill_instructions", "skills", []),
        ("skill_resources", "skill_resources", []),
        ("handoff_content", "agent_handoff", None),
        ("capability_information", "agent_capabilities", {}),
        ("critical_warnings", "warnings", []),
        ("open_evidence", "missing_evidence", []),
    ):
        exclusive[name] = without({key: empty}) if key in packet else 0
    source = packet.get("source_evidence", [])
    for name in ("gap", "impact", "inheritance", "references"):
        exclusive["source_" + name] = without({
            "source_evidence": [
                item for item in source
                if (name != "references" or not item.get("evidence"))
                and (name == "references" or name not in item)
            ],
        }) if source else 0
    urls = URL.findall(base)
    repeated = {url: urls.count(url) for url in sorted(set(urls)) if urls.count(url) > 1}
    return {
        "marginal_rendered_units": exclusive,
        "duplicate_url_occurrences": sum(count - 1 for count in repeated.values()),
        "duplicate_url_bytes_before_compaction": sum(len(url.encode("utf-8")) * (count - 1) for url, count in repeated.items()),
        "rule_ids": [rule["id"] for rule in packet["mandatory_rules"]],
        "mandatory_rule_sha256": {rule["id"]: body_identity(rule["content"]) for rule in packet["mandatory_rules"]},
        "skill_names": [item["name"] for item in packet.get("skills", [])],
    }


def execute(project, stage, task, previous, traced=False):
    first = {}
    last = None
    original = context.measure
    def capture(packet, format):
        nonlocal last
        last = packet
        result = original(packet, format)
        if not first:
            first.update(copy.deepcopy(packet))
        return result
    start = perf_counter()
    with patch.object(context, "measure", new=capture):
        try:
            package = _build_context(ROOT, project, stage, task, previous,
                                     {"knowledge_read", "code_proposal", "test_generation"}
                                     | ({"source_read", "source_discovery"} if task.get("source_config") else set()))
            status = {"status": "OK", "estimated_units": package["estimated_units"],
                      "context_length": len(package["context"].encode("utf-8")), "metadata": package["metadata"]}
        except StageBlocked as error:
            status = {"status": error.code, **error.details}
    duration = (perf_counter() - start) * 1000
    if traced:
        return duration, status
    detail = breakdown(first) if first else {}
    if first:
        detail["essential_context_units"] = first["estimated_units"]
        if "workflow_contract" in first:
            detail["stage_envelope_units"] = units(context.render(first, "markdown")) - units(
                context.render({**first, "workflow_contract": None}, "markdown")
            )
        elif status["status"] != "OK":
            detail["stage_envelope_units"] = status["required_units"] - first["estimated_units"]
        else:
            detail["stage_envelope_units"] = 8000 - first["budget"]
        detail["gap_reference_count"] = sum("gap" in item for item in first.get("source_evidence", ()))
    metadata = status.pop("metadata", None)
    accepted = metadata or first.get("workflow_contract", {})
    for label, key in (("output_contract_units", "output_contract"), ("handoff_envelope_units", "predecessor_handoffs"),
                       ("criteria_units", "criteria")):
        value = accepted.get(key)
        detail[label] = units(json.dumps(value, ensure_ascii=False, separators=(",", ":"))) if value else 0
    if last is not None and status["status"] == "OK":
        detail["emitted"] = breakdown(last)
        detail["accepted_source_items"] = [
            {key: item[key] for key in ("id", "kind") if key in item}
            for item in last.get("source_evidence", ())
        ]
    return duration, {**status, **detail}


def workflow_measure(label, project, catalog, source_config, samples, trace_samples):
    task, published = stages_for(label, catalog, project if label == "purchase" and source_config else None, source_config)
    plan = plan_workflow(catalog, task, "feature-development")
    definitions = {stage["id"]: stage for stage in plan["stages"]}
    results = {}
    for stage in plan["stages"]:
        row = {"stage_type": stage["type"], "agent": stage.get("agent"), "included": stage["included"]}
        if not stage["included"]:
            results[stage["id"]] = {**row, "status": "SKIPPED_BY_PLAN"}
        elif stage["type"] != "agent":
            results[stage["id"]] = {**row, "status": "NO_AGENT_CONTEXT", "operation": stage.get("operation", stage.get("action"))}
        else:
            previous = previous_artifacts(stage, definitions, published)
            durations = []
            for _ in range(samples):
                duration, data = execute(project, stage, task, previous)
                durations.append(duration)
            peaks = []
            for _ in range(trace_samples):
                tracemalloc.start()
                try:
                    execute(project, stage, task, previous, traced=True)
                    peaks.append(tracemalloc.get_traced_memory()[1])
                finally:
                    tracemalloc.stop()
            results[stage["id"]] = {**row, **data, "latency_median_ms": round(statistics.median(durations), 3),
                                    "peak_python_bytes_median": int(statistics.median(peaks))}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path)
    parser.add_argument("--source-config")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--trace-samples", type=int, default=1)
    args = parser.parse_args()
    if min(args.samples, args.trace_samples) < 1:
        parser.error("sample counts must be positive")
    if bool(args.project) != bool(args.source_config):
        parser.error("use --project and --source-config together for an explicitly authorized source index")
    catalog = load_workflow_catalog(ROOT)
    source = None
    if args.project:
        configured = load_project(args.project, config=args.source_config, version="20.0", edition="community")
        observation = source_status(configured)
        if observation["state"] != "CURRENT":
            parser.error("the selected source index must be current")
        source = next(({"revision": row["revision"], "dirty": row["dirty"]} for row in observation["sources"]
                       if row["origin"] == "community"), None)
        if source != {"revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0", "dirty": False}:
            parser.error("the selected Community source must match the pinned clean benchmark revision")
    with TemporaryDirectory(prefix="eoc-p61-context-analysis-") as fixture:
        computed = workflow_measure("computed", Path(fixture), catalog, None, args.samples, args.trace_samples)
        purchase = workflow_measure("purchase", args.project or Path(fixture), catalog, args.source_config,
                                    args.samples, args.trace_samples)
    print(json.dumps({"budget": 8000, "compute_workflow": computed, "purchase_workflow": purchase,
                      "purchase_indexed_source_used": bool(source), "source": source, "samples": args.samples,
                      "trace_samples": args.trace_samples}, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
