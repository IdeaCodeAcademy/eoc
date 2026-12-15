"""Offline benchmark accounting and paired analysis. No provider calls or price defaults."""

import math
import random
from collections import Counter, defaultdict
from contextlib import contextmanager
from statistics import fmean, median
from time import monotonic

NA = "NOT_AVAILABLE"
LIMITS = ("seconds", "invocations", "tools", "retries", "interventions", "usage", "storage_mb")
STAGES = ("environment", "model", "tool", "installation", "test", "human", "report")
_OUTCOMES = ("PASS", "FAIL", "TIMEOUT", "BUDGET_EXHAUSTED")
_MISSING = ("BLOCKED", "NOT_RUN", "UNVERIFIED", "PARTIAL")


def default_budgets():
    """Per-condition ceilings, independent of the treatment. Usage is estimated tokens."""
    rows = {"easy": (900, 2, 50, 1, 1, 25000, 128),
            "medium": (1800, 3, 100, 2, 1, 60000, 256),
            "hard": (2700, 4, 150, 2, 2, 100000, 512),
            "expert": (3600, 5, 200, 3, 2, 150000, 1024)}
    return {key: dict(zip(LIMITS, row, strict=True)) for key, row in rows.items()}


def _number(value, *, integer=False, minimum=0, maximum=10**15):
    if ((type(value) is not int and (integer or type(value) is not float))
            or not minimum <= value <= maximum):
        raise ValueError("Expected a bounded nonnegative measurement.")
    return value


class Budget:
    """Reserve increments before dispatch. A refused reservation closes this run."""

    def __init__(self, limits):
        if not isinstance(limits, dict) or set(limits) != set(LIMITS):
            raise ValueError("Expected all benchmark budget limits.")
        self.limits = {k: _number(v, integer=True) for k, v in limits.items()}
        self.used = dict.fromkeys(LIMITS, 0)
        self.refused = {}

    def consume(self, **deltas):
        if not deltas.keys() <= self.limits.keys():
            raise ValueError("Unknown budget counter.")
        if self.refused:
            return False
        requested = dict(self.used)
        for k, v in deltas.items():
            requested[k] += _number(v, integer=k not in ("seconds", "storage_mb"))
        self.refused = {k: v for k, v in requested.items() if v > self.limits[k]}
        if self.refused:
            return False
        self.used = requested
        return True

    def snapshot(self):
        status = "TIMEOUT" if "seconds" in self.refused else "BUDGET_EXHAUSTED" if self.refused else "PASS"
        return {"status": status, "limits": dict(self.limits), "used": dict(self.used),
                "exhausted": dict(self.refused)}


class Timings:
    """Collect disjoint observed stages with a monotonic clock, including failed actions."""

    def __init__(self, clock=monotonic):
        self.clock = clock
        self.start = clock()
        self.durations = Counter()
        self.running = False

    @contextmanager
    def stage(self, name):
        if self.running or name not in STAGES:
            raise ValueError("Unknown or overlapping stage.")
        start = self.clock()
        self.running = True
        try:
            yield
        finally:
            self.running = False
            self.durations[name] += _number(self.clock() - start)

    def snapshot(self):
        if self.running:
            raise ValueError("Close the current timing stage first.")
        return {"elapsed_s": _number(self.clock() - self.start),
                "active_s": sum(self.durations[k] for k in self.durations if k != "human") if self.durations else NA,
                "stages_s": {k: self.durations.get(k, NA) for k in STAGES}}


def _optional(row, key, **options):
    value = row.get(key)
    return NA if value in (None, NA) else _number(value, **options)


def _tokens(row):
    values = tuple(_optional(row, k, integer=True) for k in ("input_tokens", "output_tokens", "cached_input_tokens"))
    inputs, _, cached = values
    if inputs != NA and cached != NA and cached > inputs:
        raise ValueError("Cached tokens must be a subset of input tokens.")
    return values


