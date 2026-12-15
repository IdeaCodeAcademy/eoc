"""Offline regression cases for coordinator timeout recovery in an isolated ledger."""

import json
import sqlite3
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from eoc.native_recovery import (
    ATTEMPT,
    RECEIPT,
    record_native_observation,
    recover_native_result,
    reserve_native_attempt,
)
from eoc.native_validation import sha256, workspace_rollouts
from eoc.workflow_engine import _identity
from eoc.workflow_store import WorkflowStore, digest, verify_artifact
from scripts import evaluate_phase_6_1_native as runner

STAGE = {"id": "research", "agent": "odoo-source-researcher", "type": "agent", "depends_on": [],
         "required_outputs": ["findings"]}
PATH = "/root/asset_research"
PROMPT = b"Run one independent source research probe for this workflow."
OUTPUT = {"findings": ["Verified the target from pinned source evidence."]}


class NativeRecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = WorkflowStore(Path(temporary.name).resolve())
        self.run = self.make_run("original-request")
        self.parent, self.child, self.turn = (str(uuid4()) for _ in range(3))
        self.attempt = self.reserve()
        self.assertEqual(self.attempt["status"], "RESERVED")
        self.start = datetime.now(UTC)
        self.end = self.start + timedelta(seconds=5)
        self.parent_events = [{"type": "thread.started", "thread_id": self.parent}]

    def make_run(self, key):
        run, created = self.store.create({
            "mode": "MANUAL", "state": "READY", "task": {"objective": "Verify a native research artifact"},
            "source_revision": "a" * 40, "tree_fingerprint": None, "permissions": {}, "files": {},
            "plan": {"stages": [STAGE]},
            "stages": {"research": {"state": "READY", "attempts": 1}},
        }, idempotency_key=key)
        self.assertTrue(created)
        self.package(run["id"])
        return run["id"]

    def package(self, run_id):
        def prepare(run, tx):
            package = tx.artifact("research", "stage-result", {
                "outputs": {"manual_package": {"identity": _identity(run, STAGE, {})}},
            }, generation="MANUAL_PACKAGE", revision=run["source_revision"])
            run["stages"]["research"].update(state="WAITING_INPUT", latest_artifact=package["id"])
            run["state"] = "WAITING_INPUT"
        self.store.transact(run_id, prepare)

    def reserve(self, run_id=None, prompt=PROMPT):
        return reserve_native_attempt(self.store, run_id or self.run, "research", prompt, PATH)

    def observe(self, *, unchanged=True, prompt_sha256=None):
        return record_native_observation(self.store, self.run, "research", self.attempt["attempt_id"],
                                         self.parent_events, prompt_sha256=prompt_sha256 or self.attempt["prompt_sha256"],
                                         exit_code=124, workspace_unchanged=unchanged, ended_at=self.end.isoformat())

    def trace(self, *, complete=True, late=False, child=None, path=PATH):
        def event(at, kind, **payload):
            return {"type": "event_msg", "timestamp": at.isoformat(), "payload": {"type": kind, **payload}}

        events = [
            {"type": "session_meta", "payload": {"id": child or self.child, "cwd": str(self.store.root),
             "agent_role": STAGE["agent"], "source": {"subagent": {"thread_spawn": {
                 "parent_thread_id": self.parent, "depth": 1, "agent_path": path,
                 "agent_role": STAGE["agent"]}}}}},
            event(self.start, "task_started", turn_id=self.turn),
            event(self.start, "token_count", info={"total_token_usage": {"input_tokens": 50, "output_tokens": 10}}),
        ]
        if complete:
            finish = self.end + timedelta(seconds=1) if late else self.start + timedelta(seconds=1)
            events.append(event(finish, "task_complete", turn_id=self.turn, duration_ms=1000,
                                last_agent_message=json.dumps(OUTPUT)))
        return events

    def recover(self, traces, *, run_id=None):
        return recover_native_result(self.store, run_id or self.run, "research", self.attempt["attempt_id"], traces)

    def test_timeout_with_completed_child_admits_hash_bound_result(self):
        self.assertEqual(self.observe()["status"], "OBSERVED")
        verdict = self.recover([self.trace()])
        self.assertEqual(verdict["status"], "ADMITTED")
        self.assertFalse(verdict["late_completion"])
        self.assertEqual(self.store.snapshot(self.run)["state"], "COMPLETED")
        rows = {row["id"]: row for row in self.store.artifacts(self.run, "research")}
        result, receipt = rows[verdict["artifact_id"]], rows[verdict["receipt_id"]]
        self.assertTrue(verify_artifact(result, project_id=self.store.project_id, run_id=self.run, stage_id="research"))
        self.assertEqual(receipt["content"]["result_artifact_sha256"], result["hash"])
        self.assertEqual(receipt["content"]["native_output_sha256"], digest(result["content"]["outputs"]))
        self.assertEqual(receipt["content"]["proof"]["raw_output_sha256"], sha256(json.dumps(OUTPUT).encode()))

    def test_timeout_with_running_child_keeps_same_dispatch_pending(self):
        self.observe()
        self.assertEqual(self.recover([self.trace(complete=False)])["status"], "AWAITING_CHILD")
        self.assertEqual(self.reserve()["status"], "ALREADY_RESERVED")
        self.assertEqual(self.reserve(prompt=b"Try a different coordinator prompt")["status"], "CONFLICTING_RESERVATION")
        self.assertEqual(self.store.snapshot(self.run)["stages"]["research"]["state"], "WAITING_INPUT")
        self.assertEqual(sum(row["kind"] == ATTEMPT for row in self.store.artifacts(self.run)), 1)

    def test_missing_or_wrong_child_proof_remains_unverified(self):
        self.observe()
        self.assertEqual(self.recover([])["status"], "UNVERIFIED")
        self.assertEqual(self.recover([self.trace(path="/root/wrong_operation")])["status"], "UNVERIFIED")
        self.assertEqual(self.store.snapshot(self.run)["state"], "WAITING_INPUT")

    def test_duplicate_child_output_cannot_commit_twice(self):
        self.observe()
        duplicate_event = self.trace()
        self.assertEqual(self.recover([duplicate_event + [duplicate_event[-1]]])["status"], "AMBIGUOUS")
        self.assertEqual(self.recover([self.trace(), self.trace(child=str(uuid4()))])["status"], "AMBIGUOUS")
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda _: self.recover([self.trace()])["status"], range(2)))
        self.assertCountEqual(statuses, ["ADMITTED", "DUPLICATE"])
        self.assertEqual(sum(row["kind"] == RECEIPT for row in self.store.artifacts(self.run)), 1)

    def test_late_child_completion_is_admitted_and_audited_if_current(self):
        self.observe()
        self.assertEqual(self.recover([self.trace(complete=False)])["status"], "AWAITING_CHILD")
        self.assertTrue(self.recover([self.trace(late=True)])["late_completion"])
        events = [event for event in self.store.history(self.run) if event["kind"] == "native_recovery_decision"]
        self.assertEqual([event["details"]["status"] for event in events], ["AWAITING_CHILD", "ADMITTED"])

    def test_reminted_stage_package_rejects_late_stale_result(self):
        self.observe()
        self.package(self.run)
        self.assertEqual(self.recover([self.trace(late=True)])["status"], "STALE")
        self.assertEqual(self.store.snapshot(self.run)["state"], "WAITING_INPUT")
        self.assertEqual(self.reserve()["status"], "RESERVED")

    def test_fingerprinted_stage_evidence_is_checked_before_recovery(self):
        run = self.make_run("stage-revision-request")
        proof = self.store.root / "verified-source.txt"
        proof.write_bytes(b"verified source evidence")
        self.store.transact(run, lambda row, tx: row.update(stage_revisions={"research": {
            "files": {proof.name: sha256(proof.read_bytes())},
        }}))
        self.package(run)
        self.attempt = self.reserve(run_id=run)
        self.run = run
        self.start = datetime.now(UTC)
        self.end = self.start + timedelta(seconds=5)
        self.observe()
        proof.write_bytes(b"substituted source evidence")
        self.assertEqual(self.recover([self.trace(late=True)])["status"], "STALE")

    def test_host_index_selects_only_the_observed_parent_edges(self):
        codex_home = self.store.root / "host"
        sessions = codex_home / "sessions"
        sessions.mkdir(parents=True)
        child, other_child = (str(uuid4()) for _ in range(2))
        known_path = sessions / f"rollout-{child}.jsonl"
        other_path = sessions / f"rollout-{other_child}.jsonl"
        known_path.touch()
        other_path.touch()
        with closing(sqlite3.connect(codex_home / "state_5.sqlite")) as db, db:
            db.execute("CREATE TABLE threads(id, rollout_path, cwd, agent_role)")
            db.execute("CREATE TABLE thread_spawn_edges(parent_thread_id, child_thread_id)")
            db.executemany("INSERT INTO threads VALUES (?, ?, ?, ?)", [
                (child, str(known_path), str(self.store.root), STAGE["agent"]),
                (other_child, str(other_path), str(self.store.root), STAGE["agent"]),
            ])
            db.executemany("INSERT INTO thread_spawn_edges VALUES (?, ?)", [
                (self.parent, child), (str(uuid4()), other_child),
            ])
        self.assertEqual(workspace_rollouts(codex_home, self.store.root, parent=self.parent), [known_path])
        known_path.unlink()
        with self.assertRaisesRegex(ValueError, "does not have a rollout"):
            workspace_rollouts(codex_home, self.store.root, parent=self.parent)

    def test_mismatched_workflow_or_process_input_is_rejected(self):
        other = self.make_run("other-request")
        self.assertEqual(self.observe(prompt_sha256="0" * 64)["status"], "MISMATCHED_OPERATION")
        self.assertEqual(self.observe()["status"], "OBSERVED")
        self.assertEqual(self.recover([self.trace()], run_id=other)["status"], "MISMATCHED_OPERATION")
        other_dispatch = self.reserve(run_id=other)
        self.assertNotEqual(other_dispatch["prompt_sha256"], self.attempt["prompt_sha256"])
        self.assertEqual(self.store.snapshot(other)["state"], "WAITING_INPUT")

    def test_an_unreconciled_workspace_change_blocks_child_admission(self):
        self.observe(unchanged=False)
        self.assertEqual(self.recover([self.trace()])["status"], "UNVERIFIED")
        self.assertEqual(self.observe()["status"], "CONFLICTING_OBSERVATION")
        self.assertEqual(self.store.snapshot(self.run)["state"], "WAITING_INPUT")

    def test_opt_in_runner_records_timeout_and_recovers_without_replay(self):
        run = self.make_run("script-request")
        child_path = self.store.root / "fixture-child.jsonl"

        def timeout(command, **kwargs):
            self.assertIn(run.encode(), kwargs["input"])
            self.start = datetime.now(UTC)
            child_path.write_text("\n".join(json.dumps(e) for e in self.trace()), encoding="utf-8")
            kwargs["stdout"].write((json.dumps(self.parent_events[0]) + "\n").encode())
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])

        with (patch.object(runner, "git_state", return_value={}),
              patch.object(runner, "workspace_rollouts", return_value=[child_path]),
              patch.object(runner.subprocess, "run", side_effect=timeout) as process):
            report, artifact = runner.run_role("fixture-codex", self.store.root, "research", STAGE["agent"], "Context",
                                               STAGE["required_outputs"], "Probe brief",
                                               recovery=(self.store, run, "research"))
            self.assertEqual((report["exit_code"], report["native_recovery"]["status"]), (124, "ADMITTED"))
            self.assertEqual(artifact, OUTPUT)
            self.assertEqual(runner.recover_registered_role(self.store.root, run, "research", report["native_attempt_id"])
                             ["status"], "DUPLICATE")
            process.assert_called_once()
