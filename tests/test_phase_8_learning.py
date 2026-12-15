"""Phase 8 deterministic observations and continuation, using temporary local ledgers."""

import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from eoc.checkpoint import CheckpointStore, markdown
from eoc.hooks import dispatch, load_registry, make_event
from eoc.local_runner import Runner
from eoc.memory_learning import collect, resolve_evidence
from eoc.memory_store import MemoryStore
from eoc.quality import quality_hook_handlers, run_quality
from eoc.runner_contract import PINNED_COMMUNITY_REVISION
from eoc.runner_runtime import outcome
from eoc.source_index import scan
from eoc.source_project import load_project
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import (
    decide_approval,
    export_stage_package,
    import_stage_result,
    normalize_task,
    resume_workflow,
    start_workflow,
)
from eoc.workflow_store import WorkflowStore

ROOT = Path(__file__).resolve().parents[1]
TARGET = {"version": "20.0", "edition": "community"}


class Phase8LearningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.host = Path(temp.name).resolve()
        self.project = self.host / "project"
        addon = self.project / "validation_demo"
        addon.mkdir(parents=True)
        (addon / "__manifest__.py").write_text(
            "{'name': 'Validation Demo', 'version': '20.0.1.0.0', 'license': 'LGPL-3', 'depends': ['base']}"
        )
        self.file = addon / "__init__.py"
        self.file.write_text("")
        self.memory = MemoryStore(self.project, revision=PINNED_COMMUNITY_REVISION)
        self.checkpoints = CheckpointStore(self.project)
        self.store = WorkflowStore(self.project)

    def enable(self, *sources):
        self.memory.initialize()
        path = self.project / ".eoc/learning.json"
        path.write_text(json.dumps({"schema_version": 1, "sources": list(sources)}))
        path.chmod(0o600)
        return path

    def workflow(self, *, approved=False, profile=None, source_config=None, revision=None):
        stage = {"required_capabilities": [], "max_attempts": 1, "retryable_errors": [], "backoff_seconds": 0}
        definition = {
            "id": "fixture-check", "version": "1.0", "title": "Check example module",
            "purpose": "Test workflow approval and controlled evidence in a temporary project.",
            "selection": {"triggers": ["check the fixture"], "tasks": ["testing"], "agents": ["odoo-qa-engineer"]},
            "stages": [
                {**stage, "id": "approve-addon", "title": "Review exact addon", "type": "approval",
                 "action": "approve-addon", "depends_on": [], "required_outputs": []},
                {**stage, "id": "qa", "title": "Review QA evidence", "type": "agent", "agent": "odoo-qa-engineer",
                 "task": "testing", "depends_on": ["approve-addon"], "required_outputs": ["verification"]},
            ],
            "terminal_states": ["COMPLETED", "FAILED", "CANCELLED", "REJECTED"], "max_rework_attempts": 1,
        }
        (self.project / "workflows.local.yaml").write_text(json.dumps({
            "schema_version": 1, "namespace": "fixture", "workflows": ["fixture-check.yaml"]
        }))
        (self.project / "fixture-check.yaml").write_text(json.dumps(definition))
        catalog = load_workflow_catalog(ROOT, project=self.project, extension_config="workflows.local.yaml")
        task = normalize_task({"objective": "Check an isolated example module.", "task": "testing",
                               "workflow_config": "workflows.local.yaml", "source_revision": revision, **TARGET},
                              source_config=source_config)
        permissions = {"scope": "disposable", "available": ["test_execution"], "authorized": ["test_execution"]}
        if profile:
            permissions["quality"] = {"profile": profile, "stage": "qa", "module": "validation_demo"}
        run, _ = start_workflow(catalog, self.store, task, workflow="fixture-check", mode="MANUAL",
                                permissions=permissions)
        identifier = run["id"]
        resume_workflow(ROOT, self.store, catalog, identifier)
        if approved:
            decide_approval(self.store, identifier, "approve-addon", "APPROVE", reason="Isolated fixture approval")
            resume_workflow(ROOT, self.store, catalog, identifier)
        return identifier

    def admit(self, run):
        package = export_stage_package(self.store, run, "qa")
        return import_stage_result(self.store, run, "qa", {
            **package["identity"], "schema_version": 1, "evidence": [],
            "outputs": {"verification": ["Unverified assertion that every test has passed."]},
        })

    def test_quality_opt_in_dry_run_and_distinct_occurrences(self):
        self.file.write_text("x = (\n# untrusted text must never appear in memory")
        report = run_quality(self.project, persist=True, **TARGET)
        preview = collect(self.memory, quality=report["fingerprint"], dry_run=True)
        self.assertEqual(preview["count"], 1)
        self.assertFalse(self.memory.exists)
        self.enable("quality")
        self.file.write_text("y = (\n# untrusted text must never appear in memory")
        report = run_quality(self.project, persist=True, **TARGET)
        item, = self.memory.list()
        self.assertEqual((item["type"], item["status"], item["occurrences"]), ("review_finding", "CANDIDATE", 1))
        self.assertIsNone(item["approval"])
        self.assertEqual(self.memory.audit(item["id"])[0]["actor"], "collector")
        self.assertNotIn("untrusted text", json.dumps(item))
        collect(self.memory, quality=report["fingerprint"])
        self.assertEqual(self.memory.get(item["id"])["occurrences"], 1)
        self.file.write_text("z = (")
        run_quality(self.project, persist=True, **TARGET)
        self.assertEqual(self.memory.get(item["id"])["occurrences"], 2)
        self.file.write_text("z = 7")
        run_quality(self.project, persist=True, **TARGET)
        self.assertEqual(len(self.memory.list()), 1)

    def test_hook_dispatch_replay_scope_and_malformed_policy(self):
        self.file.write_text("x = (")
        config = self.enable("hook")
        registry = load_registry(ROOT)
        handlers = quality_hook_handlers(self.project)

        def event(**kwargs):
            return make_event(self.project, "after_python_edit", files=["validation_demo/__init__.py"], **TARGET,
                              **kwargs)

        config.chmod(0o644)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(dispatch(self.project, registry, event(), handlers)["status"], "FAIL")
        self.assertEqual(self.memory.list(), [])
        config.chmod(0o600)
        with redirect_stderr(io.StringIO()):
            dispatch(self.project, registry, event(mode="test"), handlers)
        # A generic integration returning a copy of an actual report has no local validator provenance.
        original = handlers["quality:QG-03"]
        dispatch(self.project, registry, event(), {"quality:QG-03": lambda *args: original(*args)})
        self.assertEqual(self.memory.list(), [])
        observed = event()
        dispatch(self.project, registry, observed, handlers)
        self.assertTrue(dispatch(self.project, registry, observed, handlers)["reused"])
        item, = self.memory.list()
        self.assertEqual(item["occurrences"], 1)
        ref = item["evidence"][0]
        self.assertEqual(ref["path"], "hook:" + observed.event_id)
        with self.assertRaises(ValueError):
            resolve_evidence(self.host, ref["path"])
        with closing(sqlite3.connect(self.project / ".eoc/hooks.sqlite3")) as db, db:
            db.execute("UPDATE events SET result=NULL WHERE id=?", (observed.event_id,))
        self.assertEqual(self.memory.get(item["id"])["freshness"], "UNKNOWN")

    def test_workflow_required_failure_then_verified_correction(self):
        self.enable("workflow")
        run = self.workflow(approved=True, profile="FAST")
        approvals = self.store.approvals(run)
        self.file.write_text("bad = (")
        self.assertEqual(self.admit(run)["stages"]["qa"]["state"], "WAITING_INPUT")
        failure, = self.memory.list()
        self.assertEqual(failure["type"], "review_finding")
        self.file.write_text("value = 3")
        self.assertEqual(self.admit(run)["stages"]["qa"]["state"], "COMPLETED")
        case, = self.memory.list(memory_type="regression_case")
        self.assertEqual(case["status"], "CANDIDATE")
        self.assertEqual(len(case["evidence"]), 2)
        self.assertEqual(case["freshness"], "CURRENT")
        self.assertNotIn("Unverified assertion", json.dumps(case))
        self.assertEqual(self.store.approvals(run), approvals)

    def test_z_claimed_success_cannot_generate_or_promote_a_fix(self):
        self.enable("workflow")
        run = self.workflow(approved=True, profile="STRICT")
        self.assertEqual(self.admit(run)["stages"]["qa"]["state"], "WAITING_INPUT")
        self.assertFalse(self.memory.list(memory_type="verified_solution"))
        self.assertFalse(self.memory.list(status="ACTIVE"))
        package = self.store.snapshot(run)["stages"]["qa"]["latest_artifact"]
        with self.assertRaises(ValueError):
            resolve_evidence(self.project, f"workflow:{run}:{package}")
        with self.assertRaises(ValueError):
            collect(self.memory, runner="invented-result")

    def test_y_controlled_runner_requires_valid_nonempty_evidence(self):
        """Exercise real ledgers with a synthetic runtime, without starting Docker."""
        self.enable("runner")
        run = self.workflow(approved=True, revision=PINNED_COMMUNITY_REVISION)
        with patch.object(Path, "home", return_value=self.host):
            runner = Runner(ROOT, self.project)
            request = runner.request(module="validation_demo", profile="standard", run_id=run, stage_id="qa")
            identifier = request["request_id"]
            runner.authorize(identifier, expected_digest=request["module_sha256"],
                             source_root=self.host, source_git=self.host)
            result = outcome("PASS")
            result["environment"].update(database="synthetic_temporary_fixture", **TARGET)
            result["checks"].update(clean_install="PASS", run_module_tests="PASS")
            result["steps"].append({"operation": "clean-install", "exit_code": 0, "log_sha256": "a" * 64})
            result["evidence"]["source_verification"] = "synthetic fixture"
            result["test_counts"]["install"] = {"native_methods": 1, "total": 1, "failures": 0, "errors": 0,
                                                "summary_observed": True, "named_methods": ["test_example"]}
            with patch("eoc.runner_runtime.execute", return_value=result):
                self.assertEqual(runner.execute(identifier)["status"], "PASS")
            row, = self.memory.list()
            self.assertEqual((row["type"], row["status"], row["freshness"]), ("regression_case", "CANDIDATE", "CURRENT"))
            self.assertNotIn("synthetic_temporary_fixture", json.dumps(row))
            self.assertEqual(row["evidence"][0]["path"], "runner:" + identifier)
            report = self.project / "review.json"
            observation = {"event": "verified_fix", "memory": {
                "type": "verified_solution", "title": "Reflect a verified module change",
                "summary": "Synthetic fix with scoped runner evidence.", "problem": "Fixture regression.",
                "resolution": "Correct the example fixture.", "regression_test": "test_example",
                "versions": ["20.0"], "editions": ["community"], "modules": ["validation_demo"],
                "evidence": [{"path": "validation_demo/__init__.py"}],
            }}
            report.write_text(json.dumps(observation))
            with self.assertRaises(ValueError):
                collect(self.memory, observation=report.name, confirmed=True)
            observation["memory"]["evidence"].append(row["evidence"][0])
            report.write_text(json.dumps(observation))
            correction, = collect(self.memory, observation=report.name, confirmed=True)["candidates"]
            self.assertEqual((correction["type"], correction["status"]), ("verified_solution", "CANDIDATE"))
            self.file.write_text("different = 1")
            self.assertEqual(self.memory.get(row["id"])["freshness"], "UNKNOWN")
            with self.assertRaises(ValueError):
                collect(self.memory, runner=identifier)

    def test_confirmed_preference_requires_operator_and_local_evidence(self):
        self.memory.initialize()
        (self.project / "note.md").write_text("Synthetic preference confirmed in an engineering review.")
        name = "observation.json"
        data = {"event": "preference", "memory": {
            "type": "developer_preference", "title": "Use short change summaries",
            "summary": "Summarize findings in review order.", "rationale": "Confirmed in a local review.",
            "versions": ["20.0"], "editions": ["community"], "evidence": [{"path": "note.md"}],
        }}
        (self.project / name).write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            collect(self.memory, observation=name)
        row, = collect(self.memory, observation=name, confirmed=True)["candidates"]
        self.assertEqual(row["status"], "CANDIDATE")
        data["memory"]["status"] = "ACTIVE"
        (self.project / name).write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            collect(self.memory, observation=name, confirmed=True)

    def test_t_checkpoint_resume_and_changed_files(self):
        run = self.workflow()
        original = self.store.snapshot(run)
        saved = self.checkpoints.save(run, changed_files=["validation_demo/__init__.py"],
                                      questions=["Does this check require a second company?"])
        self.assertEqual(saved["pending_approvals"], ["approve-addon"])
        self.assertEqual(saved["stage"], "approve-addon")
        self.assertEqual(self.checkpoints.load(), saved)
        self.assertIn(saved["questions"][0], markdown(saved))
        self.assertEqual(resolve_evidence(self.project, "checkpoint:" + saved["id"]), saved["digest"])
        result = self.checkpoints.validate(resume=True)
        self.assertEqual((result["status"], result["session_loaded"]), ("PASS", "UNKNOWN"))
        self.assertEqual(self.store.snapshot(run), original)
        self.file.write_text("new = 7")
        invalid = self.checkpoints.validate(resume=True)
        self.assertEqual(invalid["freshness"], "STALE")
        self.assertNotIn("context", invalid)
        with self.assertRaises(ValueError):
            resolve_evidence(self.project, "checkpoint:" + saved["id"])

    def test_checkpoint_requires_active_compatible_decisions(self):
        self.workflow()
        (self.project / "review.md").write_text("Scoped design review for a temporary fixture.")
        row = self.memory.add({
            "type": "architecture_decision", "title": "Keep approval per company", "summary": "Review by company.",
            "decision_id": "ADR-01", "business_context": "Each company uses its own policy.",
            "technical_context": "Approval applies to a project module.", "resolution": "Separate policies.",
            "alternatives": ["Shared policy"], "tradeoffs": "More settings.", "consequences": "Separate checks.",
            "rationale": "The thresholds differ.", "versions": ["20.0"], "editions": ["community"],
            "evidence": [{"path": "review.md"}],
        })
        with self.assertRaises(ValueError):
            self.checkpoints.save(decisions=[row["id"]])
        for action in ("review", "approve", "activate"):
            self.memory.transition(row["id"], action, actor="fixture", reason="Temporary synthetic review.")
        self.checkpoints.save(decisions=[row["id"]])
        self.assertEqual(self.checkpoints.validate()["status"], "PASS")
        self.memory.transition(row["id"], "archive", actor="fixture", reason="Synthetic decision expired.")
        self.assertNotIn("context", self.checkpoints.validate(resume=True))

    def test_x_checkpoint_does_not_grant_or_carry_approval(self):
        run = self.workflow()
        self.checkpoints.save(next_action="Record an approval when review is complete.")
        self.checkpoints.validate(resume=True)
        self.assertEqual(self.store.approvals(run), [])
        self.assertEqual(self.store.snapshot(run)["state"], "WAITING_APPROVAL")
        decide_approval(self.store, run, "approve-addon", "APPROVE", reason="Synthetic fixture decision")
        self.assertEqual(self.checkpoints.validate()["status"], "BLOCKED")
        self.checkpoints.save()
        decide_approval(self.store, run, "approve-addon", "REVOKE", reason="Synthetic fixture revocation")
        self.assertNotIn("context", self.checkpoints.validate(resume=True))

    def test_checkpoint_pinned_source_requires_current_inventory_even_after_rescan(self):
        scope = self.project / "eoc.local.yaml"
        scope.write_text(json.dumps({"discovery": {"sources": [
            {"name": "sample", "type": "custom", "path": "validation_demo"}
        ]}}))
        self.workflow(source_config=scope.name)
        scan(load_project(self.project, config=scope.name, **TARGET))
        self.checkpoints.save()
        self.assertEqual(self.checkpoints.validate()["status"], "PASS")
        self.file.write_text("changed = 19")
        self.assertNotIn("context", self.checkpoints.validate(resume=True))
        scan(load_project(self.project, config=scope.name, **TARGET))
        self.assertEqual(self.checkpoints.validate()["status"], "BLOCKED")

    def test_unresolved_revision_does_not_resume(self):
        self.workflow(revision=PINNED_COMMUNITY_REVISION)
        self.checkpoints.save()
        self.assertNotIn("context", self.checkpoints.validate(resume=True))

    def test_checkpoint_refuses_private_content_tamper_and_cross_project_copy(self):
        self.workflow()
        with self.assertRaises(ValueError):
            self.checkpoints.save(questions=["password=synthetic-test"])
        with self.assertRaises(ValueError):
            self.checkpoints.save(changed_files=["../different/secret.py"])
        self.checkpoints.save()
        other = CheckpointStore(self.host)
        other.path.parent.mkdir()
        shutil.copy(self.checkpoints.path, other.path)
        with self.assertRaises(ValueError):
            other.load()
        with closing(sqlite3.connect(self.checkpoints.path)) as db, db:
            db.execute("UPDATE checkpoints SET payload='{}'")
        with self.assertRaises(ValueError):
            self.checkpoints.load()

    def test_checkpoint_and_collection_cli(self):
        from eoc.__main__ import main

        self.workflow()

        def cli(*argv):
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main([*argv, "--project", str(self.project), "--format", "json"]), 0)
            return json.loads(output.getvalue())

        saved = cli("checkpoint", "save")
        self.assertEqual(cli("checkpoint", "show")["id"], saved["id"])
        self.assertEqual(cli("checkpoint", "validate")["status"], "PASS")
        self.assertEqual(cli("checkpoint", "resume", saved["id"])["context"]["id"], saved["id"])
        with self.assertRaises(ValueError):
            self.checkpoints.forget(saved["id"])
        self.assertEqual(cli("checkpoint", "forget", saved["id"], "--confirm")["status"], "DELETED")
        with self.assertRaises(ValueError):
            self.checkpoints.load(saved["id"])
        self.file.write_text("x = (")
        report = run_quality(self.project, persist=True, **TARGET)
        self.assertEqual(cli("memory", "collect", "--quality", report["fingerprint"], "--dry-run")["count"], 1)
