"""Controlled mathematical cases for benchmark accounting. No native comparison is run."""

import json
import math
import unittest

from eoc.benchmark_metrics import (
    NA,
    Budget,
    Timings,
    api_equivalent,
    compare,
    default_budgets,
    estimates,
    metrics,
)


def pair(task_id, a="PASS", b="PASS", **fields):
    return [{"task_id": task_id, "mode": "cold", "condition": arm, "status": outcome, **fields}
            for arm, outcome in zip("AB", (a, b), strict=True)]


class BenchmarkBudgetTests(unittest.TestCase):
    def test_independent_counters_with_fixed_caps(self):
        caps = default_budgets()
        self.assertEqual(set(caps), {"easy", "medium", "hard", "expert"})
        for limits in caps.values():
            for key, cap in limits.items():
                with self.subTest(limit=key):
                    ledger = Budget(limits)
                    self.assertTrue(ledger.consume(**{key: cap}))
                    self.assertFalse(ledger.consume(**{key: 1}))
                    result = ledger.snapshot()
                    self.assertEqual(result["used"][key], cap)
                    self.assertEqual(result["exhausted"], {key: cap + 1})
                    self.assertEqual(result["status"], "TIMEOUT" if key == "seconds" else "BUDGET_EXHAUSTED")
                    self.assertFalse(ledger.consume(tools=0))

    def test_preflight_is_atomic(self):
        limits = default_budgets()["easy"]
        ledger = Budget(limits)
        limits["tools"] = 999
        self.assertFalse(ledger.consume(invocations=1, tools=999))
        self.assertEqual(ledger.snapshot()["used"]["invocations"], 0)
        self.assertNotEqual(ledger.snapshot()["limits"]["tools"], 999)

    def test_invalid_or_unbounded_measurements_rejected(self):
        for value in (-1, False, 0.5, math.inf, math.nan, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Budget(default_budgets()["medium"]).consume(tools=value)
        with self.assertRaises(ValueError):
            Budget({"tools": 1})
        with self.assertRaises(ValueError):
            Budget(default_budgets()["easy"]).consume(fake=2)

    def test_measures_success_and_failure_without_human_wait_in_active_time(self):
        clock = iter([10, 11, 12, 12, 16, 16, 18, 19]).__next__
        timings = Timings(clock)
        with timings.stage("environment"), self.assertRaises(ValueError), timings.stage("tool"):
            self.fail()
        with timings.stage("human"):
            pass
        with self.assertRaises(RuntimeError), timings.stage("model"):
            raise RuntimeError("interruption")
        observed = timings.snapshot()
        self.assertEqual(observed["elapsed_s"], 9)
        self.assertEqual(observed["active_s"], 3)
        self.assertEqual(observed["stages_s"]["human"], 4)
        self.assertEqual(observed["stages_s"]["installation"], NA)

    def test_no_assumed_usage_or_rates(self):
        plans = estimates(3, docker_s=5)["plans"]
        self.assertEqual([r["executions"] for r in plans], [60, 120, 360, 600])
        self.assertEqual([r["docker_s"] for r in plans], [300, 600, 1800, 3000])
        for plan in plans:
            for field in ("elapsed_s", "api_equivalent_cost", "input_tokens", "output_tokens", "tools"):
                self.assertEqual(plan[field], NA)

    def test_supplied_usage_multipliers_and_cache_pricing(self):
        # Arbitrary arithmetic inputs for a unit test. No provider price is implied.
        values = {"input_tokens": 1000, "cached_input_tokens": 200, "output_tokens": 100,
                  "input_rate": 5, "cached_rate": 1, "output_rate": 10, "tools": 3,
                  "invocations": 2, "model_s": 3, "tool_s": 5}
        result = estimates(inputs=values, docker_s=7)
        pilot = result["plans"][0]
        self.assertEqual(pilot["invocations"], 40)
        self.assertEqual(pilot["tools"], 60)
        self.assertEqual(pilot["elapsed_s"], 300)
        self.assertAlmostEqual(pilot["api_equivalent_cost"], 20 * (800 * 5 + 200 + 100 * 10) / 1_000_000)
        self.assertEqual(result["actual_billed_cost"], NA)
        self.assertEqual(result["subscription_usage"], NA)
        self.assertNotIn("docker_s", values)

    def test_missing_cache_data_cannot_silently_change_cost(self):
        tokens = {"input_tokens": 100, "output_tokens": 5}
        rates = {"input_rate": 2, "output_rate": 3}
        self.assertEqual(api_equivalent(tokens, rates), NA)
        self.assertEqual(api_equivalent(tokens, dict(rates, cached_rate=2)), 215 / 1_000_000)
        self.assertEqual(api_equivalent(dict(tokens, cached_input_tokens=0), rates), 215 / 1_000_000)
        with self.assertRaises(ValueError):
            estimates(inputs=dict(tokens, cached_input_tokens=101))
        with self.assertRaises(ValueError):
            estimates(0)
        with self.assertRaises(ValueError):
            estimates(inputs={"input_rate": -1})


class BenchmarkKpiTests(unittest.TestCase):
    def test_provenance_and_unobserved_values(self):
        report = metrics([{"status": "PASS", "estimated_context_units": 80, "subscription_usage": 7}])
        self.assertEqual(report["estimated_context_units"]["value"], 80)
        self.assertEqual(report["subscription_usage"]["value"], 7)
        for k in ("input_tokens", "cached_input_tokens", "output_tokens", "peak_bytes", "api_equivalent_cost",
                  "actual_billed_cost", "first_attempt_success_rate", "security_correctness"):
            self.assertEqual(report[k], {"numerator": NA, "denominator": 0, "value": NA, "observed": 0})
        with self.assertRaises(ValueError):
            metrics([{"status": "PASS", "token_source": "estimate", "input_tokens": 80}])

    def test_actual_zero_is_preserved(self):
        observed = metrics([{"status": "FAIL", "tools": 0, "actual_billed_cost": 0, "cached_input_tokens": 0}])
        for k in ("tools", "cached_input_tokens", "actual_billed_cost", "success_rate"):
            self.assertEqual(observed[k], {"numerator": 0, "denominator": 1, "value": 0, "observed": 1})
        self.assertEqual(observed["actual_billed_cost_per_success"]["value"], NA)

    def test_eligible_denominators_and_costs_include_failures(self):
        observed = metrics([
            {"status": "PASS", "criteria_passed": 3, "criteria_total": 3, "first_success": False,
             "first_valid_s": 2.5, "elapsed_s": 5, "install_passed": True, "actual_billed_cost": 4,
             "api_equivalent_cost": 8, "unsupported_claims": 1, "claims": 4, "security_passed": True},
            {"status": "TIMEOUT", "criteria_passed": 1, "criteria_total": 2, "first_success": False,
             "elapsed_s": 50, "actual_billed_cost": 3, "security_passed": False},
            {"status": "BLOCKED"},
        ])
        self.assertEqual(observed["success_rate"]["value"], 0.5)
        self.assertEqual(observed["first_attempt_success_rate"]["value"], 0)
        self.assertEqual(observed["functional_coverage"]["value"], 0.8)
        self.assertEqual(observed["installation_success"]["denominator"], 1)
        self.assertEqual(observed["security_correctness"]["value"], 0.5)
        self.assertEqual(observed["first_valid_s"]["value"], 2.5)
        self.assertEqual(observed["elapsed_s"]["numerator"], 55)
        self.assertEqual(observed["unsupported_claim_rate"]["value"], 0.25)
        self.assertEqual(observed["actual_billed_cost_per_success"]["value"], 7)
        self.assertEqual(observed["api_equivalent_cost_per_success"]["value"], NA)

    def test_binary_and_scalar_metrics(self):
        row = {"status": "PASS", "regression_failed": False, "discovery_correct": True,
               "unnecessary_customization": False, "version_error": False, "multi_company_passed": True,
               "interventions": 2, "context_s": 0.5, "rework_cycles": 1, "fabricated_claims": 1,
               "test_claims": 10, "input_tokens": 100, "output_tokens": 10, "cached_input_tokens": 15}
        observed = metrics([row])
        for k, v in {"regression_failure_rate": 0, "discovery_accuracy": 1, "unnecessary_customization_rate": 0,
                     "version_error_rate": 0, "multi_company_correctness": 1, "interventions": 2, "context_s": 0.5,
                     "rework_cycles": 1, "fabrication_rate": 0.1, "cached_input_tokens": 15}.items():
            self.assertEqual(observed[k]["value"], v)

    def test_contradictory_evidence_rejected(self):
        for data in ({"first_success": True}, {"install_passed": 1}, {"first_valid_s": 1},
                     {"criteria_passed": 2, "criteria_total": 1}, {"cached_input_tokens": 21, "input_tokens": 20},
                     {"unsupported_claims": 1}, {"elapsed_s": float("nan")}):
            with self.subTest(fields=data), self.assertRaises(ValueError):
                metrics([dict(status="FAIL", **data)])
        for key, value in (("mode", "warm"), ("currency", "MMK"), ("experiment_id", "other")):
            with self.assertRaises(ValueError):
                metrics([{"status": "PASS"}, {"status": "PASS", key: value}])


class BenchmarkStatisticsTests(unittest.TestCase):
    def test_no_native_execution(self):
        empty = compare([])
        self.assertEqual(empty["status"], "NOT_RUN")
        self.assertFalse(empty["modes"])
        report = compare(pair("one", b="BLOCKED"))
        self.assertEqual(report["status"], "NOT_RUN")
        self.assertEqual(report["modes"]["cold"]["summary"]["success"]["A"], NA)

    def test_correct_pair_counts_and_missing_assignments(self):
        rows = (pair("same") + pair("one", b="FAIL") + pair("two", a="FAIL") +
                pair("failed", "TIMEOUT", "BUDGET_EXHAUSTED") + pair("blocked", b="BLOCKED") +
                pair("missing")[:1])
        report = compare(rows, samples=100)
        self.assertEqual(report["status"], "PARTIAL")
        s = report["modes"]["cold"]["summary"]
        self.assertEqual([s[k] for k in ("both_succeeded", "baseline_only", "eoc_only", "both_failed")], [1] * 4)
        self.assertEqual(s["missing_or_blocked"], 2)
        self.assertEqual(s["tasks"], 4)
        self.assertEqual(s["success"]["difference"], 0)
        self.assertEqual(s["mcnemar_exact_p"], 1.0)

    def test_repetitions_do_not_create_independent_tasks(self):
        rows = pair("repeated", "FAIL", "PASS", repetition=1) + pair("repeated", "PASS", "FAIL", repetition=2)
        rows.extend(pair("single", "FAIL", "PASS"))
        summary = compare(rows)["modes"]["cold"]["summary"]
        self.assertEqual(summary["tasks"], 2)
        self.assertEqual(summary["pairs"], 3)
        self.assertEqual(summary["eoc_only"], 2)
        self.assertEqual(summary["success"]["A"], 0.25)
        self.assertEqual(summary["success"]["B"], 0.75)
        self.assertEqual(summary["success"]["percentage_points"], 50)
        self.assertEqual(summary["success"]["relative_change"], 2.0)
        self.assertEqual(summary["success"]["ci95"], [0, 1])
        limited = compare(rows, repetitions=2)["modes"]["cold"]["summary"]
        self.assertEqual(limited["tasks"], 1)
        self.assertEqual(limited["incomplete_tasks"], ["single"])
        self.assertEqual(limited["success"]["ci95"], NA)
        self.assertEqual(limited["success"]["difference"], 0)

    def test_binary_exact_and_regression(self):
        rows = [row for i in range(6) for row in pair(f"t{i}", "PASS", "FAIL")]
        s = compare(rows, samples=100)["modes"]["cold"]["summary"]
        self.assertEqual(s["mcnemar_exact_p"], 2 / 64)
        self.assertEqual(s["success"]["percentage_points"], -100)
        self.assertEqual(s["success"]["relative_change"], -1)
        self.assertEqual(s["success"]["ci95"], [-1, -1])

    def test_modes_and_subgroups_separate(self):
        rows = pair("cold", a="FAIL", difficulty="easy", category="reporting", version="20.0")
        rows.extend(pair("warm", b="FAIL", mode="warm", difficulty="hard", category="testing", version="17.0"))
        modes = compare(rows)["modes"]
        self.assertEqual(modes["warm"]["by_version"]["17.0"]["success"]["difference"], -1)
        self.assertEqual(modes["cold"]["by_category"]["reporting"]["success"]["relative_change"], NA)
        self.assertEqual(modes["cold"]["by_difficulty"]["easy"]["success"]["difference"], 1)

    def test_exact_duration_score_and_bootstrap_replay(self):
        rows = []
        for i in range(1, 21):
            a, b = pair(f"case{i}")
            rows.extend([dict(a, score=i, elapsed_s=i), dict(b, score=i + 1, elapsed_s=i * 2)])
        result = compare(rows, seed=11)
        self.assertEqual(result, compare(reversed(rows), seed=11))
        s = result["modes"]["cold"]["summary"]
        self.assertEqual(s["score"]["difference"], 1)
        self.assertEqual(s["score"]["ci95"], [1, 1])
        self.assertEqual(s["duration_s"]["median"], {"A": 10.5, "B": 21})
        self.assertEqual(s["duration_s"]["p95"], {"A": 19, "B": 38})
        low, high = s["duration_s"]["ci95"]
        self.assertLess(low, 10.5)
        self.assertGreater(high, 10.5)
        json.dumps(result, allow_nan=False)

    def test_invalid_or_asymmetric_inputs(self):
        a, b = pair("test")
        for rows in ([a, a], [a, dict(b, version="16.0")], [a, dict(b, budget={"seconds": 500})],
                     [a, dict(b, score=101)], [a, dict(b, repetition=0)], [a, dict(b, condition="C")],
                     [a, dict(b, mode="other")], [a, dict(b, status="CALIBRATION")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                compare(rows)

