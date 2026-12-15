"""Atomicity, approval binding and local isolation for the Phase 6 ledger."""

import json
import shutil
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

from eoc.workflow_store import (
    WorkflowStore,
    WorkflowStoreError,
    approval_binding,
    approval_status,
    digest,
    lease_expired,
    verify_artifact,
)


class WorkflowStoreTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "project"
        self.root.mkdir()
        self.store = WorkflowStore(self.root)
        self.initial = {
            "state": "READY", "mode": "SUPERVISED", "workflow_id": "review",
            "task": {"objective": "Review an authorized fixture"},
            "plan": {"stages": [{"id": "first", "depends_on": []},
                                {"id": "gate", "depends_on": ["first"]}]},
            "stages": {"first": {"state": "READY", "attempts": 0},
                       "gate": {"state": "PENDING", "attempts": 0}},
        }

    def create(self, key=None):
        result, created = self.store.create(self.initial, idempotency_key=key)
        self.assertTrue(created)
        return result["id"]

    def binding(self, run_id, **changes):
        return approval_binding(
            self.store.project_id, run_id, "gate", "approve-review",
            **{"requirements": self.initial["task"], "plan": self.initial["plan"],
               "revision": "a" * 40, "tree_fingerprint": "b" * 64,
               "artifact_hashes": ["c" * 64], "scope": {"target": "local"}, **changes},
        )

    def claim(self, snapshot, tx, token="claim-one", expires=None):
        stage = snapshot["stages"]["first"]
        stage.update(state="RUNNING", attempts=stage["attempts"] + 1, lease={
            "token": token, "expires_at": (expires or datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
        })
        snapshot["state"] = "RUNNING"
        tx.attempt("first", token, "STARTED")

    def test_duplicate_key_returns_current_run_and_rejects_request_mismatch(self):
        run_id = self.create("ticket-01")
        snapshot, created = self.store.create(self.initial, idempotency_key="ticket-01")
        self.assertFalse(created)
        self.assertEqual(snapshot["id"], run_id)
        changed = {**self.initial, "task": {"objective": "A different fixture"}}
        with self.assertRaisesRegex(WorkflowStoreError, "different request"):
            self.store.create(changed, idempotency_key="ticket-01")
        self.assertEqual(len(self.store.history(run_id)), 1)

    def test_concurrent_claim_allows_only_one_attempt(self):
        run_id = self.create()
        barrier = Barrier(2)

        def try_claim(token):
            barrier.wait(timeout=5)

            def change(snapshot, tx):
                if snapshot["stages"]["first"]["state"] != "READY":
                    return False
                self.claim(snapshot, tx, token)
                return True

            return WorkflowStore(self.root).transact(run_id, change)

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(try_claim, "alpha")
            second = pool.submit(try_claim, "beta")
            self.assertEqual(sorted([first.result(timeout=10), second.result(timeout=10)]), [False, True])
        self.assertEqual(self.store.snapshot(run_id)["stages"]["first"]["attempts"], 1)
        self.assertEqual(len(self.store.attempts(run_id)), 1)

    def test_stage_prerequisites_and_failed_transaction_roll_back_artifact(self):
        run_id = self.create()

        def invalid(snapshot, tx):
            tx.artifact("gate", "review", {"status": "proposed"})
            snapshot["stages"]["gate"]["state"] = "WAITING_APPROVAL"

        with self.assertRaisesRegex(WorkflowStoreError, "unresolved prerequisites"):
            self.store.transact(run_id, invalid)
        self.assertEqual(self.store.artifacts(run_id), [])
        self.assertEqual(len(self.store.history(run_id)), 1)
        self.assertEqual(self.store.snapshot(run_id)["stages"]["gate"]["state"], "PENDING")

    def test_attempt_recovers_without_replay_and_audit_retains_failed_attempt(self):
        run_id = self.create()
        expired = datetime.now(UTC) - timedelta(seconds=2)
        self.store.transact(run_id, lambda current, tx: self.claim(current, tx, expires=expired))
        restarted = WorkflowStore(self.root)
        pending = restarted.snapshot(run_id)
        self.assertTrue(lease_expired(pending["stages"]["first"]["lease"]))
        self.assertEqual(pending["stages"]["first"]["state"], "RUNNING")

        def reconcile(current, tx):
            first = tx.require_claim("first", "claim-one")
            first.update(state="BLOCKED", lease=None, error_code="INTERRUPTED")
            current["state"] = "BLOCKED"
            tx.attempt("first", "claim-one", "INTERRUPTED")

        restarted.transact(run_id, reconcile, reason="Stage outcome needs reconciliation")
        self.assertEqual([record["status"] for record in restarted.attempts(run_id)], ["STARTED", "INTERRUPTED"])
        self.assertEqual(restarted.snapshot(run_id)["stages"]["first"]["attempts"], 1)
        with self.assertRaisesRegex(WorkflowStoreError, "no longer owns"):
            restarted.transact(run_id, lambda current, tx: tx.require_claim("first", "claim-one"))

    def test_event_records_transition_actor_and_evidence(self):
        run_id = self.create()
        self.store.transact(run_id, self.claim, actor="tester")

        def complete(snapshot, tx):
            first = tx.require_claim("first", "claim-one")
            artifact = tx.artifact("first", "analysis", {"finding": "Fixture declaration"})
            first.update(state="COMPLETED", lease=None, latest_artifact=artifact["id"])
            snapshot["state"] = "READY"
            tx.attempt("first", "claim-one", "COMPLETED")
            return artifact

        artifact = self.store.transact(run_id, complete, actor="tester", reason="Retain fixture analysis")
        stage_events = self.store.history(run_id, "first")
        transitions = [event for event in stage_events if event["kind"] == "stage_transition"]
        self.assertEqual([item["new_state"] for item in transitions], ["RUNNING", "COMPLETED"])
        self.assertEqual(transitions[-1]["evidence"], [artifact["id"]])
        self.assertEqual(transitions[-1]["previous_state"], "RUNNING")
        self.assertEqual(transitions[-1]["actor"], "tester")
        self.assertTrue(transitions[-1]["timestamp"].endswith("Z"))
        self.assertEqual([entry["status"] for entry in self.store.attempts(run_id)], ["STARTED", "COMPLETED"])

    def test_approval_scope_expiration_revocation_and_manual_actor(self):
        run_id = self.create()
        binding = self.binding(run_id)
        now = datetime.now(UTC)
        expires = now + timedelta(minutes=1)
        with self.assertRaisesRegex(WorkflowStoreError, "human actor"):
            self.store.transact(run_id, lambda snap, tx: tx.approval("gate", "approve", binding, actor="agent:planner"))
        approved = self.store.transact(run_id, lambda snap, tx: tx.approval(
            "gate", "approve", binding, actor="local reviewer", expires_at=expires,
        ))
        self.assertEqual(approved["identity"], "LOCAL_LABEL_UNAUTHENTICATED")
        records = self.store.approvals(run_id)
        self.assertEqual(approval_status(records, binding, now=now), "APPROVED")
        self.assertEqual(approval_status(records, binding, now=expires), "EXPIRED")
        self.assertEqual(approval_status(records, self.binding(run_id, revision="d" * 40)), "STALE")
        self.assertEqual(approval_status(records, self.binding(run_id, artifact_hashes=["e" * 64])), "STALE")
        self.assertEqual(approval_status(records, self.binding(run_id, requirements={"objective": "Changed"})), "STALE")
        self.assertEqual(approval_status(records, self.binding(run_id, scope={"target": "test"})), "STALE")
        records[0]["actor"] = "overwritten local label"
        self.assertEqual(approval_status(records, binding), "STALE")
        self.store.transact(run_id, lambda snap, tx: tx.approval("gate", "revoke", binding, actor="local reviewer"))
        self.assertEqual(approval_status(self.store.approvals(run_id), binding), "REVOKED")

    def test_binding_requires_full_scope_and_matching_run(self):
        run_id = self.create()
        original = self.binding(run_id)
        incomplete = {key: value for key, value in original.items() if key not in {"plan_hash", "digest"}}
        incomplete["digest"] = digest(incomplete)
        with self.assertRaisesRegex(WorkflowStoreError, "does not match"):
            self.store.transact(run_id, lambda snap, tx: tx.approval("gate", "approve", incomplete, actor="reviewer"))
        wrong = self.binding("different-run")
        with self.assertRaisesRegex(WorkflowStoreError, "does not match"):
            self.store.transact(run_id, lambda snap, tx: tx.approval("gate", "approve", wrong, actor="reviewer"))

    def test_artifact_integrity_and_portable_redaction(self):
        run_id = self.create()
        content = {"password": "sample-value-never-store", "path": "/Users/fictional/project/customer.txt",
                   "safe": "addons/demo/models/demo.py"}
        artifact = self.store.transact(run_id, lambda snap, tx: tx.artifact("first", "fixture", content))
        self.assertNotIn("sample-value-never-store", json.dumps(artifact))
        self.assertNotIn("/Users/fictional", json.dumps(artifact))
        self.assertTrue(artifact["redacted"])
        self.assertEqual(artifact["content"]["safe"], content["safe"])
        self.assertTrue(verify_artifact(artifact, project_id=self.store.project_id, run_id=run_id, stage_id="first"))
        self.assertFalse(verify_artifact(artifact, project_id="different-project"))
        artifact["content"]["safe"] = "modified"
        self.assertFalse(verify_artifact(artifact, project_id=self.store.project_id))
        with sqlite3.connect(self.store.path) as direct:
            direct.execute("UPDATE artifacts SET payload = ?", (json.dumps(artifact),))
        with self.assertRaisesRegex(WorkflowStoreError, "integrity verification"):
            self.store.artifacts(run_id)

    def test_project_scoping_rejects_copied_db_and_symlink(self):
        run_id = self.create()
        other = self.root.parent / "other"
        other.mkdir()
        isolated = WorkflowStore(other)
        with self.assertRaisesRegex(WorkflowStoreError, "no workflow state"):
            isolated.snapshot(run_id)
        self.assertFalse(isolated.path.parent.exists())
        isolated.path.parent.mkdir()
        shutil.copy2(self.store.path, isolated.path)
        with self.assertRaisesRegex(WorkflowStoreError, "different project"):
            isolated.snapshot(run_id)
        isolated.path.unlink()
        isolated.path.symlink_to(self.store.path)
        with self.assertRaisesRegex(WorkflowStoreError, "unsafe workflow state file"):
            isolated.snapshot(run_id)

    def test_task_amendment_explicitly_preserves_history(self):
        run_id = self.create()

        def mutate(snapshot, tx):
            snapshot["task"] = {"objective": "Amend review scope"}

        with self.assertRaisesRegex(WorkflowStoreError, "explicit amendment"):
            self.store.transact(run_id, mutate)
        self.store.transact(run_id, mutate, reason="Human changed requirement", allow_amend=True)
        self.assertEqual(self.store.snapshot(run_id)["task"]["objective"], "Amend review scope")
        self.assertEqual(self.store.history(run_id)[-1]["kind"], "workflow_amended")


if __name__ == "__main__":
    unittest.main()
