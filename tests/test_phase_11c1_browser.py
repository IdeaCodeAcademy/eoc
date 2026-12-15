"""Offline cohort scheduling and receipt durability. No Docker or browser process."""

import json
import subprocess
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from eoc import runtime_browser as browser
from eoc import runtime_matrix as matrix
from eoc.runtime_environment import Limits, registry
from eoc.runtime_report import render


class BrowserCohortTests(unittest.TestCase):
    def setUp(self):
        self.project = Path.cwd()
        self.env = Mock(data={"browser_iterations": 3, "stages": {"transfer": {}},
                              "id": "a" * 32, "database": "synthetic", "version": "19.0", "revision": "b" * 40})

    def invoke(self, adapter):
        with (patch.object(browser.shutil, "which", return_value=str(self.project / "node")),
              patch.object(browser, "loopback", return_value=nullcontext("http://127.0.0.1:12345")),
              patch.object(browser, "_attempt", adapter)):
            return browser.check_browser(self.env, {"company_ids": [1, 2]}, "private-test-value")

    def test_failed_attempt_survives_later_success(self):
        bad = {"reference": "original", "status": "FAIL", "timeout": True}
        later = {"reference": "new", "status": "PASS"}
        result = browser.summarize([bad, later], 2)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["attempts"][0], bad)
        self.assertTrue(result["timeout"])

    def test_reference_reuse_and_incomplete_runs_rejected(self):
        good = {"reference": "once", "status": "PASS"}
        for items in ([good], [good, good]):
            self.assertEqual(browser.summarize(items, 2)["status"], "FAIL")

    def test_timeout_does_not_reissue_mutation_or_echo_exception(self):
        adapter = Mock(side_effect=[{"reference": "first", "status": "PASS"},
                                    subprocess.TimeoutExpired("private-test-value", 10)])
        result = self.invoke(adapter)
        self.assertEqual(adapter.call_count, 2)
        self.assertEqual(self.env.persist.call_count, 2)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(result["attempts"][1]["timeout"])
        self.assertEqual(result["attempts"][1]["retries"], 0)
        self.assertNotIn("private-test-value", str(result))

    def test_only_second_iteration_introduces_response_delay(self):
        adapter = Mock(side_effect=[{"reference": str(i), "status": "PASS"} for i in range(3)])
        result = self.invoke(adapter)
        settings = [call.args[1] for call in adapter.call_args_list]
        self.assertEqual([item["delay"] for item in settings], [False, True, False])
        self.assertEqual([item["iteration"] for item in settings], [1, 2, 3])
        self.assertEqual(result["status"], "PASS")
        self.env.run.assert_called_once()

    def test_stability_requires_browser_and_serial_execution(self):
        for enabled, limit in ((False, 1), (True, 2)):
            with patch.object(matrix, "execute") as execute:
                with self.assertRaises(ValueError):
                    matrix.validate(self.project, self.project, ["19.0"], Limits(concurrency=limit),
                                    authorized=True, stability=True, browser=enabled)
                execute.assert_not_called()

    def test_export_shows_exact_reviewed_container_paths_only(self):
        paths = matrix._module_files("17.0")
        stages = {"standard": {"module_paths": paths}, "environment": {"release": paths["odoo.release"]}}
        run = {"version": "17.0", "edition": "community", "stages": stages}
        self.assertEqual(json.loads(render({"runs": [run]}))["runs"][0], run)
        for key in ("odoo.release", "odoo.addons.eoc_matrix_asset.asset"):
            with patch.dict(paths, {key: "/Users/private/site.py"}):
                self.assertNotIn("private", render({"runs": [run]}))

    def test_eight_independent_cycles_and_mapping_target_last(self):
        pins = registry()
        versions = ["20.0", "19.0", "17.0", "18.0", "16.0"]
        with patch.object(matrix, "execute", return_value={"status": "PASS"}) as execute:
            report = matrix.validate(self.project, self.project, versions, Limits(), browser=True,
                                     authorized=True, stability=True)
        calls = execute.call_args_list
        self.assertEqual(len(report["runs"]), 8)
        self.assertEqual([call.args[2] for call in calls],
                         [pins[v] for v in ("19.0", "17.0", "18.0", "16.0", "20.0")
                          for _ in range(1 if v in ("16.0", "20.0") else 2)])
        self.assertEqual([call.kwargs["iterations"] for call in calls], [5, 5, 5, 5, 5, 5, 3, 3])

