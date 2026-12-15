"""Regression coverage for bounded Phase 6.1 workflow context rendering."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.context import ContextRequest, build_context, compact_workflow_rule, render
from eoc.rules import load_catalog
from eoc.workflow_adapters import StageBlocked, _build_context
from eoc.workflow_catalog import load_workflow_catalog, plan_workflow
from eoc.workflow_engine import normalize_task
from eoc.workflow_store import digest

ROOT = Path(__file__).resolve().parents[1]
QUERY = "Add a computed monetary field to purchase.order"
ALLOWED = {"knowledge_read", "code_proposal", "test_generation"}


def units(text):
    return (len((text + "\n").encode("utf-8")) + 3) // 4


class WorkflowContextOptimizationTests(unittest.TestCase):
    def setUp(self):
        self.task = normalize_task({
            "objective": QUERY, "task": "backend", "model": "purchase.order",
            "gap_classification": "EXTENSION",
        }, budget=8000, profile="minimal")
        self.catalog = load_workflow_catalog(ROOT)
        self.plan = {stage["id"]: stage for stage in plan_workflow(
            self.catalog, self.task, "feature-development",
        )["stages"]}
        fixture = TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.project = Path(fixture.name)

    def package(self, stage, *, task=None, previous=None):
        return _build_context(ROOT, self.project, self.plan[stage], task if task is not None else self.task,
                              previous or {}, ALLOWED)

    def test_minimal_six_stage_contexts_fit_original_budget(self):
        roles = ("analyze", "design", "implementation", "review", "qa-plan", "release-readiness")
        for stage in roles:
            with self.subTest(stage=stage):
                stage_context = self.package(stage)
                self.assertEqual(stage_context["budget"], 8000)
                self.assertEqual(stage_context["estimated_units"], units(stage_context["context"]))
                self.assertLessEqual(stage_context["estimated_units"], 8000)
                self.assertEqual(stage_context["runtime_execution"], "NOT RUN")
                self.assertIn("## Stage contract", stage_context["context"])
                self.assertIn("EOC-AI-007", stage_context["context"])

    def test_mandatory_projection_preserves_normative_text_and_cautions(self):
        rule = next(rule for rule in load_catalog(ROOT).rules if rule.id == "EOC-ODO-008")
        compact, omitted = compact_workflow_rule(rule.body)
        self.assertTrue(omitted)
        for heading in ("Applicability", "Requirement", "Exceptions", "Verification procedure",
                        "Source references", "Version applicability"):
            expected = rule.body.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0].strip()
            self.assertIn(expected, compact)
        self.assertEqual(compact_workflow_rule(rule.body.replace(
            "## Compliant example", "## Compliant example\n\nNever claim a runtime pass without evidence.",
        ))[0].count("Never claim a runtime pass without evidence."), 1)
        unknown = rule.body.replace("## Requirement", "## Local policy")
        self.assertEqual(compact_workflow_rule(unknown), (unknown, ()))

    def test_canonical_records_and_direct_context_keep_full_rule(self):
        request = ContextRequest("backend", QUERY, "20.0", "community", 16000,
                                 profile="minimal", agent="odoo-backend-developer", include_skills=True)
        direct = build_context(ROOT, request)
        contract = {"stage": "implementation", "output_contract": ["patch_proposal"]}
        stage = build_context(ROOT, ContextRequest(
            "backend", QUERY, "20.0", "community", 16000, profile="minimal",
            agent="odoo-backend-developer", include_skills=True, workflow_contract=contract,
        ))
        original = {row["id"]: row["content"] for row in direct["mandatory_rules"]}
        self.assertEqual(original, {row["id"]: row["content"] for row in stage["mandatory_rules"]})
        self.assertIn("Additional canonical explanation:", render(stage, "markdown"))
        self.assertNotIn("Additional canonical explanation:", render(direct, "markdown"))
        self.assertIn("## Compliant example", render(direct, "markdown"))
        self.assertEqual(json.loads(render(stage, "json"))["workflow_contract"], contract)

    def test_criteria_and_predecessor_reference_appear_once_in_measured_contract(self):
        criterion = {"id": "AC-01", "text": "Record manager approval at the exact threshold."}
        evidence = [{"path": "addons/purchase/models/purchase_order.py", "symbol": "_approval_allowed"}]
        predecessor = {"sample": "Synthetic predecessor body, not a complete contract."}
        previous = {"design": {"id": "fixture-design", "hash": digest(predecessor), "content": predecessor}}
        task = {**self.task, "acceptance_criteria": [criterion],
                "criteria": [{"id": "AC-01", "description": criterion["text"], "required": True,
                              "evidence": evidence}]}
        package = self.package("implementation", task=task, previous=previous)
        body = package["context"]
        self.assertEqual(body.count(criterion["text"]), 1)
        contract = json.loads(body.split("## Stage contract\n", 1)[1])
        self.assertEqual(contract["criteria"][0]["evidence"], evidence)
        self.assertEqual(body.count(previous["design"]["hash"]), 1)
        self.assertNotIn(predecessor["sample"], body)
        self.assertEqual(package["metadata"]["criteria"], [
            {"id": "AC-01", "description": criterion["text"], "required": True, "evidence": evidence},
        ])
        self.assertEqual(units(body), package["estimated_units"])
        conflict = {**task, "criteria": [{"id": "AC-01", "text": "Different behavior."}]}
        with self.assertRaisesRegex(ValueError, "conflicting acceptance criterion"):
            self.package("implementation", task=conflict)
        with self.assertRaisesRegex(ValueError, "criterion metadata must be portable"):
            self.package("implementation", task={**task, "criteria": [{**criterion, "approval_granted": True}]})

    def test_genuine_overflow_returns_required_units_without_stage_text(self):
        with self.assertRaises(StageBlocked) as failure:
            self.package("design", task={**self.task, "budget": 30})
        self.assertEqual(failure.exception.code, "CONTEXT_OVERFLOW")
        self.assertGreater(failure.exception.details["required_units"], 30)
        self.assertEqual(set(failure.exception.details), {"budget", "required_units"})


if __name__ == "__main__":
    unittest.main()