def api_equivalent(row, rates):
    """Return a hypothetical cost in the supplied common currency per million tokens."""
    inputs, outputs, cached = _tokens(row)
    regular, generated, discounted = (_optional(rates, k) for k in ("input_rate", "output_rate", "cached_rate"))
    if NA in (inputs, outputs, regular, generated):
        return NA
    if cached == NA:
        if inputs and discounted != regular:
            return NA
        cached = 0  # A zero total or equal rates make the estimate invariant to cache usage.
    if cached and discounted == NA:
        return NA
    return ((inputs - cached) * regular + (cached * discounted if cached else 0) + outputs * generated) / 1_000_000


def estimates(repetitions=1, *, inputs=None, docker_s=None):
    """Resource scenarios for one mode, both conditions. All assumptions are supplied locally."""
    repetitions = _number(repetitions, integer=True, minimum=1, maximum=1000)
    assumptions = dict(inputs or {})
    counts = ("input_tokens", "output_tokens", "cached_input_tokens", "tools", "invocations")
    seconds = ("model_s", "tool_s", "docker_s")
    allowed = (*counts, *seconds, "input_rate", "output_rate", "cached_rate")
    if not assumptions.keys() <= set(allowed):
        raise ValueError("Unknown estimate input.")
    if docker_s is not None:
        if "docker_s" in assumptions:
            raise ValueError("Supply one Docker duration.")
        assumptions["docker_s"] = docker_s
    values = {k: _optional(assumptions, k, integer=k in counts) for k in allowed}
    cost = api_equivalent(values, values)
    plans = []
    for tasks in (10, 20, 60, 100):
        executions = 2 * tasks * repetitions
        total = {k: NA if values[k] == NA else values[k] * executions for k in (*counts, *seconds)}
        elapsed = NA if any(total[k] == NA for k in seconds) else sum(total[k] for k in seconds)
        plans.append({"tasks": tasks, "executions": executions, **total, "elapsed_s": elapsed,
                      "api_equivalent_cost": cost * executions if cost != NA else NA})
    return {"status": "PLAN", "repetitions": repetitions, "inputs": values, "plans": plans,
            "scope": "One memory mode, both conditions. Advisory usage and API equivalents only.",
            "actual_billed_cost": NA, "subscription_usage": NA}


# Optional fields are adjudicated by the evaluator or measured by the controller.
_BINARY = {
    "first_attempt_success_rate": "first_success",
    "installation_success": "install_passed",
    "upgrade_success": "upgrade_passed",
    "regression_failure_rate": "regression_failed",
    "discovery_accuracy": "discovery_correct",
    "unnecessary_customization_rate": "unnecessary_customization",
    "version_error_rate": "version_error",
    "security_correctness": "security_passed",
    "multi_company_correctness": "multi_company_passed",
}
_COUNTS = ("rework_cycles", "interventions", "input_tokens", "output_tokens", "cached_input_tokens", "tools")
_SCALARS = (*_COUNTS, "first_valid_s", "elapsed_s", "context_s", "peak_bytes")
_RATIOS = {
    "functional_coverage": ("criteria_passed", "criteria_total"),
    "unsupported_claim_rate": ("unsupported_claims", "claims"),
    "fabrication_rate": ("fabricated_claims", "test_claims"),
}


def _fraction(numerator, denominator, observed):
    return {"value": numerator / denominator if denominator and numerator != NA else NA,
            "numerator": numerator if observed else NA, "denominator": denominator, "observed": observed}


def _valid(row):
    if not isinstance(row, dict) or row.get("status") not in _OUTCOMES + _MISSING:
        raise ValueError("A benchmark execution status is required.")
    if row["status"] in _MISSING:
        return False
    tokens = _tokens(row)
    if row.get("token_source", "provider") != "provider" and any(v != NA for v in tokens):
        raise ValueError("Keep estimates separate from provider token fields.")
    if row.get("first_success") is True and row["status"] != "PASS":
        raise ValueError("First success conflicts with failed execution.")
    if row.get("first_valid_s") not in (None, NA):
        elapsed = _optional(row, "elapsed_s")
        if row["status"] != "PASS" or elapsed != NA and _number(row["first_valid_s"]) > elapsed:
            raise ValueError("Invalid time to first valid solution.")
    return True


def _binary_rate(rows, key):
    observed = [r[key] for r in rows if r.get(key) not in (None, NA)]
    if not all(type(value) is bool for value in observed):
        raise ValueError("Expected a Boolean evaluator observation.")
    return _fraction(sum(observed), len(observed), len(observed))


