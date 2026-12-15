"""Validate admission and rework using the actual workflow and quality ledgers."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from eoc.phase7_workflow import REPORT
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


class WorkflowQualityTests(unittest.TestCase):
    def prepare(self, profile, rework=False):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        shutil.copytree(SAMPLE / "workflows", self.project / "workflows")
        shutil.copyfile(SAMPLE / "workflows.local.yaml", self.project / "workflows.local.yaml")
        addon = self.project / "validation_demo"
        addon.mkdir()
        self.code = addon / "__init__.py"
        self.code.write_text("")
        (addon / "__manifest__.py").write_text(
            "{'name': 'Validation Demo', 'version': '20.0.1.0.0', 'license': 'LGPL-3', 'depends': ['base']}"
        )
        self.catalog = load_workflow_catalog(ROOT, project=self.project, extension_config="workflows.local.yaml")
        self.store = WorkflowStore(self.project)
        task = normalize_task(json.loads((SAMPLE / "task.json").read_text()))
        quality = {"profile": profile, "module": "validation_demo", "stage": "review",
                   "rework_target": "development" if rework else None}
        run, _ = start_workflow(self.catalog, self.store, task, workflow="asset-evaluation-native-asset-register",
                                mode="MANUAL", permissions={"quality": quality})
        self.run = run["id"]
        for stage in ("analysis", "research", "design"):
            self.resume()
            self.admit(stage)
        self.resume()
        decide_approval(self.store, self.run, "approve-design", "APPROVE")
        self.resume()
        self.admit("development")
        self.resume()

    def resume(self):
        return resume_workflow(ROOT, self.store, self.catalog, self.run)

    def admit(self, stage, package=None):
        package = package or export_stage_package(self.store, self.run, stage)
        return import_stage_result(self.store, self.run, stage, {
            **package["identity"], "schema_version": 1,
            "outputs": {key: ["Deterministic workflow regression fixture."] for key in package["output_contract"]},
            "evidence": [],
        })

    def quality_reports(self):
        return [row["content"] for row in self.store.artifacts(self.run, "review") if row["kind"] == REPORT]

    def test_change_requests_rework_and_corrected_result_revalidates(self):
        self.prepare("FAST", rework=True)
        approvals = self.store.approvals(self.run)
        original_package = export_stage_package(self.store, self.run, "review")
        self.code.write_text("x = (\n")
        run = self.admit("review", original_package)
        self.assertEqual(run["state"], "CHANGES_REQUESTED")
        self.assertEqual(run["rework_attempts"], 1)
        self.assertEqual(self.quality_reports()[0]["status"], "FAIL")
        self.assertTrue(any(row["gate_id"] == "QG-03" for row in self.quality_reports()[0]["findings"]))
        self.assertEqual(self.store.approvals(self.run), approvals)
        self.resume()
        self.code.write_text("x = 1\n")
        self.admit("development")
        self.resume()
        with self.assertRaisesRegex(ValueError, "another stage, run, project, or input revision"):
            self.admit("review", original_package)
        run = self.admit("review")
        self.assertEqual(run["stages"]["review"]["state"], "COMPLETED")
        self.assertFalse(self.quality_reports()[-1]["blocking"])
        self.assertEqual(len(self.quality_reports()), 2)

    def test_claimed_success_cannot_satisfy_missing_strict_evidence(self):
        self.prepare("STRICT")
        initial = export_stage_package(self.store, self.run, "review")
        run = self.admit("review")
        self.assertEqual(run["stages"]["review"]["state"], "WAITING_INPUT")
        self.assertEqual(run["stages"]["qa"]["state"], "PLANNED")
        self.assertEqual(export_stage_package(self.store, self.run, "review")["identity"], initial["identity"])
        self.assertEqual(self.quality_reports()[-1]["status"], "BLOCKED")
        self.assertTrue(any(row["gate_id"] in {"QG-10", "QG-11"} for row in self.quality_reports()[-1]["findings"]))


if __name__ == "__main__":
    unittest.main()
