"""Exercise offline condition B controls with disposable synthetic source fragments."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.preflight import treatment
from eoc.runtime_environment import registry


class TreatmentPreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "cold"
        self.project.mkdir()
        self.sources = self.root / "sources"
        self.task = {"title": "Public metadata fixture", "category": "module", "split": "validation",
                     "version": "20.0", "edition": "community", "modules": ["base"], "source": self.stage("20.0")}

    def stage(self, version):
        folder = self.sources / version
        release = "odoo/release.py"
        manifest = "odoo/addons/base/__manifest__.py"
        (folder / manifest).parent.mkdir(parents=True)
        major = int(version.split(".")[0])
        (folder / release).write_text(f'version_info = ({major}, 0, 0)\nraise RuntimeError("must not execute")\n')
        (folder / manifest).write_text('{"name": "Public fixture"}\n')
        return {"revision": registry()[version]["revision"], "files": [release, manifest]}

    def test_capabilities_are_offline_and_disposable(self):
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected process")), \
             patch("socket.socket.connect", side_effect=AssertionError("unexpected socket")):
            result = treatment.verify(self.project, self.task, self.sources)
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(result["native_codex"], "NOT_RUN")
        checks = result["capabilities"]
        self.assertEqual({item["status"] for item in checks.values()}, {"PASS"})
        self.assertEqual(checks["workflows"]["execution"], "NOT_RUN")
        self.assertEqual(checks["agents"]["invocation"], "NOT_RUN")
        self.assertGreater(checks["rules"]["selected"], 0)
        self.assertGreater(checks["skills"]["bodies"], 0)
        self.assertGreater(checks["knowledge"]["version_facts"], 0)
        self.assertEqual(checks["quality_gates"]["malformed"], "FAIL")
        self.assertEqual(checks["quality_gates"]["valid"], "PASS")
        self.assertEqual(checks["source_discovery"]["endpoints"][0]["index"], "CURRENT")
        self.assertEqual(checks["source_discovery"]["endpoints"][0]["functional_fit"], "UNVERIFIED")
        self.assertNotIn(str(self.root), json.dumps(result))
        self.assertNotIn("Public metadata fixture", json.dumps(result))
        self.assertEqual(list(self.project.iterdir()), [])

    def test_warm_memory_is_separate_and_mcp_grants_stay_narrow(self):
        result = treatment.verify(self.project, self.task, None)
        self.assertEqual(result["status"], "BLOCKED")
        checks = result["capabilities"]
        self.assertEqual(checks["source_discovery"]["status"], "BLOCKED")
        self.assertTrue(checks["memory"]["candidate_hidden"])
        self.assertEqual(checks["memory"]["active_hits"], 1)
        self.assertEqual(checks["memory"]["other_series_hits"], 0)
        self.assertTrue(checks["mcp"]["read_only"])
        self.assertEqual(checks["mcp"]["transport_execution"], "NOT_RUN")
        self.assertEqual(checks["mcp"]["project_memory_hits"], 0)
        self.assertGreater(checks["mcp"]["knowledge_hits"], 0)
        self.assertNotIn("source_read", checks["mcp"]["grants"])
        self.assertEqual(list(self.project.iterdir()), [])

    def test_both_migration_endpoints_must_be_available(self):
        self.task["category"] = "migration"
        self.task["source"]["origin"] = {"version": "19.0", **self.stage("19.0")}
        result = treatment.verify(self.project, self.task, self.sources)
        rows = result["capabilities"]["source_discovery"]["endpoints"]
        self.assertEqual({r["version"] for r in rows}, {"19.0", "20.0"})
        self.assertEqual(result["status"], "PASS")
        (self.sources / "19.0/odoo/release.py").unlink()
        self.assertEqual(treatment.verify(self.project, self.task, self.sources)["status"], "BLOCKED")

    def test_wrong_series_or_missing_module_cannot_pass(self):
        self.task["modules"] = ["base", "absent"]
        result = treatment.verify(self.project, self.task, self.sources)
        self.assertEqual(result["status"], "FAIL")
        self.task["modules"] = ["base"]
        (self.sources / "20.0/odoo/release.py").write_text("version_info = (16, 0, 1)\n")
        result = treatment.verify(self.project, self.task, self.sources)
        self.assertEqual(result["capabilities"]["source_discovery"]["status"], "FAIL")

    def test_only_validation_and_public_pins_in_empty_project(self):
        for change in ({"split": "held-out"}, {"split": "development"}, {"edition": "enterprise"},
                       {"source": dict(self.task["source"], revision="f" * 40)}):
            result = treatment.verify(self.project, self.task | change, self.sources)
            self.assertEqual(result["reason"], "invalid_scope")
        marker = self.project / "saved.txt"
        marker.write_text("retained")
        result = treatment.verify(self.project, self.task, self.sources)
        self.assertEqual(result["reason"], "fresh_project_required")
        self.assertEqual(marker.read_text(), "retained")

    def test_reject_redirected_source_without_exposing_path(self):
        source = self.sources / "20.0/odoo/release.py"
        target = source.rename(self.root / "private.py")
        source.symlink_to(target)
        result = treatment.verify(self.project, self.task, self.sources)
        self.assertEqual(result["status"], "FAIL")
        self.assertNotIn(str(target), json.dumps(result))
        self.assertEqual(list(self.project.iterdir()), [])

    def test_syntax_false_positive_or_wrong_gate_is_detected(self):
        outcome = {"status": "PASS", "summary": {"PASS": 1}, "metrics": {"executed_gates": 1},
                   "results": [{"status": "PASS", "path": "check.py", "check_id": "python-syntax"}]}
        with patch.object(treatment, "run_quality", return_value=outcome):
            result = treatment.verify(self.project, self.task, self.sources)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["capabilities"]["quality_gates"]["status"], "FAIL")
