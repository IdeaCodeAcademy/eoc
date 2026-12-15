"""Measure local agent routing, package assembly and progressive memory costs."""

import argparse
import gc
import json
import os
import platform
import statistics
import subprocess
import sys
import tracemalloc
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from benchmark_skills import latency

ROOT = Path(__file__).resolve().parents[1]
QUERY = "Add a computed monetary field to purchase.order"
HANDOFF_TASK = {
    "task_id": "benchmark-task",
    "project_id": "synthetic-benchmark-project",
    "objective": QUERY,
    "target_version": "20.0",
    "target_edition": "community",
    "related_rules": ["EOC-ODO-008"],
    "selected_skills": ["odoo-computed-fields"],
}


def units(text):
    return (len(text.encode("utf-8")) + 3) // 4


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def hardware():
    details = {"machine": platform.machine(), "platform": platform.platform(),
               "python": platform.python_version()}
    if sys.platform == "darwin":
        for key, setting in (("chip", "machdep.cpu.brand_string"), ("memory_bytes", "hw.memsize")):
            result = subprocess.run(
                ["/usr/sbin/sysctl", "-n", setting], check=False, capture_output=True, text=True,
            )
            if not result.returncode:
                value = result.stdout.strip()
                details[key] = int(value) if key == "memory_bytes" else value
    elif hasattr(os, "sysconf"):
        try:
            details["memory_bytes"] = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        except (OSError, ValueError):
            pass
    return details


def short_path(filename):
    path = Path(filename)
    if path.is_relative_to(ROOT):
        return path.relative_to(ROOT).as_posix()
    if path.parent.name in {"json", "re", "pathlib"}:
        return f"stdlib/{path.parent.name}/{path.name}"
    return path.name


def allocations(action, samples):
    """Trace peak allocations separately from uninstrumented latency."""
    peaks, retained, locations = [], [], {}
    for _ in range(samples):
        gc.collect()
        tracemalloc.start()
        try:
            baseline = tracemalloc.take_snapshot()
            tracemalloc.reset_peak()
            result = action()
            current, peak = tracemalloc.get_traced_memory()
            peaks.append(peak)
            retained.append(current)
            for difference in tracemalloc.take_snapshot().compare_to(baseline, "lineno"):
                if difference.size_diff <= 0:
                    continue
                frame = difference.traceback[0]
                key = f"{short_path(frame.filename)}:{frame.lineno}"
                locations[key] = locations.get(key, 0) + difference.size_diff
            del result
        finally:
            tracemalloc.stop()
    return {
        "peak_median_bytes": int(statistics.median(peaks)),
        "peak_range_bytes": [min(peaks), max(peaks)],
        "returned_value_median_traced_bytes": int(statistics.median(retained)),
        "largest_retained_locations": [
            {"location": key, "mean_positive_bytes": round(total / samples)}
            for key, total in sorted(locations.items(), key=lambda item: (-item[1], item[0]))[:5]
        ],
    }


def measure(action, samples, memory_samples):
    timing, value = latency(action, samples)
    return {**timing, "python_allocations": allocations(action, memory_samples)}, value


def procedures(catalog, packet=None):
    """Materialize identical evidence-free procedure wrappers in each mode."""
    if packet is not None:
        selected = packet["agent_instructions"]
        return {
            "agents": [{"id": selected["id"], "body": selected["body"]}] if selected else [],
            "skills": [{"name": row["name"], "body": row["body"]} for row in packet.get("skills", [])],
            "resources": [{"path": row["path"], "body": row["body"]} for row in packet.get("skill_resources", [])],
        }
    return {
        "agents": [{"id": name, "body": catalog.load_body(name)} for name in sorted(catalog.agents)],
        "skills": [{"name": name, "body": catalog.skills.load_body(name)} for name in sorted(catalog.skills.skills)],
        "resources": [
            {"path": resource["path"], "body": catalog.skills.load_resource(name, resource["path"])}
            for name, skill in sorted(catalog.skills.skills.items()) for resource in skill.metadata["resources"]
        ],
    }


