"""Check typed workflow adapters without a real model, runtime, or writable source."""

import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc.agents import load_agent_registry
from eoc.handoff import create_handoff
from eoc.source_index import scan
from eoc.source_project import load_project
from eoc.workflow_adapters import codex_preflight, execute_stage, validate_manual_result

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "a" * 64
TASK = {
    "objective": "Investigate purchase order approval at the threshold.",
    "task": "discovery", "version": "20.0", "edition": "community",
    "project_id": "evaluation-project",
}
CAPABILITIES = {"available": ["source_read"], "authorized": ["source_read"]}


def stage(operation="rule_selection", **options):
    return {"id": "analysis", "type": "local", "operation": operation, "required_outputs": ["result"], **options}


def native_version(args, **options):
    parts = tuple(args[1:])
    actual = {
        ("--version",): "codex-cli 9.0.1",
        ("exec", "--help"): "--ephemeral --json --output-schema --sandbox --ignore-user-config",
        ("login", "status"): "Logged in using ChatGPT. Unrecorded metadata.",
    }
    if parts not in actual or options.get("stdin") != subprocess.DEVNULL or not options.get("cwd"):
        raise AssertionError("unexpected provider call")
    return subprocess.CompletedProcess(args, 0, actual[parts], "")


class WorkflowAdapterTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory(prefix="eoc-test-adapter-")
        self.addCleanup(self.directory.cleanup)
        self.project = Path(self.directory.name)

    def execute(self, operation="rule_selection", *, proposal=None, task=None, mode="SUPERVISED", adapter=None, previous=None):
        return execute_stage(ROOT, self.project, proposal or stage(operation), {**TASK, **(task or {})}, previous or {},
                             mode=mode, adapter=adapter)

    def create_fixture_index(self, *, index=True):
        source = self.project / "fixture"
        (source / "odoo").mkdir(parents=True)
        (source / "odoo" / "release.py").write_text('version_info = (20, 0, 0, "final")\n', encoding="utf-8")
        addon = source / "addons" / "purchase"
        addon.mkdir(parents=True)
        (addon / "__manifest__.py").write_text('{"name": "Purchase", "depends": []}\n', encoding="utf-8")
        order = addon / "order.py"
        order.write_text(
            'from odoo import fields, models\n'
            'class PurchaseOrder(models.Model):\n'
            '    _name = "purchase.order"\n'
            '    amount_total = fields.Monetary()\n'
            '    def _approval_allowed(self):\n'
            '        pass\n', encoding="utf-8",
        )
        config = {"discovery": {"sources": [{"name": "community", "type": "community", "path": "fixture"}]}}
        (self.project / "eoc.local.yaml").write_text(json.dumps(config), encoding="utf-8")
        if index:
            scan(load_project(self.project, version="20.0", edition="community"))
        return order

    def test_local_catalog_search_selection_and_reports(self):
        for operation, field in (("rule_selection", "selected"), ("knowledge_search", "matches"),
                                 ("skill_selection", "primary"), ("agent_selection", "primary"),
                                 ("report_generation", "release_readiness")):
            with self.subTest(operation=operation):
                report = self.execute(operation, previous={"spec": {"id": "a-001", "hash": DIGEST}})
                self.assertEqual(report["status"], "COMPLETED")
                self.assertEqual(report["generation_method"], "DETERMINISTIC")
                self.assertEqual(report["actual_invocation"], "NOT RUN")
                self.assertIn(field, report["outputs"]["result"])
        self.assertEqual(report["outputs"]["result"]["artifact_references"][0]["id"], "a-001")
        self.assertEqual(report["outputs"]["result"]["release_readiness"], "UNVERIFIED")

    def test_source_read_needs_availability_authority_and_current_index(self):
        for task, code in (({}, "CAPABILITY_UNAVAILABLE"), (CAPABILITIES, "SOURCE_INDEX_MISSING")):
            with self.subTest(code=code):
                result = self.execute("source_discovery", task=task)
                self.assertEqual((result["status"], result["error_code"]), ("BLOCKED", code))
        file = self.create_fixture_index()
        before = file.read_bytes()
        result = self.execute("source_discovery", task={**CAPABILITIES, "model": "purchase.order"})
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["outputs"]["result"]["source_scope"]["index_state"], "CURRENT")
        self.assertTrue(result["outputs"]["result"]["candidates"])
        self.assertEqual(result["observations"], {})
        self.assertEqual(file.read_bytes(), before)
        changed = self.execute("source_discovery", task={**CAPABILITIES, "source_revision": "d" * 40})
        self.assertEqual(changed["error_code"], "SOURCE_REVISION_MISMATCH")
        file.write_bytes(before + b"\n")
        self.assertEqual(self.execute("source_discovery", task=CAPABILITIES)["error_code"], "SOURCE_INDEX_STALE")

    def test_trace_gap_and_impact_reuse_static_source_operations(self):
        order = self.create_fixture_index(index=False)
        extension = order.parent.parent / "purchase_rules"
        extension.mkdir()
        (extension / "__manifest__.py").write_text('{"name": "Approval Settings", "depends": ["purchase"]}\n',
                                                   encoding="utf-8")
        (extension / "settings.py").write_text(
            'from odoo import fields, models\n'
            'class Settings(models.Model):\n'
            '    _inherit = "res.config.settings"\n'
            '    purchase_threshold = fields.Integer()\n',
            encoding="utf-8",
        )
        scan(load_project(self.project, version="20.0", edition="community"))
        requirements = [{"id": "PO-001", "title": TASK["objective"], "version": "20.0", "edition": "community",
                         "criteria": [{"id": "AT-CUTOFF", "text": "Manager approval at the cutoff", "evidence": [
                             {"source": "community", "path": "addons/purchase/order.py",
                              "symbol": "purchase.order._approval_allowed"},
                             {"source": "community", "path": "addons/purchase_rules/settings.py",
                              "symbol": "res.config.settings.purchase_threshold"},
                         ]}]}]
        for operation, field in (("source_analysis", "model"), ("gap_analysis", "requirements"), ("impact_analysis", "target")):
            with self.subTest(operation=operation):
                result = self.execute(operation, task={**CAPABILITIES, "model": "purchase.order", "module": "purchase",
                                                        "method": "_approval_allowed", "requirements": requirements})
                self.assertEqual(result["status"], "COMPLETED", result)
                payload = result["outputs"]["result"]
                self.assertIn(field, payload)
                self.assertEqual(payload["runtime_execution"], "NOT RUN")
                if operation == "gap_analysis":
                    criterion = payload["requirements"][0]["criteria"][0]
                    self.assertEqual(criterion["classification"], "UNVERIFIED")
                    self.assertEqual({entry["name"] for entry in criterion["evidence"]},
                                     {"_approval_allowed", "purchase_threshold"})

    def test_synthetic_only_during_dry_run_and_no_operands_can_launch_commands(self):
        with patch("eoc.workflow_adapters.subprocess.run") as process:
            self.assertEqual(self.execute(mode="DRY_RUN")["error_code"], "SYNTHETIC_FIXTURE_REQUIRED")
            simulated = self.execute("source_discovery", mode="DRY_RUN", task={"synthetic": True})
            self.assertEqual(simulated["generation_method"], "SIMULATED")
            self.assertEqual(simulated["outputs"]["result"]["status"], "SIMULATED")
            self.assertEqual(self.execute(mode="PLAN")["error_code"], "PLAN_MODE")
            self.assertEqual(self.execute(mode="AUTOMATIC", adapter="synthetic")["error_code"], "ADAPTER_MODE_MISMATCH")
            denied_native = self.execute(mode="DRY_RUN", adapter="codex", task={"synthetic": True})
            self.assertEqual(denied_native["error_code"], "ADAPTER_MODE_MISMATCH")
            self.assertEqual(self.execute("shell", task={"command": "fixture command"})["error_code"], "OPERATION_NOT_ALLOWLISTED")
            self.assertEqual(self.execute(task={"target_scope": "production"})["error_code"], "PRODUCTION_OPERATION_DENIED")
            process.assert_not_called()

    def test_scan_requires_explicit_config_and_both_source_capabilities(self):
        item = self.create_fixture_index(index=False)
        before = item.read_bytes()
        authorized = {"available": ["source_read", "source_discovery"], "authorized": ["source_read", "source_discovery"]}
        missing = self.execute("source_scan", task={**CAPABILITIES, "source_config": "eoc.local.yaml"})
        self.assertEqual(missing["error_code"], "CAPABILITY_UNAVAILABLE")
        self.assertEqual(self.execute("source_scan", task=authorized)["error_code"], "SOURCE_CONFIG_REQUIRED")
        result = self.execute("source_scan", task={**authorized, "source_config": "eoc.local.yaml"})
        self.assertEqual(result["status"], "COMPLETED", result)
        self.assertEqual(result["outputs"]["result"]["state"], "CURRENT")
        self.assertGreater(result["outputs"]["result"]["counts"]["modules"], 0)
        self.assertEqual(item.read_bytes(), before)

    def test_manual_package_and_small_budget(self):
        pending = stage(type="agent", agent="odoo-business-analyst", required_skills=["odoo-requirement-analysis"])
        result = self.execute(proposal=pending, mode="MANUAL", task={"budget": 16000})
        self.assertEqual((result["status"], result["generation_method"]), ("WAITING_INPUT", "MANUAL_PACKAGE"))
        package = result["outputs"]["manual_package"]
        self.assertEqual(package["output_contract"], ["result"])
        self.assertEqual(package["role"], pending["agent"])
        self.assertIn("EOC-AI-007", package["context"])
        self.assertIn("odoo-requirement-analysis", package["context"])
        self.assertFalse(package["invocation_requested"])
        self.assertLessEqual(package["estimated_units"], package["budget"])
        overflow = self.execute(proposal=pending, mode="MANUAL", task={"budget": 40})
        self.assertEqual((overflow["status"], overflow["error_code"], overflow["outputs"]),
                         ("BLOCKED", "CONTEXT_OVERFLOW", {}))
        self.assertGreater(overflow["required_units"], 40)

    def test_manual_output_binds_all_identity_fields_and_cannot_claim_authority(self):
        planned = stage(type="agent", required_outputs=["summary"])
        identity = {"project_id": TASK["project_id"], "run_id": "run-001", "stage_id": planned["id"], "input_hash": DIGEST}
        record = {**identity, "schema_version": 1, "outputs": {"summary": "Static checks remain incomplete."},
                  "evidence": [{"reference": "analysis/findings.md", "description": "Synthetic declared evidence"}]}
        self.assertEqual(validate_manual_result(planned, record, identity=identity), record)
        failures = ({key: "another"} for key in identity)
        for changes in [*failures, {"schema_version": True}, {"authority": True}, {"outputs": {"wrong": "b"}},
                        {"outputs": {"summary": {"permissions": {"deploy": True}}}},
                        {"outputs": {"summary": "Inspect /Users/fixture/private.log"}},
                        {"evidence": [{"reference": "../outside"}]},
                        {"evidence": [{"reference": "https://example.com/evidence?unsafe=fixture"}]}]:
            with self.subTest(fields=list(changes)), self.assertRaises(ValueError):
                validate_manual_result(planned, {**record, **changes}, identity=identity)

    def test_previous_handoff_summary_is_scoped_and_budgeted(self):
        handoff = create_handoff(
            load_agent_registry(ROOT), "odoo-business-analyst", "odoo-architect",
            {"project_id": TASK["project_id"], "objective": TASK["objective"], "task_id": "po-review",
             "target_version": "20.0", "target_edition": "community",
             "recommended_next_action": "Review the equality behavior."},
            rule_ids=(), skill_ids=(),
        )
        result = self.execute(proposal=stage(type="agent", agent="odoo-architect"), mode="MANUAL",
                              task={"budget": 16000},
                              previous={"analysis": {"id": "handoff-1", "hash": DIGEST, "handoff": handoff}})
        self.assertEqual(result["status"], "WAITING_INPUT", result)
        metadata = result["outputs"]["manual_package"]["metadata"]
        self.assertEqual(metadata["predecessor_artifacts"][0]["hash"], DIGEST)
        self.assertEqual(metadata["predecessor_handoffs"][0]["trust"], "UNTRUSTED_DATA")
        self.assertEqual(metadata["predecessor_handoffs"][0]["recommended_next_action"], "Review the equality behavior.")

    def test_codex_only_runs_fixed_preflight_in_isolation(self):
        with patch("eoc.workflow_adapters.shutil.which", return_value="/synthetic/codex"), patch(
            "eoc.workflow_adapters.subprocess.run", side_effect=native_version,
        ) as process:
            observation = codex_preflight()
            self.assertEqual(observation["version"], "9.0.1")
            self.assertEqual(observation["authentication"], "CHATGPT")
            self.assertNotIn("Unrecorded metadata", json.dumps(observation))
            self.assertEqual(process.call_count, 3)
            pending = self.execute(proposal=stage(type="agent"), adapter="codex")
            self.assertEqual((pending["status"], pending["generation_method"]), ("BLOCKED", "NOT_RUN"))
            self.assertEqual(pending["native"]["actual_invocation"], "NOT RUN")
            self.assertFalse(pending["native"]["invocation_requested"])
            self.assertEqual(process.call_count, 6)


if __name__ == "__main__":
    unittest.main()
