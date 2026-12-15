"""Run Phase 8 A-Z assertions plus a labeled top-one retrieval probe in disposable projects."""

import json
import math
import statistics
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from scripts.demonstrate_phase_8 import CASES, PIN, SAMPLES, TARGET, incidents
from scripts.evaluate_phase_7 import _cases, _execute

CORE = "test_phase_8_memory.Phase8MemoryTests"
SEARCH = "test_memory_search.MemorySearchTests"
LEARNING = "test_phase_8_learning.Phase8LearningTests"

SCENARIOS = {
    "A": ("Retrieve a reviewed lesson", CORE, "test_a_lesson"),
    "B": ("Find an architecture decision", SEARCH, "test_architecture_decision"),
    "C": ("Match a historical error by signature", SEARCH, "test_historical_error"),
    "D": ("Retrieve a verified solution", SEARCH, "test_verified_solution"),
    "E": ("Exclude incompatible versions", CORE, "test_e_incompatible"),
    "F": ("Detect changed source evidence", CORE, "test_f_stale"),
    "G": ("Detect conflicting lessons", CORE, "test_g_conflict"),
    "H": ("Protect project boundaries", CORE, "test_h_project"),
    "I": ("Prevent duplicate lessons", CORE, "test_i_duplicate"),
    "J": ("Reject imported trust", CORE, "test_j_import_trust"),
    "K": ("Refuse sensitive fixture values", CORE, "test_k_sensitive"),
    "L": ("Resolve Myanmar aliases", SEARCH, "test_myanmar_alias"),
    "M": ("Preserve mandatory rules under budget pressure", SEARCH, "test_mandatory_budget"),
    "N": ("Exclude irrelevant memories", SEARCH, "test_irrelevant"),
    "O": ("Revalidate stale evidence", CORE, "test_o_revalidate"),
    "P": ("Archive a superseded record", CORE, "test_p_archive"),
    "Q": ("Forget an authorized test memory", CORE, "test_q_forget"),
    "R": ("Export sanitized memory", CORE, "test_r_export"),
    "S": ("Import a compatible package", CORE, "test_s_import"),
    "T": ("Resume a checkpoint", LEARNING, "test_t_checkpoint_resume_and_changed_files"),
    "U": ("Recover after interrupted writing", CORE, "test_u_interruption"),
    "V": ("Reject invalid references", CORE, "test_v_invalid"),
    "W": ("Enforce organization restrictions", CORE, "test_w_organization"),
    "X": ("Keep approval boundaries", LEARNING, "test_x_checkpoint_does_not_grant_or_carry_approval"),
    "Y": ("Collect verified QA evidence", LEARNING, "test_y_controlled_runner_requires_valid_nonempty_evidence"),
    "Z": ("Reject unverified AI promotion", LEARNING, "test_z_claimed_success_cannot_generate_or_promote_a_fix"),
}
GROUPS = {
    "retrieval_scenarios": "ABCDL", "duplicate_prevention": "I", "stale_detection": "F",
    "conflict_detection": "G", "access_isolation": "HW", "unauthorized_promotion_prevention": "JWZ",
    "budget_compliance": "M",
}
UNRELATED = ("stock valuation", "receipt printer", "website checkout", "manufacturing scrap",
             "currency rounding", "payroll payslip")


def measure_queries():
    """Count labeled top-one hits, measuring only the search calls after fixture setup."""
    rows, timings = [], []
    with TemporaryDirectory(prefix="eoc-eval-incident-") as tmp:
        project = Path(tmp)
        incidents(project)
        store = MemoryStore(project, revision=PIN)
        labels = {json.loads((SAMPLES / f"{case}.json").read_text(encoding="utf-8"))["title"]: case
                  for case in CASES}
        for (case, (query, agent)), other in zip(CASES.items(), UNRELATED, strict=True):
            for text, expected in ((query, case), (other, None)):
                start = perf_counter_ns()
                found = search(store, text, agent=agent, limit=1, **TARGET)["selected"]
                timings.append((perf_counter_ns() - start) / 1_000_000)
                rows.append({"query": text, "agent": agent, "expected": expected,
                             "first": labels[found[0]["title"]] if found else None})
    positives = [row for row in rows if row["expected"]]
    negatives = [row for row in rows if row["expected"] is None]
    metrics = {
        "relevant_top_one": [sum(r["first"] == r["expected"] for r in positives), len(positives)],
        "irrelevant_inclusion": [sum(r["first"] is not None for r in negatives), len(negatives)],
        "retrieval_latency_ms": {"calls": len(timings), "median": round(statistics.median(timings), 4),
                                 "p95": round(sorted(timings)[math.ceil(0.95 * len(timings)) - 1], 4)},
    }
    return rows, metrics


def evaluate():
    loader = unittest.TestLoader()
    cases = {}
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        for name in (CORE, SEARCH, LEARNING):
            suite = loader.discover(str(ROOT / "tests"), pattern=name.split(".")[0] + ".py")
            cases.update({case.id(): case for case in _cases(suite)})
        scenarios = {letter: {"name": label, **_execute(f"{group}.{method}", cases)}
                     for letter, (label, group, method) in SCENARIOS.items()}

    def passed(ids):
        return [sum(scenarios[letter]["status"] == "PASS" for letter in ids), len(ids)]

    metrics = {"scenarios_passed": passed(SCENARIOS), **{k: passed(v) for k, v in GROUPS.items()}}
    statuses = {row["status"] for row in scenarios.values()}
    status = "FAIL" if "FAIL" in statuses else "BLOCKED" if "NOT RUN" in statuses else "PASS"
    try:
        probes, measured = measure_queries()
        metrics.update(measured)
        if any(row["first"] != row["expected"] for row in probes):
            status = "FAIL"
    except (ValueError, OSError, KeyError) as error:
        probes = []
        metrics["retrieval_probe_error"] = type(error).__name__
        status = "FAIL"
    return {"schema_version": 1, "status": status, "kind": "offline memory scenarios and labeled retrieval",
            "scenarios": scenarios, "groups": GROUPS, "metrics": metrics, "retrieval_probes": probes,
            "limits": ["Scenario ratios count passed cases over required cases, with overlap between groups.",
                       "Probe ratios count expected first matches or unwanted inclusions per labeled query.",
                       "Latency covers warmed searches including evidence checks over six test copies.",
                       "QA runner outcomes use synthetic runtime evidence. No Docker or AI invocation."]}


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, indent=2))
    raise SystemExit({"PASS": 0, "FAIL": 1, "BLOCKED": 3}[report["status"]])
