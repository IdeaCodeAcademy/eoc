"""Compare full-library materialization with EOC's progressive loading."""

import argparse
import json
import math
import platform
import statistics
import sys
import tracemalloc
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
QUERY = "Add a computed monetary field to purchase.order"


def latency(action, sample_count: int):
    samples = []
    result = None
    for _ in range(sample_count):
        start = perf_counter()
        result = action()
        samples.append((perf_counter() - start) * 1000)
    ordered = sorted(samples)
    p95 = ordered[math.ceil(len(ordered) * 0.95) - 1]
    return {"median_ms": round(statistics.median(samples), 3), "p95_ms": round(p95, 3)}, result


def memory(action) -> int:
    tracemalloc.start()
    try:
        action()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=30)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    sys.path.insert(0, str(ROOT))
    from eoc.context import ContextRequest, build_context, render
    from eoc.skill_context import text_units
    from eoc.skills import (
        SkillRequest,
        load_skill_registry,
        resolve_dependencies,
        select_skills,
    )

    initialization, catalog = latency(lambda: load_skill_registry(ROOT), args.samples)
    metadata, _ = latency(lambda: [skill.record() for skill in catalog.skills.values()], args.samples)
    request = SkillRequest(query=QUERY, task="backend", version="20.0", edition="community")
    matching, selection = latency(lambda: select_skills(catalog, request), args.samples)
    dependency, _ = latency(lambda: resolve_dependencies(catalog, (selection["primary"],), request), args.samples)
    core = {"task": "backend", "query": QUERY, "version": "20.0", "edition": "community", "budget": 8000}
    normal_request = ContextRequest(**core)
    dynamic_request = ContextRequest(**core, include_skills=True)

    def load_everything():
        bodies = [catalog.load_body(name) for name in sorted(catalog.skills)]
        resources = [catalog.load_resource(skill.name, resource["path"])
                     for skill in catalog.skills.values() for resource in skill.metadata["resources"]]
        return bodies, resources

    def load_selected():
        return [catalog.load_body(name) for name in selection["ordering"]], []

    def exhaustive_context():
        bodies, resources = load_everything()
        base = render(build_context(ROOT, normal_request), "markdown")
        return "\n".join([base, *bodies, *resources]) + "\n"

    def progressive_context():
        return build_context(ROOT, dynamic_request)

    entire_latency, (all_bodies, all_resources) = latency(load_everything, args.samples)
    dynamic_latency, _ = latency(load_selected, args.samples)
    entire_context_time, full = latency(exhaustive_context, args.samples)
    progressive_context_time, progressive = latency(progressive_context, args.samples)
    if progressive["status"] != "OK":
        raise RuntimeError("benchmark's dynamic packet exceeded its fixed budget")
    dynamic_bodies = [row["body"] for row in progressive["skills"]]
    dynamic_resources = [row["body"] for row in progressive["skill_resources"]]
    full_body_units = text_units("\n".join(all_bodies))
    progressive_body_units = text_units("\n".join(dynamic_bodies))
    full_context_units = text_units(full)
    progressive_context_units = progressive["estimated_units"]
    report = {
        "environment": {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine()},
        "workload": core, "samples_per_stage": args.samples,
        "scope": "Same request and target. Exhaustive materialization combines the existing packet with all registered bodies and resources without a final budget gate. Progressive EOC context applies the requested gate. Body-only comparison uses identical joining and excludes wrappers in both modes.",
        "estimation": "ceiling of UTF-8 bytes / 4; no provider tokenizer", "percentile": "nearest rank p95",
        "memory_measurement": "tracemalloc peak bytes in a separate single run per mode; Python allocations only",
        "initialize_registry": initialization, "materialize_level_1_metadata": metadata,
        "select_metadata": matching, "resolve_dependencies": dependency,
        "exhaustive": {"loaded_skills": len(all_bodies), "loaded_resources": len(all_resources),
                       "body_units": full_body_units, "context_units": full_context_units,
                       "load": entire_latency, "context": entire_context_time,
                       "peak_python_bytes": memory(exhaustive_context)},
        "progressive": {"loaded_skills": len(dynamic_bodies), "loaded_resources": len(dynamic_resources),
                        "body_units": progressive_body_units, "context_units": progressive_context_units,
                        "load": dynamic_latency, "context": progressive_context_time,
                        "peak_python_bytes": memory(progressive_context)},
        "body_reduction_percent": round(100 * (1 - progressive_body_units / full_body_units), 2),
        "whole_packet_reduction_percent": round(100 * (1 - progressive_context_units / full_context_units), 2),
    }
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
