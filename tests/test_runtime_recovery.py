"""Bounded transfer recovery and minimal evidence regressions."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eoc.runtime_cli import _recover_transfer
from eoc.runtime_environment import Limits, registry
from eoc.runtime_matrix import MAPPING, STAGES
from eoc.runtime_report import compact_receipt


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(authorize_disposable=True, browser=True, stability=True,
                                    recover_transfer="a" * 32, project=None, sources=None)
        self.stages = {k: {"status": "PASS"} for k in STAGES}
        directions = {v: {"status": "BLOCKED", "reason": "No cleaned, upgraded source receipt."} for v in MAPPING}
        self.stages["transfer"] = {"status": "BLOCKED", "directions": directions}
        self.stages["browser"]["attempts"] = [{"status": "PASS"} for _ in range(3)]
        self.prior = {"id": self.args.recover_transfer, "version": "20.0", "edition": "community",
                      "revision": registry()["20.0"]["revision"], "status": "PARTIAL",
                      "cleanup": {"status": "PASS"}, "browser_iterations": 3, "stages": self.stages}
        self.validate = Mock()
        self.enterContext(patch("eoc.runtime_environment.history", return_value=[self.prior]))
        self.doctor = self.enterContext(patch("eoc.runtime_cli.doctor", return_value={"status": "PASS"}))

    def recover(self):
        return _recover_transfer(self.args, Limits(), self.validate)

    def test_does_not_derive_authority_from_history(self):
        self.args.authorize_disposable = False
        with self.assertRaises(ValueError):
            self.recover()
        self.doctor.assert_not_called()
        self.validate.assert_not_called()

    def test_refuses_other_failures(self):
        for obj, key, bad in ((self.prior, "revision", "0" * 40), (self.prior, "edition", "enterprise"),
                              (self.prior["cleanup"], "status", "FAIL"), (self.stages["security"], "status", "FAIL"),
                              (self.prior, "browser_iterations", 1), (self.stages["transfer"], "directions", {})):
            old = obj[key]
            obj[key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.recover()
            obj[key] = old
        self.validate.assert_not_called()

    def test_preflight_and_first_failure_stop(self):
        self.doctor.return_value = {"status": "BLOCKED"}
        with self.assertRaises(ValueError):
            self.recover()
        self.validate.assert_not_called()
        self.doctor.return_value = {"status": "PASS"}
        self.validate.return_value = {"runs": [{"id": "new"}], "status": "FAIL"}
        result = self.recover()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["recovery_of"], self.prior["id"])
        self.validate.assert_called_once()

    def test_compact_preserves_failures_without_raw_context(self):
        self.stages["browser"] = {"status": "FAIL", "attempts": [
            {"iteration": 1, "status": "FAIL", "reason": "private trace"},
            {"iteration": 2, "status": "PASS"}]}
        result = compact_receipt(self.prior)
        self.assertEqual([r["status"] for r in result["browser_attempts"]], ["FAIL", "PASS"])
        self.assertEqual(result["outcomes"]["browser"], "FAIL")
        self.assertEqual(result["outcomes"]["transfer"], "BLOCKED")
        self.assertNotIn("private trace", str(result))
        self.assertIsNone(result["native_methods"]["upgrade"])

    def test_fresh_cohort_and_compatibility_gate(self):
        self.prior.update(database="initial", fixtures={n: {"sha256": n * 64} for n in ("1", "2")})
        runs = [{**self.prior, "version": v, "status": "PASS", "id": "run" + v, "database": "db" + v}
                for v in (*MAPPING, "20.0")]
        linked = {v: {"source_run": "run" + v, "status": "PASS"} for v in MAPPING}
        runs[-1]["stages"] = {"transfer": {"directions": linked, "status": "PASS"}}
        self.validate.side_effect = lambda *a, **kw: {"runs": [next(r for r in runs if r["version"] == a[2][0])],
                                                     "status": "PASS"}
        with patch("eoc.runtime_reconcile.reconcile") as review:
            for finding, expected in (("CONFIRMED", "PASS"), ("CONTRADICTED", "FAIL"), ("UNRESOLVED", "PARTIAL")):
                review.return_value = {"counts": {"CONTRADICTED": int(expected == "FAIL")},
                                       "findings": [{"status": finding}]}
                self.assertEqual(self.recover()["status"], expected)
            self.assertEqual([call.kwargs["stability"] for call in self.validate.call_args_list[:4]],
                             [False, False, False, True])
            runs[-1]["database"] = "initial"
            self.assertEqual(self.recover()["status"], "BLOCKED")
            runs[-1]["database"] = "fresh"
            linked["16.0"]["source_run"] = "stale"
            self.assertEqual(self.recover()["status"], "BLOCKED")
            self.assertEqual(self.prior["status"], "PARTIAL")