def _ratio(rows, numerator, denominator):
    pairs = []
    for row in rows:
        pair = (_optional(row, numerator, integer=True), _optional(row, denominator, integer=True))
        if pair == (NA, NA):
            continue
        if NA in pair or pair[0] > pair[1]:
            raise ValueError("Inconsistent count evidence.")
        pairs.append(pair)
    return _fraction(sum(n for n, _ in pairs), sum(d for _, d in pairs), len(pairs))


def _mean(rows, key):
    values = [_optional(r, key, integer=key in _COUNTS or key == "peak_bytes") for r in rows]
    observed = [v for v in values if v != NA]
    return _fraction(sum(observed), len(observed), len(observed))


def metrics(rows):
    """Descriptive KPIs for one condition and mode. Statistical pairing is handled by compare."""
    eligible = [row for row in rows if _valid(row)]
    for key in ("mode", "condition", "currency", "experiment_id"):
        if len({r.get(key) for r in eligible}) > 1:
            raise ValueError(f"Separate executions by {key} before calculating KPIs.")
    n = len(eligible)
    successes = sum(row["status"] == "PASS" for row in eligible)
    result = {"success_rate": _fraction(successes, n, n)}
    result.update({name: _binary_rate(eligible, field) for name, field in _BINARY.items()})
    result.update({name: _ratio(eligible, *fields) for name, fields in _RATIOS.items()})
    result.update({key: _mean(eligible, key) for key in _SCALARS})
    for key in ("actual_billed_cost", "api_equivalent_cost"):
        each = _mean(eligible, key)
        # Every failed execution also costs resources. Missing charges invalidate the cohort ratio.
        amount = each["numerator"] if each["observed"] == n else NA
        result[key] = each
        result[key + "_per_success"] = _fraction(amount, successes, each["observed"])
    result["active_s"] = _mean(eligible, "active_s")
    result["estimated_context_units"] = _mean(eligible, "estimated_context_units")
    result["subscription_usage"] = _mean(eligible, "subscription_usage")
    return result


def _percentile(values, probability):
    return sorted(values)[math.ceil(len(values) * probability) - 1]


def _effect(pairs, seed, samples, *, binary=False):
    """Equal-weight means across complete tasks and a task-level paired percentile interval."""
    size = len(pairs)
    if not size:
        return {"tasks": 0, "A": NA, "B": NA, "difference": NA, "relative_change": NA, "ci95": NA,
                **({"percentage_points": NA} if binary else {})}
    a, b = (fmean(col) for col in zip(*pairs, strict=True))
    effects = [second - first for first, second in pairs]
    delta = fmean(effects)
    interval = NA
    if size >= 2:
        rng = random.Random(seed)
        draws = [fmean(rng.choices(effects, k=size)) for _ in range(samples)]
        interval = [_percentile(draws, 0.025), _percentile(draws, 0.975)]
    result = {"tasks": size, "A": a, "B": b, "difference": delta,
              "relative_change": delta / a if a else NA, "ci95": interval}
    if binary:
        result["percentage_points"] = delta * 100
    return result


def _binary_test(a, b):
    """Exact two-sided McNemar conditional on discordant independent tasks."""
    n = a + b
    if not n:
        return NA
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / (1 << n))


def _paired_values(pairs, key):
    values = []
    for task in pairs:
        by_arm = [[_optional(r, key, maximum=100 if key == "score" else 10**15) for r in arm] for arm in task]
        if all(NA not in arm for arm in by_arm):
            values.append(tuple(map(fmean, by_arm)))
    return values


