"""Exercise review rework without re-opening or silently changing a design approval."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.native_rework import (
    FINDINGS,
    queue_qa_evidence_review,
    reopen_uninvoked_package,
    request_rework,
)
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
SAMPLE = ROOT / "examples/phase-6-1-asset-register"


class NativeStageReworkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        shutil.copytree(SAMPLE / "workflows", self.project / "workflows")
        shutil.copyfile(SAMPLE / "workflows.local.yaml", self.project / "workflows.local.yaml")
        self.catalog = load_workflow_catalog(ROOT, project=self.project, extension_config="workflows.local.yaml")
        self.store = WorkflowStore(self.project)
        task = normalize_task(json.loads((SAMPLE / "task.json").read_text()))
        run, _ = start_workflow(self.catalog, self.store, task,
                                workflow="asset-evaluation-native-asset-register", mode="MANUAL")
        self.run_id = run["id"]
        for stage in ("analysis", "research", "design"):
            self.resume()
            self.admit(stage)
        self.resume()
        decide_approval(self.store, self.run_id, "approve-design", "APPROVE")
        self.resume()

    def resume(self):
        return resume_workflow(ROOT, self.store, self.catalog, self.run_id)

    def admit(self, stage, package=None):
        package = package or export_stage_package(self.store, self.run_id, stage)
        return import_stage_result(self.store, self.run_id, stage, {
            **package["identity"], "schema_version": 1,
            "outputs": {key: ["Synthetic regression fixture only."] for key in package["output_contract"]},
            "evidence": [],
        })

    def findings(self, wrong_artifact=False):
        run = self.store.snapshot(self.run_id)
        return self.store.transact(self.run_id, lambda current, tx: tx.artifact("review", FINDINGS, {
            "status": "CHANGES_REQUIRED",
            "implementation_artifact_id": "different" if wrong_artifact else run["stages"]["development"]["latest_artifact"],
            "review_package_id": run["stages"]["review"]["latest_artifact"],
        }, generation="LOCAL_OPERATOR"), actor="operator", reason="Record a synthetic finding for the test")["id"]

    def reopen(self, findings):
        return request_rework(self.store, self.run_id, "development", "review", findings,
                              reason="Fix the source-verified finding within the approved plan.")

    def test_rework_preserves_gate_and_makes_prior_input_hash_stale(self):
        old_package = export_stage_package(self.store, self.run_id, "development")
        self.admit("development")
        self.resume()
        before = self.store.snapshot(self.run_id)
        approvals = self.store.approvals(self.run_id)
        self.assertEqual(self.reopen(self.findings())["state"], "CHANGES_REQUESTED")
        after = self.resume()
        self.assertEqual(after["stages"]["approve-design"], before["stages"]["approve-design"])
        self.assertEqual(self.store.approvals(self.run_id), approvals)
        self.assertNotEqual(export_stage_package(self.store, self.run_id, "development")["identity"],
                            old_package["identity"])
        with self.assertRaisesRegex(ValueError, "another stage, run, project, or input revision"):
            self.admit("development", old_package)

    def test_only_current_findings_can_open_rework(self):
        self.admit("development")
        self.resume()
        with self.assertRaisesRegex(ValueError, "current implementation"):
            self.reopen(self.findings(wrong_artifact=True))
        self.assertEqual(self.store.snapshot(self.run_id)["rework_attempts"], 0)

    def test_a_fourth_rework_is_blocked(self):
        for attempt in range(4):
            self.admit("development")
            self.resume()
            result = self.reopen(self.findings())
            if attempt < 3:
                self.assertEqual(result["state"], "CHANGES_REQUESTED")
                self.resume()
            else:
                self.assertEqual(result["rework_attempts"], 3)
                self.assertEqual(result["stages"]["review"]["error_code"], "REWORK_EXHAUSTED")

    def test_reconcile_uninvoked_legacy_qa_context_once(self):
        self.admit("development")
        self.resume()
        self.admit("review")
        with patch.dict("eoc.workflow_adapters.CONTEXT_TASK_ALIASES", {}, clear=True):
            failed = self.resume()
        self.assertEqual(failed["stages"]["qa"]["error_code"], "INVALID_OPERATION_INPUT")
        artifact_id = failed["stages"]["qa"]["latest_artifact"]
        prior_rows = self.store.artifacts(self.run_id, "qa")
        failure = next(row for row in prior_rows if row["id"] == artifact_id)
        approvals = self.store.approvals(self.run_id)
        with self.assertRaises(ValueError):
            reopen_uninvoked_package(self.store, self.run_id, "qa", failure_sha256="0" * 64)
        reopen_uninvoked_package(self.store, self.run_id, "qa", failure_sha256=failure["hash"])
        ready = self.resume()
        self.assertEqual(ready["stages"]["qa"]["state"], "WAITING_INPUT")
        self.assertEqual(self.store.approvals(self.run_id), approvals)
        self.assertIn("task: review", export_stage_package(self.store, self.run_id, "qa")["context"])
        self.assertEqual(self.store.artifacts(self.run_id, "qa")[:len(prior_rows)], prior_rows)
        with self.assertRaises(ValueError):
            reopen_uninvoked_package(self.store, self.run_id, "qa", failure_sha256=failure["hash"])

    def test_qa_runtime_evidence_is_bound_to_the_exact_module_and_package(self):
        self.admit("development")
        self.resume()
        self.admit("review")
        self.resume()
        package = export_stage_package(self.store, self.run_id, "qa")
        module_sha = "1" * 64
        request = self.store.transact(self.run_id, lambda run, tx: tx.artifact("qa", "native-qa-execution-request", {
            "module_sha256": module_sha, "package_id": run["stages"]["qa"]["latest_artifact"],
        }, generation="LOCAL_OPERATOR"), actor="operator", reason="Synthetic request for receipt binding")
        with self.assertRaises(ValueError):
            queue_qa_evidence_review(self.store, self.run_id, "qa", request_id=request["id"],
                                     runtime_sha256="2" * 64, module_sha256="3" * 64)
        queue_qa_evidence_review(self.store, self.run_id, "qa", request_id=request["id"],
                                 runtime_sha256="2" * 64, module_sha256=module_sha)
        self.resume()
        self.assertNotEqual(export_stage_package(self.store, self.run_id, "qa")["identity"], package["identity"])
        self.assertEqual(self.store.snapshot(self.run_id)["rework_attempts"], 0)
        with self.assertRaisesRegex(ValueError, "another stage, run, project, or input revision"):
            self.admit("qa", package)
        with self.assertRaises(ValueError):
            queue_qa_evidence_review(self.store, self.run_id, "qa", request_id=request["id"],
                                     runtime_sha256="2" * 64, module_sha256=module_sha)
