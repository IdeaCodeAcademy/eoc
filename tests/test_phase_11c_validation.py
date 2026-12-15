"""Preserve the existing external data contract and validator failure isolation."""

import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from eoc import (
    hooks,
    local_runner,
    native_validation,
    phase7_workflow,
    runner_contract,
    source_analysis,
    source_project,
)
from eoc.workflow_adapters import _stage_criteria
from eoc.workflow_store import digest


class ValidationContractTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def test_hook_boundary_conceals_arbitrary_adapter_errors(self):
        class AdapterFault(Exception):
            pass

        def broken(*args):
            raise AdapterFault("internal detail")

        hook = SimpleNamespace(id="validation", timeout=1)
        failed = hooks._run(broken, None, hook)
        self.assertEqual(failed, {"status": "FAIL", "reason": "registered validator failed", "findings": []})
        self.assertEqual(hooks._run(lambda *_: {"status": "PASS"}, None, hook), {"status": "PASS"})

    def test_hook_mode_and_capabilities_shape(self):
        for value in ({"mode": []}, {"capabilities": "test_execution"}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "expected types"):
                hooks.make_event(self.folder, "before_test", **value)

    def test_native_trace_rejects_non_objects(self):
        trace = self.folder / "events.jsonl"
        trace.write_text('{"type":"valid"}\nnull\n', encoding="utf-8")
        with closing(native_validation.read_events(trace)) as rows:
            self.assertEqual(next(rows), {"type": "valid"})
            with self.assertRaisesRegex(ValueError, "^invalid native event$"):
                next(rows)

    def test_quality_policy_and_decision_reject_arrays(self):
        with self.assertRaisesRegex(ValueError, "explicit stage"):
            phase7_workflow.validate_policy(self.folder, {"stages": []}, {
                "module": "sale", "profile": "STANDARD", "stage": []}, "MANUAL")
        with self.assertRaisesRegex(ValueError, "criterion decision must be an object"):
            source_analysis._decision([], {}, [], [])
        for key in ("criteria", "acceptance_criteria"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "must be an array"):
                _stage_criteria({key: "bad"})

    def test_source_input_shapes(self):
        config = self.folder / "eoc.local.yaml"
        for value, reason in (([], "project configuration"), ({"discovery": []}, "discovery configuration")):
            config.write_text(json.dumps(value), encoding="utf-8")
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, reason):
                source_project._load_config(self.folder, config.name)
        with self.assertRaisesRegex(ValueError, "ordered list"):
            source_project._source_entries(self.folder, {}, [], False)
        with self.assertRaisesRegex(ValueError, "pinned local source tree"):
            local_runner._source_paths(self.folder, None)

    def test_runner_wire_values_prioritize_shape_before_digest(self):
        request = {
            "schema_version": 1, "request_id": "runner-" + "1" * 32, "project_id": "a" * 64,
            "workflow_run_id": "workflow", "stage_id": "check", "operation": "validate_module",
            "module": "sale", "module_sha256": "b" * 64, "source_revision": runner_contract.PINNED_COMMUNITY_REVISION,
            "target_version": "20.0", "edition": "community", "test_profile": "fast",
            "expected_output": runner_contract.CONTRACT["validate_module"], "authorization_ref": "test",
            "approval_digest": "a" * 64, "stage_input_hash": "a" * 64, "created_at": "2026-01-01T00:00:00Z",
            "expires_at": "2026-01-01T00:10:00Z",
        }
        request["request_digest"] = digest(request)
        base = {k: request[k] for k in ("schema_version", "request_id", "request_digest", "project_id",
                                         "workflow_run_id", "stage_id", "module", "module_sha256", "source_revision",
                                         "test_profile", "operation", "expected_output")}
        base.update(authorization_digest="f" * 64, execution="TRUSTED_LOCAL_RUNNER", status="BLOCKED",
                    checks=dict.fromkeys(runner_contract.CHECKS, "NOT_RUN"), test_counts={}, steps=[],
                    evidence={}, environment={}, started_at=request["created_at"], ended_at=request["created_at"],
                    content_fingerprint=base["module_sha256"], result_digest="f" * 64)
        for field in ("steps", "test_counts", "environment", "evidence"):
            reason = "structured" if field in ("steps", "test_counts") else "missing runner environment"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, reason):
                runner_contract.validate_result(request, {**base, field: None})