def _summary(tasks, seed, samples, repetitions):
    pairs = []
    missing = []
    missing_count = 0
    for task_id in sorted(tasks):
        cells = tasks[task_id]
        indexes = range(1, (repetitions or max(k[0] for k in cells)) + 1)
        absent = sum(any((i, c) not in cells or cells[i, c]["status"] in _MISSING for c in "AB") for i in indexes)
        if absent:
            missing.append(task_id)
            missing_count += absent
            continue
        pairs.append(tuple([cells[i, c] for i in indexes] for c in "AB"))

    success = [tuple(fmean(r["status"] == "PASS" for r in arm) for arm in task) for task in pairs]
    # The first prespecified repetition gives a single binary endpoint per task.
    binary = Counter((a[0]["status"] == "PASS", b[0]["status"] == "PASS") for a, b in pairs)
    a_only = binary[True, False]
    b_only = binary[False, True]
    durations = _paired_values(pairs, "elapsed_s")
    timing = _effect(durations, seed, samples)
    for key, fn in (("median", median), ("p95", lambda vals: _percentile(vals, 0.95))):
        timing[key] = {c: fn([entry[i] for entry in durations]) if durations else NA for i, c in enumerate("AB")}
    return {
        "status": "NOT_RUN" if not pairs else "PARTIAL" if missing else "PASS",
        "tasks": len(pairs), "planned_tasks": len(tasks), "pairs": sum(len(a) for a, _ in pairs),
        "both_succeeded": binary[True, True], "baseline_only": a_only, "eoc_only": b_only,
        "both_failed": binary[False, False], "missing_or_blocked": len(missing),
        "missing_pairs": missing_count, "incomplete_tasks": missing,
        "mcnemar_exact_p": _binary_test(a_only, b_only),
        "success": _effect(success, seed, samples, binary=True),
        "score": _effect(_paired_values(pairs, "score"), seed, samples),
        "duration_s": timing,
    }


def compare(rows, seed=42, *, samples=2000, repetitions=None):
    """Compare B minus A within each project mode and prespecified subgroup."""
    _number(seed, integer=True, maximum=2**63 - 1)
    _number(samples, integer=True, minimum=100, maximum=10000)
    if repetitions is not None:
        _number(repetitions, integer=True, minimum=1, maximum=1000)
    groups = defaultdict(lambda: defaultdict(dict))
    strata = ("difficulty", "version", "category")
    attributes = {}
    studies = set()
    for row in rows:
        _valid(row)
        mode = row.get("mode")
        condition = row.get("condition")
        task_id = row.get("task_id")
        if mode not in ("cold", "warm") or condition not in ("A", "B") or not isinstance(task_id, str) or not task_id:
            raise ValueError("Missing task, condition or memory mode.")
        studies.add(row.get("experiment_id"))
        if len(studies) > 1:
            raise ValueError("Separate experiments before comparison.")
        index = _number(row.get("repetition", 1), integer=True, minimum=1, maximum=repetitions or 1000)
        cells = groups[mode][task_id]
        if (index, condition) in cells:
            raise ValueError("Duplicate experimental observation.")
        cells[index, condition] = row
        metadata = {k: row.get(k, NA) for k in (*strata, "snapshot", "split", "revision", "model", "model_snapshot",
                                              "task_sha256", "effort", "reasoning_effort", "budget")}
        if attributes.setdefault(task_id, metadata) != metadata:
            raise ValueError("Inconsistent pairing metadata.")
    result = {}
    for mode, tasks in sorted(groups.items()):
        summary = _summary(tasks, seed, samples, repetitions)
        section = {"summary": summary}
        complete = set(tasks) - set(summary["incomplete_tasks"])
        section["metrics"] = {c: metrics(r for t in sorted(complete)
                                         for (_, arm), r in sorted(tasks[t].items()) if arm == c) for c in "AB"}
        for key in strata:
            buckets = defaultdict(dict)
            for task_id, cells in tasks.items():
                label = attributes[task_id][key]
                if not isinstance(label, str) or not label:
                    raise ValueError("Expected a string subgroup label.")
                buckets[label][task_id] = cells
            section["by_" + key] = {k: _summary(v, seed, samples, repetitions) for k, v in sorted(buckets.items())}
        result[mode] = section
    statuses = {item["summary"]["status"] for item in result.values()}
    status = "NOT_RUN" if not statuses or statuses == {"NOT_RUN"} else "PASS" if statuses == {"PASS"} else "PARTIAL"
    return {"status": status, "modes": result, "seed": seed, "resamples": samples,
            "scope": "Task-weighted paired effects. Binary counts use repetition 1. No power or significance claim."}

