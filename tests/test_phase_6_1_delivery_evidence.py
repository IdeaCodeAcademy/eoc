"""Verify that observed Phase 6.1 evidence preserves independent execution scopes."""

import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/phase-6-1-asset-register"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class DeliveryEvidenceTests(unittest.TestCase):
    def test_docker_results_bind_the_fixture_and_scope_to_its_actual_revision(self):
        report = load(SAMPLE / "runtime-evidence.json")
        target = load(SAMPLE / "task.json")
        self.assertEqual(report["classification"], "ACTUAL_DISPOSABLE_ODOO_RUNTIME")
        self.assertEqual(report["runtime"]["edition"], target["edition"])
        self.assertEqual(report["runtime"]["revision"], target["source_revision"])
        self.assertFalse(report["runtime"]["host_ports_published"])
        self.assertEqual(report["enterprise"], "NOT RUN")
        self.assertEqual(report["browser_interaction"], "NOT RUN")
        self.assertEqual(report["approval_state"], "OFFLINE_FIXTURE_AUTHORIZATION_ONLY")
        self.assertEqual({row["operation"] for row in report["operations"]}, {"install", "upgrade"})
        for row in report["operations"]:
            with self.subTest(operation=row["operation"]):
                self.assertEqual(row["exit"], 0)
                self.assertEqual((row["tests"]["failed"], row["tests"]["errors"]), (0, 0))
                self.assertGreaterEqual(len(row["tests"]["fixture_methods"]), 11)
        addon = SAMPLE / "eoc_demo_asset_register"
        for name, fact in report["fixture_files"].items():
            with self.subTest(file=name):
                content = (addon / name).read_bytes()
                self.assertEqual(len(content), fact["bytes"])
                self.assertEqual(hashlib.sha256(content).hexdigest(), fact["sha256"])

    def test_native_and_docker_observations_do_not_grant_workflow_approval(self):
        audit = load(ROOT / "evaluations/phase-6-1-workflow-audit.json")
        observed = load(ROOT / "evaluations/phase-6-1-native.json")
        self.assertEqual(audit["state"], "WAITING_APPROVAL")
        self.assertEqual(audit["approval_records"], [])
        self.assertEqual(audit["runtime_verification"], "NOT RUN")
        self.assertEqual(observed["approval_record_count"], 0)
        roles = observed["roles"].values()
        self.assertEqual(len({role["child_thread_id"] for role in roles}), 6)
        self.assertTrue(all(role["status"] == "EXECUTED" and role["artifact_status"] == "VALID" for role in roles))
        self.assertEqual({row["stage_id"] for row in audit["phase_5_handoffs"]}, {"research", "design"})
        for stage in ("development", "review", "qa"):
            self.assertEqual(audit["stages"][stage]["state"], "PLANNED")
            self.assertEqual(audit["stages"][stage]["attempts"], 0)
