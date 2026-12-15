"""Measure Phase 8 on generated records in fresh, automatically removed projects."""

import argparse
import json
import sqlite3
import subprocess
import sys
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from benchmark_agents import hardware
from benchmark_workflows import measure

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc import memory_database as sql
from eoc.context import ContextRequest, build_context
from eoc.memory_search import search
from eoc.memory_store import MemoryStore

TARGET = {"version": "20.0", "edition": "community"}
QUERY = "purchase approval"


def sample(index):
    topic = "purchase approval" if index % 100 == 0 else f"scenario{index % 100:02}"
    return {
        "type": "engineering_lesson", "title": f"Fixture {topic} sample{index:05}",
        "summary": f"Check the fixture boundary for case {index}.",
        "problem": "An ambiguous condition can change behavior.", "resolution": "Check the equality boundary.",
        "versions": ["20.0"], "editions": ["community"],
        "scope": "task" if index % 5 == 1 else "project",
        "evidence": [{"origin": "catalog", "path": "evaluations/phase-7-platform-evidence.json"}],
    }


def initialize_synthetic(project, size, fallback):
    store = MemoryStore(project, task_id="isolated-fixture", force_fallback=fallback)
    start = perf_counter()
    backend = store.initialize()["backend"]
    setup = round((perf_counter() - start) * 1000, 3)
    records = [sample(index) for index in range(size)]
    start = perf_counter()
    rows = store.add_many(records, origin="fixture")
    elapsed = perf_counter() - start
    del records
    start = perf_counter()
    # Exercise every transition and history write. Batch the setup commits only.
    with (
        sql.transaction(store, write=True) as db,
        patch.object(sql, "transaction", lambda subject, *, write: nullcontext(db)),
    ):
        for row in rows:
            for action in ("review", "approve", "activate"):
                store.transition(row["id"], action, actor="fixture-reviewer", reason="Isolated synthetic fixture")
    activation_seconds = perf_counter() - start
    if store.stats()["counts"] != {"ACTIVE": size}:
        raise ValueError("unexpected synthetic lifecycle state")
    return store, rows[0]["id"], {
        "backend": backend, "active": size, "initialize_ms": setup, "insert_ms": round(elapsed * 1000, 3),
        "insert_records_per_second": round(size / elapsed, 2),
        "batched_fixture_lifecycle_ms": round(activation_seconds * 1000, 3),
    }


def storage(store):
    with sql.transaction(store) as db:
        try:
            pages = dict(db.execute("SELECT name, sum(pgsize) FROM dbstat GROUP BY name"))
        except sqlite3.OperationalError:
            pages = {}
    return {
        "sqlite_bytes": store.path.stat().st_size,
        "lexical_index_bytes": sum(value for key, value in pages.items()
                                   if key in {"keywords", "keyword_owner"} or key.startswith("lexicon_")) or None,
    }


def startup(project, code, samples):
    def launch(_):
        subprocess.run([sys.executable, "-B", "-c", code, str(project)], check=True, cwd=ROOT, capture_output=True)
    metrics, _ = measure(launch, samples, 1)
    return {key: metrics[key] for key in ("median_ms", "p95_ms")}


def benchmark(project, size, fallback, trials, samples):
    writer, first, result = initialize_synthetic(project, size, fallback)
    reader = MemoryStore(project, force_fallback=fallback)
    result["storage"] = storage(reader)
    start = perf_counter()
    status = reader.rebuild()
    result["rebuild_ms"] = round((perf_counter() - start) * 1000, 3)
    if status["backend"] != result["backend"]:
        raise ValueError("rebuild changed the configured backend")

    def latency(key, action, count=trials):
        result[key], output = measure(lambda _: action(), count, 1)
        return output

    exact = latency("exact_search", lambda: search(reader, "sample00000", **TARGET))
    ranked = latency("topic_search", lambda: search(reader, QUERY, **TARGET))
    if [item["id"] for item in exact["selected"]] != [first] or len(ranked["selected"]) != min(size // 100, 10):
        raise ValueError("unexpected query result")
    result["selected_titles"] = [row["title"] for row in ranked["selected"]]
    visible = latency("authorized_scope", lambda: writer.candidates({"scenario01"}, scope="task", **TARGET))
    hidden = latency("denied_scope", lambda: reader.candidates({"scenario01"}, scope="task", **TARGET))
    if len(visible) != size // 100 or hidden:
        raise ValueError("incorrect task isolation")
    result["scope_hits"] = {"authorized": len(visible), "denied": len(hidden)}
    request = ContextRequest("backend", QUERY, **TARGET, budget=24000, project=project, include_skills=True,
                             agent="odoo-backend-developer")
    baseline = latency("context_without_recall", lambda: build_context(ROOT, request), samples)
    with_memory = latency("context_with_recall", lambda: build_context(ROOT, replace(request, include_memory=True)), samples)
    if (not with_memory.get("memory", {}).get("selected")
            or baseline["mandatory_rules"] != with_memory["mandatory_rules"]
            or with_memory["estimated_units"] > request.budget):
        raise ValueError("context measurement lost evidence or exceeded budget")
    result["context_units"] = {"without_recall": baseline["estimated_units"], "with_recall": with_memory["estimated_units"],
                               "memory": with_memory["memory"]["estimated_units"]}
    result["interpreter"] = startup(project, "pass", samples)
    code = "import sys; from eoc.memory_store import MemoryStore; MemoryStore(sys.argv[1]).stats()"
    result["startup_with_stats"] = startup(project, code, samples)
    result["startup_delta_ms"] = round(result["startup_with_stats"]["median_ms"] - result["interpreter"]["median_ms"], 3)
    repeated = latency("duplicate", lambda: writer.add(sample(0), origin="fixture"), samples)
    if not repeated.get("duplicate") or writer.stats()["total"] != size:
        raise ValueError("duplicate was not consolidated")
    # One extra incompatible candidate for the final conflict probe only.
    other = writer.add({**sample(0), "resolution": "Exclude equality."}, origin="fixture")
    matches = latency("conflict_detection", lambda: writer.related(first))
    if not any(item["id"] == other["id"] and item["reason"] == "conflicting resolution" for item in matches):
        raise ValueError("expected a resolution conflict")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, choices=(100, 1000, 10000), default=[100, 1000, 10000])
    parser.add_argument("--trials", type=int, default=100)
    parser.add_argument("--samples", type=int, default=7)
    args = parser.parse_args()
    if args.samples < 1 or args.trials < 1:
        parser.error("positive trial counts required")
    report = {
        "hardware": hardware(), "sqlite": sqlite3.sqlite_version,
        "search_scope_conflict_trials": args.trials, "context_duplicate_startup_trials": args.samples,
        "separate_traced_runs": 1, "setup_and_rebuild_runs": 1,
        "target": TARGET, "fixture": "Generated, disposable, 80% project and 20% task scope.",
        "runs": [],
    }
    for size in args.sizes:
        runs = []
        for fallback in (False, True):
            with TemporaryDirectory() as temp:
                run = benchmark(Path(temp), size, fallback, args.trials, args.samples)
            print(f"Measured {size} with {run['backend']}", file=sys.stderr, flush=True)
            runs.append(run)
        if runs[0]["selected_titles"] != runs[1]["selected_titles"]:
            raise ValueError("lexical backends disagree")
        report["runs"].extend(runs)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
