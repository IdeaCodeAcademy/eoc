"""Descriptive telemetry for the frozen cold pilot. No submission text or grading."""

from collections import Counter
from random import Random
from statistics import median

from eoc.benchmark_metrics import NA, _number

from ..preflight.controller import PILOT, pilot

_STATUSES = ("COMPLETED", "FAIL", "TIMEOUT", "BLOCKED", "NOT_RUN", "BUDGET_EXHAUSTED")
_TIMES = ("elapsed_s", "setup_s")
_FIELDS = (*_TIMES, "tools", "invocations", "input_tokens", "cached_input_tokens",
           "output_tokens", "reasoning_output_tokens", "files", "bytes", "total_tokens")
_DRAWS = 2000


def _observations(row):
    values = {"status": row.get("status")}
    if type(values["status"]) is not str or values["status"] not in _STATUSES:
        raise ValueError("Invalid pilot execution status.")
    for key in _FIELDS[:-1]:
        raw = row.get(key)
        values[key] = NA if raw in (None, NA) else _number(raw, integer=key not in _TIMES)
    for part, whole in (("cached_input_tokens", "input_tokens"), ("reasoning_output_tokens", "output_tokens")):
        if NA not in (values[part], values[whole]) and values[part] > values[whole]:
            raise ValueError("Token subset exceeds its parent count.")
    inputs, outputs = values["input_tokens"], values["output_tokens"]
    values["total_tokens"] = NA if NA in (inputs, outputs) else inputs + outputs
    return values


def _condition(rows):
    counts = Counter(r["status"] for r in rows)
    metrics = {}
    for field in _FIELDS:
        # Retain observed resource consumption even for failed and interrupted attempts.
        found = [r[field] for r in rows if r["status"] != "NOT_RUN" and r[field] != NA]
        metrics[field] = {"observed": len(found), "total": sum(found) if found else NA,
                          "median": median(found) if found else NA}
    return {"completed": counts["COMPLETED"], "status_counts": {k: counts[k] for k in _STATUSES},
            "metrics": metrics}


def _paired(tasks, field, seed):
    subset = [t for t in tasks if t["deltas"][field] != NA]
    deltas = [t["deltas"][field] for t in subset]
    result = {"pairs": len(subset), "median_delta": median(deltas) if subset else NA, "ci95": NA}
    for arm in "AB":
        values = [t[arm][field] for t in subset]
        result["median_" + arm] = median(values) if values else NA
        result["total_" + arm] = sum(values) if values else NA
    if len(subset) >= 2:
        rng = Random(seed)
        draws = sorted(median(rng.choices(deltas, k=len(subset))) for _ in range(_DRAWS))
        result["ci95"] = [draws[_DRAWS // 40 - 1], draws[39 * _DRAWS // 40 - 1]]
    return result


def analyze(rows: list[dict]) -> dict:
    """Project one observation per scheduled arm and compare only matched completed tasks."""
    _, schedule, _ = pilot(NA, NA)
    expected = {(item["task_id"], item["condition"]): item for item in schedule["order"]}
    if type(rows) is not list or len(rows) > len(expected):
        raise ValueError("Expected at most one row per planned cell.")
    cells = {}
    for row in rows:
        if type(row) is not dict or any(type(row.get(k)) is not str for k in ("task_id", "condition")):
            raise ValueError("Missing task or condition.")
        key = row["task_id"], row["condition"]
        if key not in expected or key in cells:
            raise ValueError("Unexpected or duplicate pilot cell.")
        for field in ("mode", "repetition", "version", "revision", "task_sha256"):
            ref = expected[key][field]
            if field in row and (type(row[field]) is not type(ref) or row[field] != ref):
                raise ValueError("Observation differs from the frozen pilot.")
        cells[key] = _observations(row)

    tasks = []
    completion = {"both": 0, "A_only": 0, "B_only": 0, "neither": 0}
    for task_id in schedule["tasks"]:
        a, b = (cells.get((task_id, arm), _observations({"status": "NOT_RUN"})) for arm in "AB")
        done = a["status"] == "COMPLETED", b["status"] == "COMPLETED"
        bucket = "both" if all(done) else "A_only" if done[0] else "B_only" if done[1] else "neither"
        completion[bucket] += 1
        deltas = {k: b[k] - a[k] if all(done) and NA not in (a[k], b[k]) else NA for k in _FIELDS}
        tasks.append({"task_id": task_id, "A": a, "B": b, "deltas": deltas, "correctness": "UNKNOWN"})
    attempted = any(r["status"] != "NOT_RUN" for r in cells.values())
    return {
        "status": "COMPLETE" if completion["both"] == len(tasks) else "PARTIAL" if attempted else "NOT_RUN",
        "scope": "Cold validation pilot. Completion and resource use only. No correctness judgments.",
        "selection_sha256": PILOT, "planned_pairs": len(tasks), "completed_pairs": completion["both"],
        "completion": completion, "correctness": "UNKNOWN", "success_rate": NA, "winner": NA,
        "actual_billed_cost": NA, "subscription_usage": NA, "tasks": tasks,
        "conditions": {arm: _condition([t[arm] for t in tasks]) for arm in "AB"},
        "paired": {field: _paired(tasks, field, schedule["seed"]) for field in _FIELDS},
        "interval": {"method": "Paired bootstrap of median B minus A", "seed": schedule["seed"], "draws": _DRAWS},
    }
