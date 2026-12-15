import json
import tempfile
import unittest
from pathlib import Path

from eoc.workflow_adapters import LOCAL_OPERATIONS as ADAPTER_OPERATIONS
from eoc.workflow_catalog import (
    LOCAL_OPERATIONS,
    WorkflowCatalogError,
    load_workflow_catalog,
    plan_workflow,
)

ROOT = Path(__file__).resolve().parents[1]


class WorkflowCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_workflow_catalog(ROOT)

    def test_distributed_inventory_and_links_are_valid(self):
        self.assertEqual(20, len(self.catalog.commands))
        self.assertEqual(14, len(self.catalog.workflows))
        self.assertEqual(LOCAL_OPERATIONS, ADAPTER_OPERATIONS)
        for command in self.catalog.commands.values():
            if command["workflow"] is not None:
                self.assertIn(command["workflow"], self.catalog.workflows)
        for workflow, definition in self.catalog.workflows.items():
            with self.subTest(workflow=workflow):
                planned = plan_workflow(self.catalog, {"query": definition["title"]}, workflow)
                self.assertEqual("NOT RUN", planned["execution"])
                seen = set()
                for stage in planned["stages"]:
                    self.assertTrue(set(stage["depends_on"]) <= seen)
                    self.assertIn("reason", stage)
                    seen.add(stage["id"])

    def test_configuration_candidate_keeps_approval_verification_and_release_path(self):
        task = {
            "objective": "Implement purchase approval by amount",
            "operands": {"model": "purchase.order"},
            "gap_classification": "CONFIGURATION",
            "available": ["source_read"],
            "authorized": ["source_read"],
        }
        planned = plan_workflow(self.catalog, task)
        self.assertEqual("feature-development", planned["workflow"])
        self.assertEqual("PLANNED", planned["status"])
        self.assertTrue({"discover", "gap", "impact", "design-approval", "qa-plan", "release-readiness"} <= set(planned["included"]))
        omitted = {item["stage"]: item["reason"] for item in planned["excluded"]}
        self.assertIn("configuration-only", omitted["implementation"])
        self.assertIn("frontend-implementation", omitted)
        self.assertIn("review", omitted)
        self.assertEqual(planned, plan_workflow(self.catalog, task))

    def test_custom_frontend_accounting_and_documentation_take_distinct_paths(self):
        custom = plan_workflow(self.catalog, {
            "objective": "Develop an Odoo feature",
            "gap_classification": "EXTENSION",
            "conditions": {"frontend": True, "accounting": True},
        })
        self.assertTrue({"implementation", "frontend-implementation", "accounting-impact", "review"} <= set(custom["included"]))
        documentation = plan_workflow(self.catalog, "Generate technical documentation only")
        self.assertEqual("documentation", documentation["workflow"])
        self.assertEqual(["documentation", "final-report"], documentation["included"])
        self.assertIn("source sufficiency is unverified", documentation["excluded"][0]["reason"])

    def test_workflow_override_and_invalid_planning_inputs(self):
        planned = plan_workflow(self.catalog, "Write a guide", workflow="code-review")
        self.assertEqual("code-review", planned["workflow"])
        self.assertEqual("explicit workflow selection", planned["selection"]["reason"])
        for task, expression in (
            ({"query": "Implement a feature", "conditions": {"frontend": "true"}}, "boolean"),
            ({"query": "Implement a feature", "conditions": {"unsafe": True}}, "supported"),
            ({"query": "Implement a feature", "conditions": {"configuration_only": True, "implementation_required": True}}, "cannot both"),
            ({"query": "Implement a feature", "gap_classification": "UNVERIFIED", "implementation_required": True}, "unverified"),
            ({"query": "Implement a feature", "version": "19.0"}, "incompatible"),
        ):
            with self.subTest(task=task), self.assertRaisesRegex(ValueError, expression):
                plan_workflow(self.catalog, task, "feature-development")

    def test_namespaced_extension_requires_explicit_project_and_relative_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            path = project / "sample-review.yaml"
            path.write_text(json.dumps(self._local_workflow()))
            config = project / "workflow-local.yaml"
            config.write_text(json.dumps({"schema_version": 1, "namespace": "sample", "workflows": [path.name]}))
            with self.assertRaisesRegex(WorkflowCatalogError, "explicitly authorized"):
                load_workflow_catalog(ROOT, extension_config=config.name)
            catalog = load_workflow_catalog(ROOT, project=project, extension_config=config.name)
            self.assertIn("sample-review", catalog.workflows)
            self.assertNotIn("sample-review", self.catalog.workflows)
            self.assertEqual("sample-review", plan_workflow(catalog, "Draft a synthetic note", "sample-review")["workflow"])
            with self.assertRaisesRegex(WorkflowCatalogError, "repository-relative"):
                load_workflow_catalog(ROOT, project=project, extension_config=config)
            symlink = project / "linked.yaml"
            symlink.symlink_to(path)
            config.write_text(json.dumps({"schema_version": 1, "namespace": "sample", "workflows": [symlink.name]}))
            with self.assertRaisesRegex(WorkflowCatalogError, "without symlinks"):
                load_workflow_catalog(ROOT, project=project, extension_config=config.name)

    def test_reject_invalid_graph_shell_and_dangerous_capability(self):
        invalid = (
            (lambda workflow: workflow["stages"][0].update(depends_on=["absent"]), "unknown prerequisites"),
            (lambda workflow: workflow["stages"][0].update(depends_on=["report"]), "dependency cycle"),
            (lambda workflow: workflow["stages"][0].update(operation="shell"), "deterministic operation"),
            (lambda workflow: workflow["stages"][0].update(when={"lambda x: x": True}), "boolean conditions"),
            (lambda workflow: workflow["stages"][0].update(required_capabilities=["deployment"]), "required_capabilities"),
        )
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            path = project / "sample-review.yaml"
            config = project / "workflow-local.yaml"
            config.write_text(json.dumps({"schema_version": 1, "namespace": "sample", "workflows": [path.name]}))
            for mutate, expression in invalid:
                workflow = self._local_workflow()
                mutate(workflow)
                path.write_text(json.dumps(workflow))
                with self.subTest(expression=expression), self.assertRaisesRegex(WorkflowCatalogError, expression):
                    load_workflow_catalog(ROOT, project=project, extension_config=config.name)

    def test_write_capability_requires_gate_on_the_same_branch(self):
        workflow = self._local_workflow()
        existing = workflow["stages"][0]
        del existing["operation"]
        existing.update(type="agent", agent="odoo-backend-developer", required_capabilities=["workspace_edit"])
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            path = project / "sample-review.yaml"
            config = project / "workflow-local.yaml"
            config.write_text(json.dumps({"schema_version": 1, "namespace": "sample", "workflows": [path.name]}))
            path.write_text(json.dumps(workflow))
            with self.assertRaisesRegex(WorkflowCatalogError, "upstream approval gate"):
                load_workflow_catalog(ROOT, project=project, extension_config=config.name)
            existing["depends_on"] = ["approval"]
            workflow["stages"].insert(0, {
                "id": "approval", "type": "approval", "title": "Require review", "action": "approve local edit",
                "depends_on": [], "required_outputs": [], "required_capabilities": [], "max_attempts": 1,
                "retryable_errors": [], "backoff_seconds": 0, "when": {"frontend": True},
            })
            path.write_text(json.dumps(workflow))
            with self.assertRaisesRegex(WorkflowCatalogError, "applicable to its branch"):
                load_workflow_catalog(ROOT, project=project, extension_config=config.name)
            existing["when"] = {"frontend": True}
            path.write_text(json.dumps(workflow))
            self.assertIn("sample-review", load_workflow_catalog(ROOT, project=project, extension_config=config.name).workflows)

    def _local_workflow(self):
        return {
            "id": "sample-review", "title": "Synthetic review", "version": "1.0",
            "purpose": "Generate a local evidence report.",
            "selection": {"triggers": ["review synthetic report"], "tasks": [], "agents": []},
            "stages": [{
                "id": "report", "type": "local", "operation": "report_generation", "title": "Format evidence",
                "depends_on": [], "required_outputs": ["report"], "required_capabilities": [], "max_attempts": 1,
                "retryable_errors": [], "backoff_seconds": 0,
            }], "terminal_states": ["COMPLETED", "FAILED", "CANCELLED", "REJECTED"], "max_rework_attempts": 0,
        }
