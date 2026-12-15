"""Offline tests for native evidence admission. These never invoke the Codex CLI."""

import copy
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from eoc import native_validation as native
from scripts.evaluate_phase_6_1_native import check_workspace


class NativeEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        self.parent = str(uuid4())
        self.child = str(uuid4())
        self.turn = str(uuid4())
        self.role = "odoo-code-reviewer"
        self.fields = ("findings",)
        self.records = [
            {"type": "session_meta", "payload": {"id": self.child, "cwd": str(self.project),
             "agent_role": self.role, "source": {"subagent": {"thread_spawn": {
                 "parent_thread_id": self.parent, "depth": 1, "agent_path": "/root/reviewer",
                 "agent_role": self.role}}}}},
            self.event("task_started", turn_id=self.turn),
            self.event("token_count", info={"total_token_usage": {"input_tokens": 50, "output_tokens": 10}}),
            self.event("task_complete", turn_id=self.turn, duration_ms=1500,
                       last_agent_message='{"findings":["Reviewed code against AC-01."]}'),
        ]

    def event(self, type_, **payload):
        return {"type": "event_msg", "timestamp": "2026-12-15T00:00:00Z", "payload": {"type": type_, **payload}}

    def verify(self, records=None):
        return native.verify_child_events(self.records if records is None else records, workspace=self.project,
                                          parent=self.parent, role=self.role, fields=self.fields)

    def test_actual_child_result_requires_host_identity_and_tokens(self):
        observed, artifact = self.verify()
        self.assertEqual(observed["status"], "EXECUTED")
        self.assertEqual(observed["child_thread_id"], self.child)
        self.assertEqual(observed["platform_token_usage"], {"input_tokens": 50, "output_tokens": 10})
        self.assertEqual(artifact, {"findings": ["Reviewed code against AC-01."]})

    def test_claims_without_a_real_matching_child_remain_blocked(self):
        for change in ("parent", "workspace", "role", "turn", "usage", "meta"):
            records = copy.deepcopy(self.records)
            payload = records[0]["payload"]
            if change == "parent":
                payload["source"]["subagent"]["thread_spawn"]["parent_thread_id"] = str(uuid4())
            elif change == "workspace":
                payload["cwd"] = "/some/other/workspace"
            elif change == "role":
                payload["agent_role"] = "odoo-backend-developer"
            elif change == "turn":
                records[3]["payload"]["turn_id"] = str(uuid4())
            elif change == "usage":
                records.pop(2)
            else:
                records[0]["type"] = "agent_message"
            with self.subTest(change=change):
                self.assertEqual(self.verify(records), (native.NO_RUN, None))

    def test_later_turn_cannot_borrow_an_earlier_turns_tokens(self):
        records = self.records[:-1]
        later_turn = str(uuid4())
        records += [self.event("task_started", turn_id=later_turn),
                    self.event("task_complete", turn_id=later_turn, last_agent_message='{"findings":["invented"]}')]
        self.assertEqual(self.verify(records), (native.NO_RUN, None))

    def test_executed_child_with_invalid_output_cannot_supply_an_artifact(self):
        for value in ('{"findings":["pass"],"approval":["approved"]}', '{"findings":["first"],"findings":["last"]}',
                      '{"findings":[]}', '{"findings":[{"claim":"pass"}]}', "The review succeeded."):
            self.records[3]["payload"]["last_agent_message"] = value
            with self.subTest(value=value):
                result, artifact = self.verify()
                self.assertEqual(result["status"], "EXECUTED")
                self.assertEqual(result["artifact_status"], "INVALID")
                self.assertIsNone(artifact)

    def test_coordinator_execution_alone_is_not_child_evidence(self):
        parent = native.coordinator_evidence([
            {"type": "thread.started", "thread_id": self.parent},
            {"type": "turn.completed", "usage": {"input_tokens": 7, "output_tokens": 2, "nonpublic": 9}},
        ])
        self.assertTrue(parent["hosted_turn_completed"])
        self.assertEqual(parent["usage"], {"input_tokens": 7, "output_tokens": 2})
        self.assertEqual(self.verify([]), (native.NO_RUN, None))

    def test_review_labels_distinguish_different_and_shared_sessions(self):
        review, _ = self.verify()
        developer = {"status": "EXECUTED", "role": "odoo-backend-developer", "child_thread_id": str(uuid4())}
        self.assertEqual(native.classify_review(review, developer), "SEPARATE_NATIVE_REVIEW_SESSION")
        self.assertEqual(native.classify_review(review, {**developer, "child_thread_id": self.child}), "SAME_SESSION")
        self.assertEqual(native.classify_review(review, {}), "NATIVE_REVIEW_OF_EXTERNALLY_AUTHORED_FIXTURE")
        self.assertEqual(native.classify_review({"status": "BLOCKED"}, developer), "NOT_VERIFIED")

    def test_index_selection_stays_inside_the_explicit_workspace_and_host_sessions(self):
        host = self.project / "host"
        sessions = host / "sessions"
        sessions.mkdir(parents=True)
        allowed = sessions / f"rollout-{self.child}.jsonl"
        allowed.write_text(json.dumps(self.records[0]), encoding="utf-8")
        outside_id = str(uuid4())
        outside = host / f"rollout-{outside_id}.jsonl"
        outside.touch()
        other_id = str(uuid4())
        other = sessions / f"rollout-{other_id}.jsonl"
        other.touch()
        with closing(sqlite3.connect(host / "state_5.sqlite")) as storage, storage:
            storage.execute("CREATE TABLE threads(id, rollout_path, cwd, agent_role)")
            storage.executemany("INSERT INTO threads VALUES(?,?,?,?)", (
                (self.child, str(allowed), str(self.project), self.role),
                (outside_id, str(outside), str(self.project), self.role),
                (other_id, str(other), "/other/project", self.role),
            ))
        self.assertEqual(native.workspace_rollouts(host, self.project), [allowed])

    def test_only_private_standalone_temporary_git_workspaces_pass(self):
        with self.assertRaises(ValueError):
            check_workspace(self.project)
        (self.project / ".git").mkdir()
        self.assertEqual(check_workspace(self.project), self.project)
        os.chmod(self.project, 0o755)
        with self.assertRaises(ValueError):
            check_workspace(self.project)
