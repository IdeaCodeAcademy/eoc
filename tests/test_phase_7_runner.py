"""Offline runner contract, trust boundary, timeout and owned-resource regressions."""

import json
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from eoc.local_runner import PROPOSAL_ARTIFACT, REQUEST_ARTIFACT, Runner
from eoc.runner_contract import (
    PINNED_COMMUNITY_REVISION,
    inventory,
    validate_request,
    validate_result,
)
from eoc.runner_runtime import (
    RuntimeBlocked,
    RuntimeFailure,
    _assert_populated_snapshot,
    _compare_upgrade_snapshots,
    _read_owned,
    _step,
    _summary,
    cleanup,
)
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import (
    decide_approval,
    normalize_task,
    resume_workflow,
    start_workflow,
)
from eoc.workflow_store import WorkflowStore

ROOT = Path(__file__).resolve().parent.parent
MODULE = "runner_test_addon"


class LocalRunnerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.project = self.directory / "project"
        self.addon = self.project / "addons" / MODULE
        self.addon.mkdir(parents=True)
        (self.addon / "__manifest__.py").write_text("{'name': 'Runner test addon'}\n")
        self.initializer = self.addon / "__init__.py"
        self.initializer.write_text("# Test fixture\n")
        stage = {"required_capabilities": [], "max_attempts": 1, "retryable_errors": [], "backoff_seconds": 0}
        definition = {
            "id": "runner-test-review", "version": "1.0", "title": "Runner fixture",
            "purpose": "Verify the explicit role, approval, and execution boundary.",
            "selection": {"triggers": ["verify the isolated fixture"], "tasks": ["testing"], "agents": ["odoo-qa-engineer"]},
            "stages": [
                {**stage, "id": "approve-addon", "title": "Review exact addon", "type": "approval", "action": "approve-addon",
                 "depends_on": [], "required_outputs": []},
                {**stage, "id": "qa", "title": "Review QA evidence", "type": "agent", "agent": "odoo-qa-engineer",
                 "task": "testing", "depends_on": ["approve-addon"], "required_outputs": ["verification"]},
            ],
            "terminal_states": ["COMPLETED", "FAILED", "CANCELLED", "REJECTED"], "max_rework_attempts": 1,
        }
        (self.project / "workflows.local.yaml").write_text(json.dumps({
            "schema_version": 1, "namespace": "runner-test", "workflows": ["runner-test-review.yaml"]
        }))
        (self.project / "runner-test-review.yaml").write_text(json.dumps(definition))
        self.store = WorkflowStore(self.project)
        self.catalog = load_workflow_catalog(ROOT, project=self.project, extension_config="workflows.local.yaml")
        self.runner = Runner(ROOT, self.project, state_directory=self.directory / "operator-state")
        self.task = normalize_task({
            "objective": "Verify the isolated fixture in a runner test.", "task": "testing",
            "version": "20.0", "edition": "community", "source_revision": PINNED_COMMUNITY_REVISION,
            "workflow_config": "workflows.local.yaml",
        })
        self.permissions = {"scope": "disposable", "available": ["test_execution"], "authorized": ["test_execution"]}

    def start(self, *, approved=True, permissions=None):
        run, _ = start_workflow(self.catalog, self.store, self.task, workflow="runner-test-review", mode="MANUAL",
                                permissions=permissions or self.permissions)
        run_id = run["id"]
        resume_workflow(ROOT, self.store, self.catalog, run_id)
        if approved:
            decide_approval(self.store, run_id, "approve-addon", "APPROVE", reason="Review fixture for disposable QA")
            resume_workflow(ROOT, self.store, self.catalog, run_id)
        return run_id

    def request(self, run_id=None, **options):
        return self.runner.request(module=MODULE, profile=options.pop("profile", "fast"),
                                   run_id=run_id or self.start(), stage_id="qa", **options)

    def authorize(self, request):
        return self.runner.authorize(request["request_id"], expected_digest=request["module_sha256"])

    def test_untrusted_request_does_not_grant_execution(self):
        request = self.request()
        identifier = request["request_id"]
        self.assertEqual(self.runner.register(request), request)
        self.assertEqual(self.runner.status(identifier)["state"], "REQUESTED")
        with self.assertRaisesRegex(ValueError, "unused local authorization"):
            self.runner.execute(identifier)
        with self.assertRaisesRegex(ValueError, "exact reviewed addon"):
            self.runner.authorize(identifier, expected_digest="0" * 64)

    def test_wrong_capability_and_unapproved_stage_cannot_request(self):
        with self.assertRaisesRegex(ValueError, "eligible QA stage"):
            self.request(self.start(approved=False))
        with self.assertRaisesRegex(ValueError, "authorized disposable"):
            self.request(self.start(permissions={"scope": "disposable", "available": ["test_execution"]}))

    def test_only_allowlisted_fields_and_profile_operations_are_accepted(self):
        request = self.request()
        with self.assertRaisesRegex(ValueError, "operation is not permitted"):
            self.request(request["workflow_run_id"], operation="clean_install")
        for field in ("command", "docker_args", "volumes", "source_root", "script", "database"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "unknown or missing"):
                validate_request({**request, field: "injected"})
        with self.assertRaisesRegex(ValueError, "technical addon"):
            self.runner.request(module="../../outside", profile="fast", run_id=request["workflow_run_id"], stage_id="qa")

    def test_expired_authorization_cannot_run(self):
        request = self.request(ttl=60)
        identifier = request["request_id"]
        self.authorize(request)
        from eoc.runner_contract import date

        future = (date(request["expires_at"]) + timedelta(seconds=1)).isoformat()
        with (
            patch("eoc.local_runner.utc_now", return_value=future),
            self.assertRaisesRegex(ValueError, "expired"),
        ):
            self.runner.execute(identifier)

    def test_changed_content_and_revoked_approval_cannot_run(self):
        request = self.request()
        identifier = request["request_id"]
        self.authorize(request)
        original = self.initializer.read_text()
        self.initializer.write_text("# changed after review\n")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            self.runner.execute(identifier)
        self.initializer.write_text(original)
        decide_approval(self.store, request["workflow_run_id"], "approve-addon", "REVOKE", reason="Review invalidated")
        with self.assertRaises(ValueError):
            self.runner.execute(identifier)

    def test_duplicate_execution_and_cross_project_result_are_rejected(self):
        request = self.request()
        identifier = request["request_id"]
        authorization = self.authorize(request)
        result = self.runner.execute(identifier)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["authorization_digest"], authorization["digest"])
        self.assertEqual(result, self.runner.results(identifier))
        with self.assertRaisesRegex(ValueError, "unused local authorization"):
            self.runner.execute(identifier)
        self.assertEqual([event["event"] for event in self.runner.status(identifier)["events"]],
                         ["REQUESTED", "AUTHORIZED", "RUNNING", "PASS"])
        other_project = self.directory / "other"
        other_project.mkdir()
        other = Runner(ROOT, other_project, state_directory=self.directory / "operator-state")
        with self.assertRaisesRegex(ValueError, "no runner state"):
            other.results(identifier)
        with self.assertRaisesRegex(ValueError, "binding mismatch"):
            validate_result(request, {**result, "project_id": other.workflow.project_id})
        self.initializer.write_text("# stale\n")
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            self.runner.results(identifier)

    def test_interrupted_execution_remains_nonreplayable(self):
        request = self.request()
        identifier = request["request_id"]
        self.authorize(request)
        with patch("eoc.runner_runtime.execute", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.runner.execute(identifier)
        self.assertEqual(self.runner.status(identifier)["state"], "INTERRUPTED")
        with self.assertRaisesRegex(ValueError, "unused local authorization"):
            self.runner.execute(identifier)
        self.assertEqual(self.runner.cleanup(identifier)["status"], "PASS")
        with self.assertRaisesRegex(ValueError, "no trusted completed result"):
            self.runner.results(identifier)

    def test_recovers_a_nonrunning_process_claim(self):
        request = self.request()
        identifier = request["request_id"]
        self.authorize(request)
        with self.runner._locked(exclusive=True), self.runner._connect() as ledger:
            self.runner._change(ledger, identifier, "RUNNING")
            with self.assertRaisesRegex(ValueError, "runner is busy"):
                self.runner.cleanup(identifier)
        self.assertEqual(self.runner.cleanup(identifier)["status"], "PASS")
        self.assertEqual(self.runner.status(identifier)["state"], "INTERRUPTED")

    def test_native_proposal_is_bound_to_the_exact_request_before_authorization(self):
        candidate = self.request()
        run_id = candidate["workflow_run_id"]
        self.assertEqual(self.store.snapshot(run_id)["stages"]["qa"]["state"], "WAITING_INPUT")

        def stage_proposal(run, tx):
            return tx.artifact("qa", PROPOSAL_ARTIFACT, {
                "module_sha256": candidate["module_sha256"], "package_id": run["stages"]["qa"]["latest_artifact"],
                "proof": {
                    "role": "odoo-qa-engineer", "status": "EXECUTED", "artifact_status": "VALID",
                    "stage_identity": {"project_id": run["project_id"], "run_id": run_id, "stage_id": "qa",
                                       "input_hash": candidate["stage_input_hash"]},
                },
                "status": "REQUEST_RECOMMENDED",
                "proposal": {"verification": ["QA_REQUEST", "OPERATION validate_module",
                              f"MODULE_SHA256 {candidate['module_sha256']}", f"SOURCE_REVISION {PINNED_COMMUNITY_REVISION}"]},
            }, revision=PINNED_COMMUNITY_REVISION, generation="LOCAL_OPERATOR")

        proposal = self.store.transact(run_id, stage_proposal)
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.request(run_id, profile="standard", proposal_artifact=proposal["id"])
        linked = self.request(run_id, proposal_artifact=proposal["id"])
        self.assertEqual(linked["proposal_artifact_digest"], proposal["hash"])
        records = self.store.artifacts(run_id, "qa")
        self.assertEqual([row["content"] for row in records if row["kind"] == REQUEST_ARTIFACT], [linked])
        self.authorize(linked)
        self.assertEqual(self.runner.execute(linked["request_id"])["status"], "PASS")

    def test_snapshot_rejects_symlink_hardlink_and_different_digest(self):
        first = inventory(self.addon)["sha256"]
        self.initializer.write_text("# Other content\n")
        self.assertNotEqual(first, inventory(self.addon)["sha256"])
        outsider = self.project / "other.py"
        outsider.write_text("pass\n")
        link = self.addon / "outside.py"
        link.symlink_to(outsider)
        with self.assertRaisesRegex(ValueError, "unexpected addon entry"):
            inventory(self.addon)
        link.unlink()
        os.link(outsider, link)
        with self.assertRaisesRegex(ValueError, "unexpected addon file"):
            inventory(self.addon)


class RunnerDriverTests(unittest.TestCase):
    def test_native_logger_boundary(self):
        logger = f"odoo.addons.{MODULE}.tests"
        message = ": Starting TestAsset.test_example ...\n0 failed, 0 error(s) of 1 tests"
        for other in (logger + "_helpers", "other." + logger, logger + " unrelated"):
            with self.subTest(logger=other), self.assertRaisesRegex(RuntimeFailure, "named native"):
                _summary(other + message, MODULE)
        valid = "INFO db " + logger + ".nested.test_asset" + message
        self.assertEqual(_summary(valid, MODULE)["named_methods"], ["TestAsset.test_example"])

    def test_zero_and_failed_tests_cannot_form_a_successful_summary(self):
        with self.assertRaisesRegex(RuntimeFailure, "named native"):
            _summary("0 failed, 0 error(s) of 0 tests", MODULE)
        methods = f"odoo.addons.{MODULE}.tests.test_asset: Starting TestAsset.test_example ...\n"
        with self.assertRaisesRegex(RuntimeFailure, "did not finish cleanly") as failed:
            _summary(f"{methods}FAIL: TestAsset.test_example\n1 failed, 0 error(s) of 1 tests", MODULE)
        self.assertEqual(failed.exception.test["failed_methods"], ["TestAsset.test_example"])
        self.assertEqual(_summary(f"{methods}0 failed, 0 error(s) of 1 tests", MODULE)["native_methods"], 1)

    def test_upgrade_persistence_requires_equal_nonempty_snapshots(self):
        before = {"asset_count": 2, "snapshot": {"assets": [{"reference": "A"}, {"reference": "B"}]}}
        for incomplete in ({}, {"asset_count": 0, "snapshot": {"assets": []}}, {"asset_count": 2}):
            with self.subTest(before=incomplete), self.assertRaisesRegex(RuntimeFailure, "nonempty pre-upgrade data"):
                _assert_populated_snapshot(incomplete)
        _assert_populated_snapshot(before)

        after_scenarios = {
            "missing snapshot": {"asset_count": 2},
            "missing asset count": {"snapshot": before["snapshot"]},
            "deleted asset": {"asset_count": 1, "snapshot": {"assets": [{"reference": "A"}]}},
            "edited asset": {"asset_count": 2, "snapshot": {"assets": [{"reference": "A"}, {"reference": "C"}]}},
        }
        for reason, after in after_scenarios.items():
            with self.subTest(reason=reason), self.assertRaisesRegex(RuntimeFailure, "Post-upgrade data differed"):
                _compare_upgrade_snapshots(before, after)
        self.assertEqual(_compare_upgrade_snapshots(before, before)["asset_count"], 2)

    def test_unlabeled_resource_with_colliding_name_blocks_cleanup(self):
        with (
            patch("eoc.runner_runtime._probe", side_effect=[b"collision", b"", b""]),
            self.assertRaisesRegex(RuntimeBlocked, "does not own"),
        ):
            _read_owned(["docker"], "eoc7_private", "runner-owned")

    def test_foreign_ownership_blocks_cleanup_without_running_compose_down(self):
        request = {"request_id": "runner-" + "a" * 32, "request_digest": "b" * 64}
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "compose.owned").write_text(request["request_digest"])
            with patch("eoc.runner_runtime._docker", return_value=["docker"]), patch(
                "eoc.runner_runtime._read_owned", side_effect=RuntimeBlocked("foreign ownership")
            ), patch("eoc.runner_runtime._probe") as probe:
                evidence = cleanup(directory, request, {"namespace": "c" * 32})
            self.assertEqual(evidence["status"], "BLOCKED")
            probe.assert_not_called()

    def test_process_timeout_is_reported_and_disposable_secret_is_redacted(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            steps = []
            with self.assertRaisesRegex(RuntimeFailure, "status 124"):
                _step(folder, steps, "secret-fixture", "bounded-operation",
                      [sys.executable, "-u", "-c", "import time; print('secret-fixture'); time.sleep(30)"], timeout=0.5)
            self.assertEqual(steps[0]["exit_code"], 124)
            log = (folder / "bounded-operation.log").read_text()
            self.assertIn("<disposable-db-password>", log)
            self.assertNotIn("secret-fixture", log)
