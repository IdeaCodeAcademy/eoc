"""Regression coverage for source-specific design admission and scoped re-approval."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.security_conventions import verify_security_design
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import (
    decide_approval,
    export_stage_package,
    import_stage_result,
    normalize_task,
    resume_workflow,
    revise_waiting_design,
    start_workflow,
)
from eoc.workflow_store import WorkflowStore

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/phase-6-1-asset-register"
WORKFLOW = "asset-evaluation-native-asset-register"
CURRENT = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
LEGACY = "dceed838e08cffe12ff944f9188afe8ac15a83d5"
DECLARATION = {
    "file": "security/ir.access.csv",
    "access_model": "ir.access",
    "headers": ["id", "name", "model_id", "group_id/id", "operation", "domain"],
    "model_reference": "technical-name",
    "group_reference": "qualified-xml-id",
    "operation_encoding": "ordered-crud",
    "grant_operation": "cru",
    "restriction_operation": "crud",
    "company_domain": "[('company_id', 'in', company_ids)]",
}


def design(record=DECLARATION):
    return {"module_structure": [record["file"]], "security_design": ["EOC-ACCESS " + json.dumps(record)],
            "data_model": ["Plan company-scoped state and references."],
            "dependencies": ["base"], "test_strategy": ["Run clean install and same-version upgrade checks after approval."]}


class SecurityDesignTests(unittest.TestCase):
    def test_exact_version_scope_distinguishes_verified_and_unknown(self):
        check = lambda version, edition, revision: verify_security_design(
            design(), version=version, edition=edition, revision=revision,
        )
        self.assertEqual(check("20.0", "community", CURRENT)["status"], "PASS")
        for scope in (("20.0", "enterprise", CURRENT), ("20.0", "community", "0" * 40),
                      ("21.0", "community", CURRENT)):
            with self.subTest(scope=scope):
                self.assertEqual(check(*scope)["status"], "UNVERIFIED")

    def test_legacy_convention_retained_at_verified_19_0_scope(self):
        legacy = {"file": "security/ir.model.access.csv", "access_model": "ir.model.access",
                  "headers": ["id", "name", "model_id:id", "group_id:id", "perm_read", "perm_write",
                              "perm_create", "perm_unlink"],
                  "model_reference": "xml-id", "group_reference": "xml-id", "operation_encoding": "four-booleans"}
        self.assertEqual(verify_security_design(design(legacy), version="19.0", edition="community",
                                                revision=LEGACY)["status"], "PASS")
        self.assertEqual(verify_security_design(design(legacy), version="20.0", edition="community",
                                                revision=CURRENT)["status"], "FAIL")

    def test_rejects_incorrect_schema_reference_and_domain_before_approval(self):
        for change in ({"headers": DECLARATION["headers"][:-1]}, {"group_reference": "raw-id"},
                       {"grant_operation": "ur"}, {"restriction_operation": "r"},
                       {"company_domain": "[('company_id', 'in', user.company_ids.ids)]"}):
            with self.subTest(change=change):
                report = verify_security_design(design({**DECLARATION, **change}), version="20.0",
                                                edition="community", revision=CURRENT)
                self.assertEqual(report["status"], "FAIL")
        corrected = design()
        corrected["module_structure"].append("Historical migration source uses security/ir.model.access.csv.")
        self.assertEqual(verify_security_design(corrected, version="20.0", edition="community",
                                                revision=CURRENT)["status"], "PASS")

    def test_revision_preserves_ancestors_and_requires_current_hash(self):
        with tempfile.TemporaryDirectory() as scratch:
            project = Path(scratch)
            shutil.copytree(SAMPLE / "workflows", project / "workflows")
            shutil.copyfile(SAMPLE / "workflows.local.yaml", project / "workflows.local.yaml")
            catalog = load_workflow_catalog(ROOT, project=project, extension_config="workflows.local.yaml")
            task = normalize_task(json.loads((SAMPLE / "task.json").read_text()))
            store = WorkflowStore(project)
            run, _ = start_workflow(catalog, store, task, workflow=WORKFLOW, mode="MANUAL")
            run_id = run["id"]

            def submit(stage, outputs):
                package = export_stage_package(store, run_id, stage)
                return import_stage_result(store, run_id, stage, {
                    **package["identity"], "schema_version": 1, "outputs": outputs, "evidence": [],
                })

            for stage in ("analysis", "research"):
                resume_workflow(ROOT, store, catalog, run_id)
                spec = next(spec for spec in run["plan"]["stages"] if spec["id"] == stage)
                submit(stage, {name: ["Synthetic test result."] for name in spec["required_outputs"]})
            resume_workflow(ROOT, store, catalog, run_id)
            original = design()
            original["module_structure"] = ["Proposed security/ir.model.access.csv."]
            with patch("eoc.workflow_engine.verify_security_design", return_value={"status": "UNVERIFIED"}):
                submit("design", original)
            before = resume_workflow(ROOT, store, catalog, run_id)
            prior_events = store.history(run_id)
            prior_artifacts = store.artifacts(run_id)
            old_hash = prior_artifacts[-1]["hash"]

            with self.assertRaisesRegex(ValueError, "version-specific security design rejected"):
                decide_approval(store, run_id, "approve-design", "APPROVE")
            self.assertEqual(store.approvals(run_id), [])
            evidence = project / "security-facts.json"
            evidence.write_text("pinned evidence")
            revise_waiting_design(store, catalog, run_id, "design", "approve-design", supersedes=old_hash,
                                  evidence_files=["security-facts.json"], reason="Correct the scoped access design.")
            resume_workflow(ROOT, store, catalog, run_id)
            with self.assertRaises(ValueError):
                submit("design", original)
            submit("design", design())
            after = resume_workflow(ROOT, store, catalog, run_id)
            self.assertEqual(after["state"], "WAITING_APPROVAL")
            self.assertEqual(after["stages"]["development"]["attempts"], 0)
            for stage in ("analysis", "research"):
                self.assertEqual(after["stages"][stage], before["stages"][stage])
            self.assertEqual(store.history(run_id)[:len(prior_events)], prior_events)
            self.assertEqual(store.artifacts(run_id)[:len(prior_artifacts)], prior_artifacts)
            new = store.artifacts(run_id, "design")[-1]
            self.assertEqual(new["content"]["security_validation"]["status"], "PASS")
            for pin in (None, old_hash):
                with self.assertRaisesRegex(ValueError, "exact revised design"):
                    decide_approval(store, run_id, "approve-design", "APPROVE", artifact_sha256=pin)
            evidence.write_text("changed evidence")
            with self.assertRaisesRegex(ValueError, "evidence changed"):
                decide_approval(store, run_id, "approve-design", "APPROVE", artifact_sha256=new["hash"])
            self.assertEqual(store.approvals(run_id), [])
            evidence.write_text("pinned evidence")
            approved = decide_approval(store, run_id, "approve-design", "APPROVE", artifact_sha256=new["hash"])
            self.assertEqual(approved["stages"]["approve-design"]["state"], "APPROVED")
            self.assertEqual(approved["stages"]["development"]["attempts"], 0)