def comparable_packet(packet, bodies):
    shared = {
        key: value for key, value in packet.items()
        if key not in {"agent_instructions", "skills", "skill_resources", "estimated_units", "layer_estimates"}
    }
    return compact({**shared, "procedures": bodies})


def procedure_statistics(bodies):
    text = "\n".join(row["body"] for group in bodies.values() for row in group)
    return {"loaded": {kind: len(items) for kind, items in bodies.items()}, "body_units": units(text)}


def reload_selected(catalog, packet):
    """Exercise the same lazy file APIs for procedures chosen by the budget."""
    actor = packet["agent_instructions"]
    return {
        "agents": [catalog.load_body(actor["id"])] if actor else [],
        "skills": [catalog.skills.load_body(row["name"]) for row in packet["skills"]],
        "resources": [catalog.skills.load_resource(row["skill"], row["path"]) for row in packet["skill_resources"]],
    }


def context_budget(packet):
    return {key: packet[key] for key in ("status", "budget", "estimated_units", "required_units")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=30)
    parser.add_argument("--memory-samples", type=int, default=3)
    parser.add_argument("--budget", type=int, default=16000)
    args = parser.parse_args()
    if min(args.samples, args.memory_samples, args.budget) < 1:
        parser.error("sample counts and budget must be positive")
    sys.path.insert(0, str(ROOT))
    from eoc.agent_plan import plan_roles
    from eoc.agents import AgentRequest, load_agent_registry, route_agents
    from eoc.context import ContextRequest, build_context
    from eoc.handoff import create_handoff, validate_handoff
    from eoc.rules import load_catalog
    from eoc.skill_context import build_skill_layers, layer_usage

    samples, memory_samples = args.samples, args.memory_samples
    request_fields = {"task": "backend", "query": QUERY, "version": "20.0", "edition": "community"}
    request = AgentRequest(**request_fields)
    initialization, catalog = measure(lambda: load_agent_registry(ROOT), samples, memory_samples)
    routing, route = measure(lambda: route_agents(catalog, request), samples, memory_samples)
    plan, team = measure(lambda: plan_roles(catalog, request, route), samples, memory_samples)
    references = {
        "rule_ids": {rule.id for rule in load_catalog(ROOT).rules},
        "skill_ids": set(catalog.skills.skills) | {skill.id for skill in catalog.skills.skills.values()},
    }

    def handoff_create():
        return create_handoff(catalog, "odoo-backend-developer", "odoo-code-reviewer", HANDOFF_TASK, **references)

    generated, handoff = measure(handoff_create, samples, memory_samples)
    validation, verdict = measure(lambda: validate_handoff(
        catalog, handoff, project_id=HANDOFF_TASK["project_id"], target_version=request.version,
        target_edition=request.edition, **references,
    ), samples, memory_samples)
    if not verdict["valid"] or route["primary"] != "odoo-backend-developer":
        raise RuntimeError("the fixed benchmark route or handoff no longer satisfies its fixture")

    dynamic_request = ContextRequest(
        **request_fields, budget=args.budget, agent="auto", include_skills=True, format="markdown",
    )

    def progressive():
        return build_context(ROOT, dynamic_request)

    def exhaustive_overlay():
        packet = progressive()
        return comparable_packet(packet, procedures(catalog))

    context, dynamic = measure(progressive, samples, memory_samples)
    if dynamic["status"] != "OK":
        raise RuntimeError("benchmark's selected packet overflowed; select a larger comparison budget")
    exhaustive_time, exhaustive_text = measure(exhaustive_overlay, samples, memory_samples)
    eager_load, eager_bodies = measure(lambda: procedures(catalog), samples, memory_samples)
    lazy_load, _ = measure(lambda: reload_selected(catalog, dynamic), samples, memory_samples)
    progressive_bodies = procedures(catalog, dynamic)
    emitted_metrics = procedure_statistics(progressive_bodies)
    full_metrics = procedure_statistics(eager_bodies)
    emitted_metrics["comparable_packet_units"] = units(comparable_packet(dynamic, progressive_bodies))
    full_metrics["comparable_packet_units"] = units(exhaustive_text)

    phase4_core = ContextRequest(**request_fields, budget=8000, format="markdown")
    phase4_skills = replace(phase4_core, include_skills=True)

    def older_cost_path(packet, *, groups=None):
        return layer_usage(packet)

    def load_again(*items, **options):
        options["catalog"] = None
        return build_skill_layers(*items, **options)

    baseline_4, _ = measure(lambda: build_context(ROOT, phase4_core), samples, memory_samples)
    current_4, expected = measure(lambda: build_context(ROOT, phase4_skills), samples, memory_samples)
    with patch("eoc.skills.load_skill_registry", new=lambda *args, **kwargs: catalog.skills):
        reused, actual = measure(lambda: build_context(ROOT, phase4_skills), samples, memory_samples)
    if actual != expected:
        raise RuntimeError("catalogue-reuse ablation changed the resulting Phase 4 packet")
    with patch("eoc.skill_context.layer_usage", new=older_cost_path):
        full_layer_measurement, actual = measure(lambda: build_context(ROOT, phase4_skills), samples, memory_samples)
    if actual != expected:
        raise RuntimeError("full-layer-recalculation ablation changed the resulting Phase 4 packet")
    with patch("eoc.skill_context.build_skill_layers", new=load_again):
        duplicate_metadata, actual = measure(progressive, samples, memory_samples)
    if actual != dynamic:
        raise RuntimeError("duplicate-metadata ablation changed the resulting Phase 5 packet")

    report = {
        "environment": hardware(),
        "workload": {**request_fields, "profile": "role default", "local_source_index": "not requested",
                     "benchmark_handoff": "synthetic, no runtime or source claim", "comparison_budget": args.budget},
        "samples_per_latency": samples, "samples_per_memory": memory_samples,
        "estimate": "ceil UTF-8 bytes / 4; not provider tokens",
        "methodology": {
            "latency": "In-process wall clock, warmed checkout after initial load, nearest-rank p95; no tracing during latency runs.",
            "memory": "Median and min/max of separate tracemalloc runs, GC before each run. Peak excludes interpreter RSS, SQLite native allocations and OS cache. Retained locations are final positive allocations, not causal attribution of every peak.",
            "comparison": "Same normal selected packet, rules and task, with only the agent and skill procedure sets replaced by the full library for the exhaustive control. Both contexts use the same compact JSON comparison wrapper. Full overlay has no budget gate.",
        },
        "latency": {
            "registry_initialization": initialization, "routing": routing, "team_plan": plan,
            "handoff_generation": generated, "handoff_validation": validation, "agent_context": context,
            "exhaustive_overlay": exhaustive_time, "exhaustive_body_load": eager_load, "selected_body_load": lazy_load,
        },
        "progressive": {**emitted_metrics, "budget": context_budget(dynamic),
                        "primary": route["primary"], "planned_stages": len(team["stages"])},
        "exhaustive": full_metrics,
        "body_reduction_percent": round(100 * (1 - emitted_metrics["body_units"] / full_metrics["body_units"]), 2),
        "comparable_packet_reduction_percent": round(
            100 * (1 - emitted_metrics["comparable_packet_units"] / full_metrics["comparable_packet_units"]), 2,
        ),
        "budget_checks": {
            "standard_example": context_budget(build_context(ROOT, replace(dynamic_request, budget=8000))),
            "intentional_overflow": context_budget(build_context(ROOT, replace(dynamic_request, budget=35))),
        },
        "memory_investigation": {
            "phase4_no_skill_context": baseline_4,
            "phase4_skill_context_current": current_4,
            "phase4_skill_context_preloaded_metadata": reused,
            "phase4_skill_context_recompute_all_layer_costs": full_layer_measurement,
            "phase5_agent_context_duplicate_skill_registry": duplicate_metadata,
            "phase5_agent_context_current": context,
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
