"""Validate isolated rework and fail-closed persisted proof checks."""

import tempfile
import unittest
from pathlib import Path

from scripts.evaluate_phase_6_1_rework import (
    MAX_REWORK,
    _expired,
    _invalid_output,
    _missing_artifact,
    _stale_handoff,
    exercise_rework,
)


class Phase61ReworkTests(unittest.TestCase):
    def isolated(self, action, **options):
        with tempfile.TemporaryDirectory(prefix="eoc-test-rework-") as project:
            return action(Path(project).resolve(), **options)

    def test_failing_fixture_and_validated_handoff_preserve_original_evidence(self):
        report = self.isolated(exercise_rework)
        self.assertEqual(report["states"], ["CHANGES_REQUESTED", "COMPLETED"])
        self.assertEqual(report["review_independence"], "DETERMINISTIC_VALIDATION")
        self.assertEqual(report["native_invocation"], "NOT RUN")
        self.assertEqual(report["odoo_runtime_execution"], "NOT RUN")
        self.assertEqual(report["failed_result"]["exit_code"], 1)
        self.assertEqual(report["corrected_result"]["exit_code"], 0)
        self.assertEqual(report["failed_result"]["test_sha256"], report["corrected_result"]["test_sha256"])
        self.assertNotEqual(report["failed_result"]["code_sha256"], report["corrected_result"]["code_sha256"])
        self.assertTrue(report["handoff"]["validation"]["valid"])
        self.assertTrue(report["original_failure_preserved"])
        self.assertEqual(report["admitted_rework_rounds"], 1)

    def test_rework_bound_rejects_an_additional_request(self):
        report = self.isolated(exercise_rework, exhaust=True)
        self.assertEqual((report["state"], report["error"]), ("BLOCKED", "REWORK_EXHAUSTED"))
        self.assertEqual(report["admitted_rework_rounds"], MAX_REWORK)
        self.assertLessEqual(MAX_REWORK, 3)
        self.assertGreater(report["requests"], MAX_REWORK)

    def test_missing_proof_blocks_ordinary_stage_and_approval(self):
        for approval, already_approved in ((False, False), (True, False), (True, True)):
            with self.subTest(approval=approval, already_approved=already_approved):
                result = self.isolated(_missing_artifact, approval_stage=approval, already_approved=already_approved)
                self.assertEqual((result["state"], result["error"]), ("BLOCKED", "INVALID_HANDOFF"))
                self.assertTrue(result["original_artifact_preserved"])

    def test_expired_approval_invalidates_gate_and_keeps_developer_undispatched(self):
        result = self.isolated(_expired)
        self.assertEqual(result["state"], "WAITING_APPROVAL")
        self.assertEqual(result["developer_attempts"], 0)
        self.assertEqual(result["audit_event"], "approval_invalidated")

    def test_stale_handoff_and_invalid_output_fail_closed(self):
        result = self.isolated(_stale_handoff)
        self.assertEqual(result["state"], "BLOCKED")
        self.assertEqual(result["phase_5_observation"]["comparisons"]["source_revision"], "MISMATCH")
        invalid = self.isolated(_invalid_output)
        self.assertEqual(invalid["state"], "WAITING_INPUT")
        self.assertEqual(invalid["commit"], "NONE")


if __name__ == "__main__":
    unittest.main()
