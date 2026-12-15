"""Exercise Phase 4 through its CLI, portable context, and extension boundary."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.context import ContextRequest, build_context, render
from eoc.skills import SkillCatalog

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "examples" / "skill-extension"
REFERENCE = "odoo-computed-fields:references/recomputation-checks.md"


class SkillContextTests(unittest.TestCase):
    def build(self, **overrides):
        parameters = {
            "task": "backend",
            "query": "Add a computed monetary field to purchase.order",
            "version": "20.0",
            "edition": "community",
            "budget": 8000,
            "include_skills": True,
        }
        return build_context(ROOT, ContextRequest(**{**parameters, **overrides}))

    def test_default_does_not_load_skill_registry(self):
        with patch("eoc.skills.load_skill_registry", side_effect=AssertionError("unrequested skill catalog")):
            packet = self.build(include_skills=False)
        self.assertNotIn("skills", packet)
        self.assertEqual(packet["status"], "OK")

    def test_progressive_context_reads_only_the_primary_if_optional_dependencies_are_available(self):
        original = SkillCatalog.load_body
        reads = []

        def load_body(catalog, name):
            reads.append(name)
            return original(catalog, name)

        with patch.object(SkillCatalog, "load_body", load_body), patch.object(
            SkillCatalog, "load_resource", side_effect=AssertionError("unrequested resource")
        ):
            packet = self.build(profile="minimal")
        self.assertEqual(packet["status"], "OK")
        self.assertEqual(reads, ["odoo-computed-fields"])
        self.assertEqual([row["name"] for row in packet["skills"]], reads)
        self.assertLessEqual(packet["estimated_units"], 8000)
        self.assertTrue({"EOC-AI-001", "EOC-AI-007", "EOC-ODO-008"} <= {row["id"] for row in packet["mandatory_rules"]})
        self.assertIn("EOC-KB-FIELD-001", [row["id"] for row in packet["knowledge"]])
        self.assertTrue(packet["layer_estimates"]["skills"])
        self.assertFalse(packet["skill_resources"])
        self.assertEqual(packet["skill_execution"], "NOT RUN")

    def test_required_prerequisite_is_loaded_before_primary(self):
        packet = self.build(task="discovery", query="Investigate purchase approval based on amount",
                            profile="minimal", budget=12000)
        self.assertEqual([row["name"] for row in packet["skills"]],
                         ["odoo-source-discovery", "odoo-functional-analysis"])

    def test_source_anchors_pair_target_field_with_its_indexed_compute(self):
        from eoc.context import context_source_anchors
        from eoc.source_cli import _anchor_findings

        request = ContextRequest("backend", "Compute for purchase.order", "20.0", "community", 8000)
        anchors = context_source_anchors(request, [{
            "models": ["purchase.order"], "fields": ["purchase.order.amount_total", "other.model.total"],
        }])
        self.assertEqual(anchors, (("field", "purchase.order", "amount_total"),))
        fixtures = [
            {"id": "unrelated", "kind": "field", "model": "other.model", "name": "amount_total"},
            {"id": "field", "kind": "field", "model": "purchase.order", "name": "amount_total", "compute": "_amount_all"},
            {"id": "method", "kind": "method", "model": "purchase.order", "name": "_amount_all"},
        ]
        self.assertEqual([row["entity"]["id"] for row in _anchor_findings(fixtures, anchors)], ["field", "method"])

    def test_registered_resource_is_loaded_once_and_rejected_for_unrelated_skill(self):
        packet = self.build(skill_resources=(REFERENCE, REFERENCE), budget=12000)
        self.assertEqual([row["id"] for row in packet["skill_resources"]], [REFERENCE])
        self.assertTrue(packet["layer_estimates"]["skill_resources"])
        with self.assertRaisesRegex(ValueError, "SELECTED_SKILL"):
            self.build(skill_resources=("odoo-view-inheritance:references/composition-trace.md",))

    def test_overflow_preserves_warnings_and_reports_essential_skill_names(self):
        packet = self.build(budget=45)
        self.assertEqual(packet["status"], "OVERFLOW")
        self.assertGreater(packet["required_units"], 45)
        for key in ("skills", "skill_resources", "mandatory_rules", "knowledge", "rules"):
            self.assertFalse(packet[key])
        self.assertTrue(packet["warnings"])
        self.assertIn("odoo-computed-fields", " ".join(packet["missing_evidence"]))

    def test_extension_is_rendered_as_reviewable_text_with_mandatory_rules(self):
        packet = self.build(task="review", query="review sample approval checklist", budget=12000,
                            project=EXTENSION, skill_config="skills.local.yaml")
        self.assertEqual(packet["skill_selection"]["primary"], "sample-review-checklist")
        self.assertEqual(packet["skills"][0]["origin"], "untrusted_extension")
        self.assertIn("\n> # Review the sample approval checklist", render(packet, "markdown"))
        self.assertIn("EOC-AI-007", [rule["id"] for rule in packet["mandatory_rules"]])


class SkillCLITests(unittest.TestCase):
    def invoke(self, *arguments, status=0):
        result = subprocess.run(
            [sys.executable, "-m", "eoc", *arguments], cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result.stdout

    def test_export_and_selection_are_deterministic_and_metadata_only(self):
        args = ("skills", "select", "Fix an inherited form view", "--format", "json")
        first = self.invoke(*args)
        self.assertEqual(first, self.invoke(*args))
        self.assertEqual(json.loads(first)["primary"], "odoo-view-inheritance")
        export = json.loads(self.invoke("skills", "export", "--format", "json"))
        self.assertEqual(len(export["skills"]), 48)
        self.assertTrue(all("body" not in row for row in export["skills"]))

    def test_graph_validation_and_legacy_cli(self):
        graph = self.invoke("skills", "graph", "odoo-model-inheritance", "--format", "mermaid")
        self.assertTrue(graph.startswith("flowchart TD\n"))
        valid = json.loads(self.invoke("skills", "validate", "--format", "json"))
        self.assertEqual(valid, {"status": "PASS", "total": 48})
        self.assertIn("Validated 71 rules", self.invoke("rules", "validate"))
        self.assertIn("Validated 31 knowledge documents", self.invoke("knowledge", "validate"))

    def test_skill_options_are_opt_in_and_overflow_exit_is_retained(self):
        base = ("context", "build", "--task", "backend", "--query", "computed field", "--version", "20.0",
                "--edition", "community", "--format", "json")
        self.invoke(*base, "--profile", "minimal", status=2)
        overflow = json.loads(self.invoke(*base, "--include-skills", "--budget", "15", status=3))
        self.assertEqual(overflow["status"], "OVERFLOW")


if __name__ == "__main__":
    unittest.main()
