"""Isolated synthetic receipts. No runtime or Enterprise files are required."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.runtime_environment import registry
from eoc.runtime_mapping import mapping_plan
from eoc.runtime_reconcile import DIRECTIONS, coverage, reconcile, stable_id
from scripts.evaluate_phase_11c import evaluate

ROOT = Path(__file__).resolve().parents[1]


def receipt(version="20.0"):
    profile = registry()[version]
    image = "sha256:" + "1" * 64
    observations = {"views.list": "tree" if version in {"16.0", "17.0"} else "list", "views.form": "form"}
    return {"id": "synthetic", "version": version, "edition": "community", "revision": profile["revision"],
            "image_id": image, "identity": {"odoo": {"id": image}, "version": version,
                                            "digest": profile["references"]["odoo/release.py"]},
            "stages": {stage: {"status": "PASS", "observations": observations.copy()}
                       for stage in ("seed", "upgrade")}}


def result(run, subject):
    return next(r for r in reconcile([run])["findings"] if r["id"] == subject)


class ReconciliationTests(unittest.TestCase):
    def test_contradictions_precede_unresolved_and_reference_corrections(self):
        run = receipt()
        run["stages"]["upgrade"]["observations"]["views.list"] = "tree"
        report = reconcile([run])
        self.assertEqual(report["status"], "FAIL")
        first = report["findings"][0]
        self.assertEqual(first["status"], "CONTRADICTED")
        self.assertEqual(first["id"], "views.list.20")
        self.assertEqual(first["source"]["revision"], run["revision"])
        self.assertTrue(first["source"]["path"])
        self.assertTrue(first["source"]["skills"])
        self.assertTrue(first["required_correction"])
        self.assertEqual(len(first["observations"]), 2)
        self.assertEqual(report["findings"][1]["status"], "UNRESOLVED")

    def test_scope_and_status_limit_confirmation(self):
        for series, *_ in DIRECTIONS:
            with self.subTest(series=series):
                row = result(receipt(series), "views.list." + series[:2])
                self.assertEqual(row["status"], "CONFIRMED")
        run = receipt()
        for stage in run["stages"].values():
            stage["observations"]["views.action"] = "list,form"
        self.assertEqual(result(run, "views.action.20")["status"], "PARTIALLY_CONFIRMED")
        run["stages"]["seed"]["status"] = "FAIL"
        self.assertEqual(result(run, "views.list.20")["status"], "UNRESOLVED")
        run["stages"]["seed"]["status"] = "NOT_RUN"
        self.assertEqual(result(run, "views.list.20")["status"], "PARTIALLY_CONFIRMED")
        run["stages"]["upgrade"]["observations"]["views.list"] = "malformed value"
        self.assertEqual(result(run, "views.list.20")["observations"], [])

    def test_unverified_identity_cannot_upgrade_a_fact(self):
        for replacement in ({"revision": "b" * 40}, {"image_id": None}, {"identity": {}}, {"id": "../leak"}):
            with self.subTest(replacement=replacement):
                report = reconcile([{**receipt(), **replacement}])
                self.assertEqual(report["status"], "UNVERIFIED")
                self.assertFalse(any(row["pin_matched"] for row in report["findings"]))
        raw = receipt()
        for field in ("version", "digest"):
            test = copy.deepcopy(raw)
            test["identity"][field] = "mismatch"
            self.assertEqual(reconcile([test])["counts"]["CONFIRMED"], 0)

    def test_empty_unknown_and_enterprise_do_not_borrow_community_results(self):
        self.assertEqual(reconcile([])["status"], "NOT_RUN")
        unknown = {**receipt(), "version": "99.0"}
        private = {**receipt(), "edition": "enterprise"}
        data = reconcile([receipt(), unknown, private])
        self.assertEqual(data["counts"]["NOT_APPLICABLE"], 1)
        self.assertEqual(result(private, "scope")["status"], "UNRESOLVED")
        self.assertFalse(result(private, "scope")["pin_matched"])
        self.assertEqual(data["counts"]["CONFIRMED"], 2)
        for bad in ({"version": "20"}, {"edition": "private"}):
            with self.assertRaises(ValueError):
                reconcile([{**receipt(), **bad}])

    def test_purchase_absent_missing_and_failed_controls(self):
        key = "phase-11b.purchase-boundary"
        self.assertEqual(result(receipt("17.0"), key)["status"], "NOT_APPLICABLE")
        run = receipt()
        baseline = result(run, key)
        self.assertEqual(baseline["status"], "UNRESOLVED")
        self.assertEqual(len(baseline["references"]), 3)
        stage = run["stages"]["purchase"] = {"status": "PASS", "checks": {"below": True}}
        self.assertEqual(result(run, key)["status"], "PARTIALLY_CONFIRMED")
        stage["checks"] = dict.fromkeys(baseline["tests"], True)
        self.assertEqual(result(run, key)["status"], "CONFIRMED")
        stage["checks"]["equal"] = False
        self.assertEqual(result(run, key)["status"], "UNRESOLVED")
        stage["checks"]["equal"] = 1
        self.assertEqual(result(run, key)["status"], "PARTIALLY_CONFIRMED")

    def test_synthetic_cases_reproduce_the_separate_evaluation(self):
        self.assertEqual(evaluate(), json.loads((ROOT / "evaluations/phase-11c-results.json").read_bytes()))
        self.assertEqual(evaluate()["status"], "PASS")

    def test_transfer_reconciliation_needs_both_receipts_and_binds_the_plan(self):
        source, target = receipt("19.0"), receipt()
        plan = mapping_plan(Path(self.enterContext(tempfile.TemporaryDirectory())).resolve(), "19.0")
        source.update(id="source", database="first", cleanup={"status": "PASS"},
                      fixtures={"1": {"sha256": plan["source_sha256"]}})
        target.update(id="target", database="second", fixtures={"2": {"sha256": plan["target_sha256"]}})
        actual = {"status": "PASS", "source_run": source["id"], "source_revision": source["revision"],
                  "plan": plan, "checks": dict.fromkeys(plan["required_checks"], True),
                  "source_count": 3, "target_count": 3}
        target["stages"]["transfer"] = {"status": "PASS", "directions": {"19.0": actual}}

        def status(*runs):
            return next(row for row in reconcile(list(runs))["findings"]
                        if row["id"] == "phase-11b.mapping.19.0-to-20.0")["status"]

        self.assertEqual(status(target), "UNRESOLVED")
        self.assertEqual(status(source, source, target), "UNRESOLVED")
        self.assertEqual(status(source, target), "CONFIRMED")
        self.assertEqual(status(source, {**target, "database": "first"}), "UNRESOLVED")
        actual["checks"]["totals"] = False
        actual["status"] = "FAIL"
        self.assertEqual(status(source, target), "CONTRADICTED")
        del actual["checks"]["totals"]
        self.assertEqual(status(source, target), "PARTIALLY_CONFIRMED")
        plan["target_sha256"] = "f" * 64
        self.assertEqual(status(source, target), "UNRESOLVED")


class CoverageTests(unittest.TestCase):
    def test_original_population_and_new_scope_remain_distinct(self):
        report = coverage()
        self.assertEqual(report["runtime_resolutions"], 0)
        self.assertEqual(report["reproduced_files"], 210)
        self.assertEqual(report["additional_files"], 50)
        for (src, dst, count), row in zip(DIRECTIONS, report["directions"], strict=True):
            with self.subTest(source=src, target=dst):
                self.assertEqual(sum(row["observed_side_before"].values()), count)
                self.assertEqual(sum(row["causes"].values()) + sum(row["paired"].values()), count)
                self.assertGreater(row["expanded_all_unverified"], row["after"])
                self.assertEqual(len(row["pair_ids_sha256"]), 64)
        self.assertEqual(sum(r["resolved"] for r in report["directions"]), 698)

    def test_population_changes_and_stale_pins_are_rejected(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        path = root / "evaluations/phase-11c-coverage.json"
        path.parent.mkdir()
        original = coverage()
        for field, value in (("before", 1), ("resolved", 0), ("after", 1), ("causes", {}), ("source", "17.0")):
            bad = copy.deepcopy(original)
            bad["directions"][0][field] = value
            path.write_text(json.dumps(bad), encoding="utf-8")
            with patch("eoc.runtime_reconcile.resource_root", return_value=root), self.assertRaises(ValueError):
                coverage()
        original["revisions"]["19.0"] = "c" * 40
        path.write_text(json.dumps(original), encoding="utf-8")
        with patch("eoc.runtime_reconcile.resource_root", return_value=root), self.assertRaises(ValueError):
            coverage()

    def test_identifier_binds_both_pins_occurrence_and_original_evidence(self):
        ref = {"path": "models/model.py", "line_start": 17, "fingerprint": "d" * 64}
        row = {"before": ref, "after": None, "declaration": "field", "model": "m", "name": "n", "module": "fixture"}
        same = stable_id("a", "b", row, 0)
        self.assertEqual(same, stable_id("a", "b", copy.deepcopy(row), 0))
        self.assertEqual(len({same, stable_id("a", "b", row, 1), stable_id("a", "c", row, 0),
                              stable_id("c", "b", row, 0), stable_id("a", "b", {**row, "name": "z"}, 0),
                              stable_id("a", "b", {**row, "before": None, "after": ref}, 0)}), 6)
