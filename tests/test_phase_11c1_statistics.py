"""Browser stability reports use the supplied evidence only. No browser or Docker is started."""

import copy
import json
import re
import unittest

from eoc.runtime_report import _matrix, render, stability


def attempt(duration=1.5, **extra):
    return {"status": "PASS", "retries": 0, "duration_s": duration, **extra}


def run(day, *attempts, database="one", version="19.0", edition="community"):
    browser = {**attempts[0], "planned": 5, "attempts": list(attempts)}
    return {"started": f"2026-01-{day:02d}", "version": version, "edition": edition, "database": database,
            "status": browser["status"], "stages": {"browser": browser}}


class BrowserStatistics(unittest.TestCase):
    def test_order_and_summary_do_not_erase_a_failure_or_repeat_the_first_attempt(self):
        early = run(1, attempt(), attempt(status="FAIL", timeout=True))
        late = run(2, attempt(), attempt(), database="two")
        report = stability([late, early])
        self.assertEqual(report["attempted"], 4)
        self.assertEqual(report["first_passes"], 3)
        self.assertEqual(report["failures"], 1)
        self.assertEqual(report["timeouts"], 1)
        self.assertEqual(report["database_count"], 2)
        self.assertEqual(report["final_consecutive"], 2)

    def test_retries_break_the_streak_and_have_their_own_count(self):
        report = stability([run(1, attempt(), attempt(retries=2)), run(2, attempt())])
        self.assertEqual(report["database_count"], 1)
        self.assertEqual(report["first_passes"], 2)
        self.assertEqual(report["final_consecutive"], 1)
        self.assertEqual(report["retries"], 2)

    def test_nearest_rank_percentiles_include_timed_failures_and_ignore_invalid_durations(self):
        attempts = [attempt(i) for i in range(1, 20)] + [attempt(20, status="FAIL")]
        attempts.extend(attempt(v) for v in (None, -4, False, "4", float("nan"), float("inf")))
        report = stability([run(1, *reversed(attempts))])
        self.assertEqual(report["timed"], 20)
        self.assertEqual(report["median_s"], 10)
        self.assertEqual(report["p95_s"], 19)
        self.assertIsNone(stability([])["median_s"])
        self.assertIsNone(stability([])["p95_s"])

    def test_timeout_with_correct_persistence_and_stale_badge_is_visible(self):
        transition = {"expected": "active", "orm": {"state": "active"}, "final_orm": {"state": "active"},
                      "rendered": {"initial": "draft", "value": "draft"}, "beforeReload": "unresolved",
                      "reload": {"initial": "active", "value": "active"}, "persisted": "active",
                      "reopen": {"initial": "active", "value": "active"}, "reopened": "active"}
        result = stability([run(1, attempt(status="FAIL", timeout=True, states=[transition]))])
        self.assertEqual(result["initial_stale_samples"], 1)
        self.assertEqual(result["initial_samples"], 3)
        self.assertEqual(result["backend_inconsistencies"], 0)
        self.assertEqual(result["frontend_inconsistencies"], 1)
        self.assertEqual(result["frontend_samples"], 3)
        self.assertEqual(result["timeouts"], 1)

    def test_transient_initial_samples_are_distinct_from_settled_and_backend_errors(self):
        changes = [{"expected": "active", "rendered": {"initial": "draft", "value": "active"}},
                   {"expected": "retired", "rendered": {"initial": "active", "value": "retired"}}]
        report = stability([run(1, attempt(states=changes))])
        self.assertEqual(report["initial_stale_samples"], 2)
        self.assertEqual(report["first_passes"], 1)
        self.assertEqual(report["frontend_inconsistencies"], 0)
        changes[0].update(orm={"state": "draft"}, final_orm={"state": "draft"})
        report = stability([run(1, attempt(states=changes))])
        self.assertEqual(report["orm_samples"], 2)
        self.assertEqual(report["backend_inconsistencies"], 1)
        self.assertEqual(report["first_passes"], 0)
        self.assertEqual(report["unverified"], 1)

    def test_missing_data_and_legacy_results_do_not_supply_new_attempts(self):
        legacy = {"stages": {"browser": {"status": "PASS", "seconds": 99, "states": []}}}
        interrupted = run(1, attempt(), None, {"status": "PASS", "states": [None]})
        result = stability([legacy, interrupted, {}, {"stages": {"browser": {"status": "NOT_RUN"}}}])
        self.assertEqual(result["legacy_runs"], 1)
        self.assertEqual(result["attempted"], 2)
        self.assertEqual(result["first_passes"], 1)
        self.assertEqual(result["unverified"], 2)
        self.assertEqual(result["final_consecutive"], 0)
        self.assertEqual(result["timed"], 1)

    def test_malformed_attempt_list_does_not_become_a_legacy_pass(self):
        broken = run(2, attempt())
        broken["stages"]["browser"]["attempts"] = "invalid"
        result = stability([broken, run(1, attempt())])
        self.assertEqual(result["attempted"], 1)
        self.assertEqual(result["legacy_runs"], 0)
        self.assertEqual(result["final_consecutive"], 0)
        self.assertEqual(result["unverified"], 1)

    def test_dashboard_uses_all_runs_in_scope_and_retains_the_latest_evidence(self):
        data = {"product": "test", "runs": [run(2, attempt()), run(1, attempt(status="FAIL")),
                                            run(3, attempt(), version="17.0"), run(4, attempt(), edition="enterprise")]}
        original = copy.deepcopy(data)
        doc = render(data, "html")
        rows = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', doc)[1])["rows"]
        self.assertEqual(rows, _matrix(data))
        row = next(r for r in rows if r["version"] == "19.0" and r["edition"] == "community")
        self.assertEqual(row["stability"]["attempted"], 2)
        self.assertEqual(row["stability"]["failures"], 1)
        self.assertEqual(row["status"], "PASS")
        self.assertEqual(row["evidence"], data["runs"][0])
        self.assertIn("Browser stability across recorded runs", doc)
        self.assertEqual(data, original)
