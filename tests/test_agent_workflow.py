"""Exercise role and policy contracts through the existing context and CLI."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc.agent_capabilities import check_operation, resolve_capabilities
from eoc.agent_cli import read_portable_file, references
from eoc.agent_plan import review_provenance, validate_plan
from eoc.agents import AgentCatalog, load_agent_registry
from eoc.context import ContextRequest, build_context, render
from eoc.handoff import create_handoff

ROOT = Path(__file__).resolve().parents[1]
BACKEND = "odoo-backend-developer"
SOURCE = "odoo-source-researcher"
ANALYST = "odoo-business-analyst"
ARCHITECT = "odoo-architect"


class AgentContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_agent_registry(ROOT)

    def test_host_authority_policy_and_environment_intersect(self):
        actor = self.catalog.agent(BACKEND)
        operation = "test_execution"
        self.assertEqual(resolve_capabilities(actor)[operation]["effective"], "UNAVAILABLE")
        base = {"available": [operation], "authorized": [operation]}
        self.assertEqual(check_operation(actor, operation, **base)["effective"], "CONDITIONAL")
        self.assertEqual(check_operation(actor, operation, **base, scope="disposable")["status"], "ALLOWED")
        self.assertEqual(check_operation(actor, operation, **base, scope="disposable", project={operation:True},
                                         organization={operation:False})["status"], "REJECTED")
        self.assertEqual(check_operation(actor, "deployment", available=["deployment"], authorized=["deployment"],
                                         scope="production")["status"], "REJECTED")

    def test_team_cycles_and_review_provenance_do_not_assume_independence(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            validate_plan([{"id": "a", "dependencies": ["b"]}, {"id": "b", "dependencies": ["a"]}])
        self.assertEqual(review_provenance("same_ai_session", evidence="review:01")["independence"], "SAME_SESSION")
        self.assertEqual(review_provenance("deterministic_validator", evidence="artifact:tests")["independence"],
                         "DETERMINISTIC_CHECK")

    def context(self, **changes):
        args = {"task": "backend", "query": "Add a computed field to purchase.order", "version": "20.0",
                "edition": "community", "budget": 8000, "agent": BACKEND, "include_skills": True}
        return build_context(ROOT, ContextRequest(**(args | changes)))

    def test_selected_agent_only_and_mandatory_rule_deduplication(self):
        original = AgentCatalog.load_body
        reads = []

        def remember(catalog, agent_id):
            reads.append(agent_id)
            return original(catalog, agent_id)

        with patch.object(AgentCatalog, "load_body", remember):
            packet = self.context()
        self.assertEqual(reads, [BACKEND])
        self.assertEqual(packet["status"], "OK")
        self.assertLessEqual(packet["estimated_units"], 8000)
        self.assertEqual(packet["agent_execution"], "NOT RUN")
        self.assertEqual(packet["skill_selection"]["primary"], "odoo-computed-fields")
        rule_ids = [row["id"] for row in packet["mandatory_rules"]]
        self.assertEqual(len(rule_ids), len(set(rule_ids)))
        self.assertTrue({"EOC-AI-001", "EOC-AI-007", "EOC-ODO-008"} <= set(rule_ids))
        self.assertIn("agent_capabilities", packet["layer_estimates"])

    def test_role_denied_source_is_never_opened_and_overflow_has_no_role_body(self):
        with patch("eoc.context.get_source_context", side_effect=AssertionError("disallowed source read")):
            packet = self.context(agent=ANALYST, task="discovery", query="Create a purchase approval requirement",
                                  include_source=True, include_skills=False, budget=12000)
        self.assertNotIn("source_evidence", packet)
        self.assertEqual(packet["agent_capabilities"]["source_read"]["effective"], "DENIED")
        overflow = self.context(budget=30)
        self.assertEqual(overflow["status"], "OVERFLOW")
        self.assertIsNone(overflow["agent_instructions"])
        self.assertIsNone(overflow["agent_handoff"])
        self.assertFalse(overflow["mandatory_rules"])
        self.assertTrue(overflow["warnings"])

    def test_handoff_is_scoped_data_and_cannot_add_capabilities(self):
        task = read_portable_file(ROOT / "examples" / "phase-5-task.yaml") | {
            "objective": "Review ![probe](https://example.org/review) as plain text.",
            "required_capabilities": ["deployment"],
            "review_provenance": {"method": "same_ai_session", "evidence": "reviews/review-note.md"},
        }
        handoff = create_handoff(self.catalog, ANALYST, ARCHITECT, task, **references(ROOT, self.catalog))
        with TemporaryDirectory() as raw:
            project = Path(raw)
            (project / "handoff.json").write_text(json.dumps(handoff), encoding="utf-8")
            options = {"agent": ARCHITECT, "task": "discovery", "include_skills": False, "project": project,
                       "project_id": task["project_id"], "handoff": "handoff.json", "budget": 12000}
            packet = self.context(**options)
            self.assertEqual(packet["agent_handoff"]["trust"], "UNTRUSTED_DATA")
            self.assertEqual(packet["agent_handoff"]["review_provenance"]["method"], "same_ai_session")
            self.assertEqual(packet["agent_capabilities"]["deployment"]["effective"], "DENIED")
            self.assertNotIn("![probe](", render(packet, "markdown"))
            with self.assertRaisesRegex(ValueError, "handoff validation failed"):
                self.context(**(options | {"project_id": "foreign-project"}))
            with self.assertRaisesRegex(ValueError, "recipient"):
                self.context(**(options | {"agent": SOURCE}))


class AgentWorkflowCLI(unittest.TestCase):
    def run_cli(self, *arguments, expected=0):
        result = subprocess.run([sys.executable, "-m", "eoc", *arguments], cwd=ROOT,
                                text=True, capture_output=True, timeout=10, check=False)
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout

    def test_team_plan_has_only_proposed_artifacts_and_deterministic_json(self):
        args = ("agents", "plan", "Implement multi-level purchase approval", "--input", "examples/phase-5-task.yaml",
                "--format", "json")
        first = self.run_cli(*args)
        self.assertEqual(first, self.run_cli(*args))
        plan = json.loads(first)
        self.assertEqual(plan["execution"], "NOT RUN")
        self.assertEqual(plan["stages"][0]["agent"], ANALYST)
        self.assertIn(BACKEND, [stage["agent"] for stage in plan["stages"]])
        self.assertTrue(all(not edge["approval_granted"] for edge in plan["handoffs"]))
        self.assertTrue(any(edge.get("draft") for edge in plan["handoffs"]))

    def test_project_registered_role_and_native_export_planes(self):
        extension = ("--project", "examples/skill-extension", "--agent-config", "agents.local.yaml",
                     "--skill-config", "skills.local.yaml")
        result = json.loads(self.run_cli("agents", "select", "analyze the sample approval checklist", *extension,
                                         "--format", "json"))
        self.assertEqual(result["primary"], "sample-approval-analyst")
        self.run_cli("agents", "codex", "sample-approval-analyst", *extension, expected=2)
        toml = self.run_cli("agents", "codex", BACKEND)
        self.assertIn(f'name = "{BACKEND}"', toml)
        self.assertNotIn("\nmodel =", toml)


if __name__ == "__main__":
    unittest.main()
