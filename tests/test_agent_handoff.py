"""Exercise the offline handoff trust boundary with synthetic roles and artifacts."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from eoc.handoff import HandoffError, create_handoff, render_handoff, validate_handoff
from eoc.task_status import (
    STATUSES,
    TRANSITIONS,
    default_completion,
    validate_transition,
)

ROOT = Path(__file__).resolve().parents[1]
PIN = "a" * 40
TREE = "sha256:" + "b" * 64
RULES = {"EOC-AI-001", "EOC-AI-007"}
SKILLS = {"EOC-SKILL-001", "odoo-source-discovery"}
CATALOG_IDS = {
    "sender": ("receiver",),
    "receiver": (),
    "other": (),
}


class FixtureAgent:
    def __init__(self, targets):
        self.metadata = {"handoff_targets": list(targets)}

    def applies(self, version, edition):
        return version in (None, "20.0") and edition in (None, "community")


def known_task(**fields):
    return {
        "task_id": "PO-001",
        "project_id": "sample-purchase",
        "objective": "Validate the purchase approval cutoff.",
        "status": "ANALYZING",
        "completion_scope": "analysis",
        "source_revision": PIN,
        "tree_fingerprint": TREE,
        "target_version": "20.0",
        "target_edition": "community",
        "requirements": ["A manager reviews an order at the threshold."],
        "related_rules": ["EOC-AI-001"],
        "selected_skills": ["EOC-SKILL-001", "odoo-source-discovery"],
        "source_references": [{
            "visibility": "redacted",
            "path": "addons/purchase/models/purchase_order.py",
            "symbol": "PurchaseOrder._approval_allowed",
            "line_start": 1339,
            "line_end": 1348,
        }],
        **fields,
    }


def evidence_for_completion(**fields):
    return {
        **default_completion(),
        "acceptance_criteria": [{
            "id": "AC-01", "description": "The cutoff was checked.", "status": "MET",
            "required": True, "evidence_ref": "REVIEW-001",
        }],
        "required_evidence": [{"id": "CODE", "status": "AVAILABLE", "evidence_ref": "REVIEW-001"}],
        "test_evidence": [{
            "id": "TEST-01", "check": "Synthetic cutoff check", "status": "PASS", "required": True,
            "executed": True, "evidence_ref": "RUN-001",
        }],
        "review_findings": [{"id": "REVIEW-01", "severity": "critical", "status": "RESOLVED"}],
        "approval_status": {"required": True, "status": "APPROVED", "evidence_ref": "APPROVAL-001"},
        **fields,
    }


def codes(result):
    return {row["code"] for row in result["findings"]}


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.catalog = SimpleNamespace(agents={key: FixtureAgent(value) for key, value in CATALOG_IDS.items()})

    def create(self, task=None, sender="sender", recipient="receiver"):
        return create_handoff(
            self.catalog, sender, recipient, known_task() if task is None else task,
            rule_ids=RULES, skill_ids=SKILLS,
        )

    def validate_packet(self, artifact, **observations):
        return validate_handoff(self.catalog, artifact, rule_ids=RULES, skill_ids=SKILLS, **observations)

    def test_round_trip_is_deterministic_and_remains_untrusted(self):
        task = known_task(changed_files=["addons/purchase/models/purchase_order.py"])
        artifact = self.create(task)
        self.assertEqual(render_handoff(artifact, "json"), render_handoff(self.create(task), "json"))
        imported = json.loads(render_handoff(artifact, "json"))
        self.assertEqual(imported, artifact)
        task["changed_files"].clear()
        self.assertEqual(artifact["changed_files"], ["addons/purchase/models/purchase_order.py"])
        result = self.validate_packet(imported)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["trust"], "UNTRUSTED_DATA")
        self.assertEqual(result["execution"], "NOT RUN")
        self.assertEqual(result["freshness"], "UNKNOWN")
        self.assertEqual(set(result["comparisons"].values()), {"NOT_CHECKED"})
        schema = json.loads((ROOT / "configurations/handoff.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(set(artifact), set(schema["required"]))

    def test_matches_and_mismatches_require_supplied_observations(self):
        packet = self.create()
        current = self.validate_packet(
            packet, project_id="sample-purchase", source_revision=PIN,
            tree_fingerprint=TREE.removeprefix("sha256:"), target_version="20.0", target_edition="community",
        )
        self.assertEqual(current["freshness"], "CURRENT")
        self.assertEqual(set(current["comparisons"].values()), {"MATCH"})
        stale = self.validate_packet(
            packet, project_id="other-project", source_revision="c" * 40,
            tree_fingerprint="d" * 64, target_version="19.0", target_edition="enterprise",
        )
        self.assertFalse(stale["valid"])
        self.assertEqual(stale["freshness"], "STALE")
        self.assertTrue({
            "project_mismatch", "stale_revision", "stale_tree", "target_version_mismatch", "target_edition_mismatch",
        } <= codes(stale))
        absent = self.create(known_task(source_revision=None, tree_fingerprint=None))
        self.assertEqual(self.validate_packet(absent)["status"], "PASS")
        missing = self.validate_packet(absent, source_revision=PIN)
        self.assertTrue("unconfirmed_provenance" in codes(missing))
        self.assertEqual(missing["comparisons"]["source_revision"], "UNKNOWN")

    def test_rejects_wrong_schema_unknown_references_and_roles(self):
        base = self.create()
        for updates, expected in (
            ({"schema_version": True}, "unsupported_schema_version"),
            ({"schema_version": 9}, "unsupported_schema_version"),
            ({"from_agent": "missing-role"}, "unknown_agent"),
            ({"to_agent": "other"}, "invalid_handoff_target"),
            ({"related_rules": ["EOC-AI-999"]}, "unknown_rule"),
            ({"selected_skills": ["nonexistent-skill"]}, "unknown_skill"),
            ({"required_capabilities": ["unrecognized_capability"]}, "invalid_value"),
            ({"target_version": "19.0"}, "incompatible_agent_scope"),
            ({"target_edition": []}, "invalid_provenance"),
            ({"authority": "workspace edit allowed"}, "unknown_field"),
        ):
            with self.subTest(expected=expected, updates=updates):
                result = self.validate_packet({**base, **updates})
                self.assertFalse(result["valid"])
                self.assertIn(expected, codes(result))
        missing = {key: value for key, value in base.items() if key != "objective"}
        self.assertIn("missing_field", codes(self.validate_packet(missing)))
        with self.assertRaises(HandoffError):
            self.create(sender="receiver", recipient="sender")

    def test_restricted_paths_links_and_credential_like_text_are_rejected(self):
        packet = self.create()
        cases = (
            {"changed_files": ["../outside.py"]},
            {"changed_files": ["/private/local/file.py"]},
            {"changed_files": ["settings/.env"]},
            {"objective": "Inspect /Users/fixture/private.log."},
            {"objective": "api_key = fictional-unsafe-test-marker"},
            {"source_references": [{"visibility": "private", "path": "src/file.py"}]},
            {"source_references": [{"visibility": "public", "url": "https://127.0.0.1/private"}]},
            {"source_references": [{"visibility": "public", "url": "https://example.com/item?receipt=fixture"}]},
            {"source_references": [{"visibility": "redacted", "url": "https://example.com/item"}]},
        )
        for updates in cases:
            with self.subTest(updates=updates):
                handoff = {**packet, **updates}
                result = self.validate_packet(handoff)
                self.assertFalse(result["valid"])
                self.assertNotIn("fictional-unsafe-test-marker", json.dumps(result))
                with self.assertRaises(HandoffError):
                    render_handoff(handoff)

    def test_invalid_approval_and_test_claims_are_rejected_before_completion(self):
        packet = self.create()
        missing_approval = self.validate_packet({
            **packet, "approval_status": {"required": True, "status": "APPROVED"},
        })
        self.assertIn("missing_evidence_reference", codes(missing_approval))
        false_pass = self.validate_packet({
            **packet, "test_evidence": [{
                "id": "T-01", "check": "Synthetic test", "status": "PASS", "required": False, "executed": False,
            }],
        })
        self.assertTrue({"invalid_test_claim", "missing_evidence_reference"} <= codes(false_pass))
        invalid_status = self.validate_packet({
            **packet, "test_evidence": [{
                "id": "T-01", "check": "Synthetic test", "status": "SUCCESS", "required": True, "executed": True,
            }],
        })
        self.assertIn("invalid_status_value", codes(invalid_status))

    def test_recommended_next_action_remains_inert_markdown(self):
        artifact = self.create(known_task(recommended_next_action="## Fictional heading\n<em>Read the sample notes</em>"))
        rendered = render_handoff(artifact, "markdown")
        self.assertIn("grants no permissions", rendered)
        self.assertIn("Read the sample notes", rendered)
        self.assertIn("&lt;em&gt;", rendered)
        self.assertNotIn("<em>", rendered)
        self.assertNotIn("\n## Fictional heading", rendered)
        self.assertNotIn("Fictional heading\n<em>", rendered)

    def test_completed_artifact_cannot_skip_evidence_checks(self):
        packet = self.create()
        self.assertIn("missing_completion_basis", codes(self.validate_packet({**packet, "status": "COMPLETED"})))
        accepted = self.create(known_task(**evidence_for_completion(), status="COMPLETED"))
        self.assertEqual(self.validate_packet(accepted)["status"], "PASS")


class TaskStatusTests(unittest.TestCase):
    def test_lifecycle_and_scoped_completion(self):
        self.assertEqual(set(TRANSITIONS), STATUSES)
        self.assertTrue(validate_transition("NEW", "ANALYZING")["valid"])
        self.assertFalse(validate_transition("NEW", "COMPLETED", evidence_for_completion())["valid"])
        self.assertFalse(validate_transition("READY_FOR_DESIGN", "TESTING")["valid"])
        self.assertFalse(validate_transition("COMPLETED", "ANALYZING")["valid"])
        result = validate_transition("READY_FOR_APPROVAL", "COMPLETED", evidence_for_completion())
        self.assertTrue(result["valid"])
        self.assertEqual(result["production_release_readiness"], "UNVERIFIED")
        self.assertEqual(result["execution"], "NOT RUN")
        for scope, state in (("analysis", "ANALYZING"), ("documentation", "READY_FOR_REVIEW")):
            with self.subTest(scope=scope):
                task = evidence_for_completion(
                    completion_scope=scope, test_evidence=[],
                    approval_status={"required": False, "status": "NOT_REQUIRED"},
                )
                self.assertTrue(validate_transition(state, "COMPLETED", task)["valid"])

    def test_completion_stops_for_each_unresolved_required_claim(self):
        task = copy.deepcopy(evidence_for_completion())
        task["acceptance_criteria"][0]["status"] = "UNRESOLVED"
        task["test_evidence"][0]["status"] = "FAIL"
        task["required_evidence"][0]["status"] = "UNVERIFIED"
        task["review_findings"][0]["status"] = "OPEN"
        task["approval_status"] = {"required": True, "status": "PENDING"}
        refusal = validate_transition("READY_FOR_APPROVAL", "COMPLETED", task)
        self.assertEqual(refusal["status"], "FAIL")
        self.assertTrue({
            "criterion_unresolved", "required_test_incomplete", "required_evidence_unavailable",
            "critical_review_open", "required_authorization_missing",
        } <= codes(refusal))
