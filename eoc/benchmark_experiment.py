"""Deterministic, provider-free experiment design. There is no native launch operation."""

import hashlib
import json
import random
from collections import Counter

from .benchmark_metrics import Budget, estimates
from .distribution import VERSION

FACTS = ("The fictional project reports in UTC. Its audit week begins on Monday. "
         "North and South are separate legal companies. Their shared support team cannot merge records.")
CONDITIONS = {
    "A": {"adapter": "standard-codex", "treatment": []},
    "B": {"adapter": "codex-with-eoc", "treatment": [
        "instructions", "rules", "knowledge", "source discovery", "skills", "agent selection",
        "workflows", "quality gates", "read-only approved project memory", "local read-only MCP",
    ]},
}


def digest(value):
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def balanced(tasks, limit, rng):
    """Seeded greedy sample. Prefer new strata, then smaller proportional deficits."""
    pool = sorted(tasks, key=lambda t: t["id"])
    rng.shuffle(pool)
    chosen = []
    counts = Counter()
    axes = ("version", "category", "difficulty")
    totals = Counter((k, t[k]) for t in pool for k in axes)
    while pool and len(chosen) < limit:
        def priority(t):
            return (sum(counts[k, t[k]] == 0 for k in axes),
                    sum(totals[k, t[k]] / (counts[k, t[k]] + 1) for k in axes))
        row = max(pool, key=priority)
        pool.remove(row)
        chosen.append(row)
        counts.update((k, row[k]) for k in axes)
    return chosen


def plan(tasks, *, seed=42, repetitions=1, mode="plan", project_mode="cold", condition=None, limit=None,
         budget=None, model="NOT_AVAILABLE", snapshot="NOT_AVAILABLE", effort="NOT_AVAILABLE",
         usage=None, docker_s=None):
    if mode not in ("plan", "pilot", "full") or project_mode not in ("cold", "warm"):
        raise ValueError("Unknown protocol.")
    if condition not in (None, "A", "B") or (condition and mode in ("pilot", "full")):
        raise ValueError("Controlled plans require both conditions.")
    if (type(repetitions) is not int or not 1 <= repetitions <= 100 or type(seed) is not int
            or not 0 <= seed < 2**63):
        raise ValueError("Use a nonnegative 63-bit seed and 1 to 100 repetitions.")
    if limit is not None and (type(limit) is not int or not 1 <= limit <= 100):
        raise ValueError("Limit must be 1 to 100.")
    if any(arg is not None and not isinstance(arg, dict) for arg in (budget, usage)):
        raise ValueError("Budget and usage overrides must be objects.")
    if mode == "pilot":
        tasks = [t for t in tasks if t["split"] == "validation"]
        limit = limit or 10
    elif mode == "full":
        tasks = [t for t in tasks if t["split"] == "held-out"]
    if not tasks or len({t["id"] for t in tasks}) != len(tasks):
        raise ValueError("Select at least one distinct task in the requested split.")
    rng = random.Random(seed)
    selected = balanced(tasks, limit or len(tasks), rng)
    offset = rng.randrange(2)
    rows = []
    for i, task in enumerate(selected):
        caps = Budget({**task["budget"], **(budget or {})}).limits
        for rep in range(1, repetitions + 1):
            order = "AB" if (offset + i + rep) % 2 == 0 else "BA"
            for arm in (condition or order):
                rows.append({"task_id": task["id"], "condition": arm, "repetition": rep, "mode": project_mode,
                             "budget": caps, "version": task["version"], "category": task["category"],
                             "difficulty": task["difficulty"], "snapshot": task["snapshot"],
                             "revision": task["source"]["revision"], "task_sha256": digest(task)})
    config = {"provider": "Codex", "model": model, "model_snapshot": snapshot, "reasoning_effort": effort,
              "availability": "PLAN_ONLY", "parallelism": 1, "tools": ["local shell", "Git", "Python", "source files"],
              "host": "same workstation, serial", "authorization": "synthetic disposable workspaces only",
              "network": "off", "learning": "frozen", "project_mode": project_mode,
              "warm_facts": FACTS if project_mode == "warm" else None, "conditions": CONDITIONS}
    return {"status": "PLAN", "product": VERSION, "mode": mode, "seed": seed, "repetitions": repetitions,
            "configuration": config, "tasks": [task["id"] for task in selected], "executions": len(rows),
            "order": rows, "schedule_sha256": digest([seed, config, rows]),
            "maximum": {k: sum(r["budget"][k] for r in rows) for k in rows[0]["budget"]},
            "resources": estimates(repetitions, inputs=usage, docker_s=docker_s), "native_comparison": "NOT_RUN",
            "limitations": ["Pilot and full schedules are plans only. No provider process or API is started.",
                            "Confirm model, snapshot availability, permissions and equal machine limits before execution."]}

