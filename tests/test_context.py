"""Deterministic Phase 2 retrieval evaluations and context behavior."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.context import ContextRequest, build_context, knowledge_entry, render
from eoc.knowledge import Document, load_knowledge
from eoc.knowledge_index import search
from eoc.rules import load_catalog

ROOT = Path(__file__).resolve().parents[1]
PURCHASE = "purchase approval based on amount"
OVERRIDE = {"odoo-community": "0000000000000000000000000000000000000001"}


class Phase2EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_knowledge(ROOT)

    def test_scenarios_a_to_e_retrieve_ranked_evidence_and_rules(self):
        cases = [
            (PURCHASE, "EOC-KB-PUR-002", "EOC-FUNC-001", "purchase.order"),
            ("computed fields", "EOC-KB-FIELD-001", "EOC-ODO-008", "purchase.order"),
            ("ORM performance prefetch", "EOC-KB-CACHE-001", "EOC-PERF-001", None),
            ("XML form view inheritance", "EOC-KB-FE-001", "EOC-FE-001", "ir.ui.view"),
            ("multi-company record visibility", "EOC-KB-SEC-002", "EOC-FUNC-001", "purchase.order"),
        ]
        for query, knowledge_id, rule_id, model in cases:
            with self.subTest(query=query):
                hit = search(self.catalog, query, version="20.0", edition="community", limit=1)[0]
                self.assertEqual(hit["id"], knowledge_id)
                self.assertEqual(hit["verification_status"], "VERIFIED")
                self.assertEqual(hit["freshness"], "CURRENT")
                self.assertIn(rule_id, hit["related_rules"])
                if model:
                    self.assertIn(model, hit["models"])
                self.assertTrue(self.catalog.document(knowledge_id).metadata["limitations"])

    def test_scenarios_f_to_h_keep_edition_and_missing_source_gaps(self):
        example = {"version": "20.0", "edition": "enterprise"}
        source_gap = search(self.catalog, "Enterprise source access", **example, limit=1)[0]
        self.assertEqual(source_gap["id"], "EOC-KB-ENT-001")
        self.assertEqual(source_gap["verification_status"], "UNVERIFIED")
        self.assertEqual(source_gap["freshness"], "UNKNOWN")
        self.assertEqual(search(self.catalog, "Enterprise source access", **example, verified_only=True), [])
        self.assertEqual(search(self.catalog, "x.nonexistent.model", version="20.0"), [])
        self.assertEqual(search(self.catalog, PURCHASE, version="21.0", verified_only=True), [])
        packet = build_context(ROOT, ContextRequest("backend", PURCHASE, "21.0", "enterprise", 8000))
        self.assertFalse(packet["knowledge"])
        self.assertTrue(any("no exact" in gap for gap in packet["missing_evidence"]))
        self.assertTrue(any("authorized" in gap for gap in packet["missing_evidence"]))

    def test_scenario_i_returns_explicit_cli_overflow(self):
        result = subprocess.run(
            [sys.executable, "-m", "eoc", "context", "build", "--task", "backend", "--query",
             PURCHASE, "--version", "20.0", "--edition", "community", "--budget", "5", "--format", "json"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 3, result.stderr)
        packet = json.loads(result.stdout)
        self.assertEqual(packet["status"], "OVERFLOW")
        self.assertGreater(packet["required_units"], 5)
        self.assertFalse(packet["knowledge"])
        self.assertFalse(packet["mandatory_rules"])
        self.assertTrue(packet["warnings"])

    def test_scenario_j_detects_stale_sources_and_preserves_pinned_claims(self):
        before = self.catalog.document("EOC-KB-PUR-002")
        self.assertEqual(self.catalog.freshness(before), "CURRENT")
        self.assertEqual(self.catalog.freshness(before, OVERRIDE), "STALE")
        self.assertEqual(before.metadata["verification_status"], "VERIFIED")
        packet = build_context(
            ROOT, ContextRequest("backend", PURCHASE, "20.0", "community", 8000, overrides=OVERRIDE),
        )
        hit = next(item for item in packet["knowledge"] if item["id"] == before.id)
        self.assertEqual(hit["freshness"], "STALE")
        self.assertTrue(any("Revalidate" in item for item in hit["missing_evidence"]))
        self.assertIn(before.metadata["source_references"][0]["revision"], render(packet, "markdown"))

    def test_success_preserves_mandatory_rule_bodies_and_budget_in_each_format(self):
        source = {rule.id: rule for rule in load_catalog(ROOT).rules}
        required = {
            rule.id for rule in source.values()
            if rule.active and rule.metadata["global"] and rule.metadata["enforcement"] in {"MUST", "MUST_NOT"}
            and rule.applies("20.0", "community")
        }
        for format in ("markdown", "json", "text"):
            with self.subTest(format=format):
                request = ContextRequest("backend", PURCHASE, "20.0", "community", 8000, format)
                packet = build_context(ROOT, request)
                self.assertEqual(packet["status"], "OK")
                self.assertIn("EOC-KB-PUR-002", {item["id"] for item in packet["knowledge"]})
                self.assertTrue(required <= {rule["id"] for rule in packet["mandatory_rules"]})
                self.assertTrue(all(row["content"] == source[row["id"]].body for row in packet["mandatory_rules"]))
                output = render(packet, format)
                self.assertEqual(output, render(build_context(ROOT, request), format))
                self.assertEqual(packet["estimated_units"], (len((output + "\n").encode()) + 3) // 4)
                self.assertLessEqual(packet["estimated_units"], request.budget)

    def test_context_never_echoes_the_query_or_exports_suspected_private_material(self):
        private = "local-customer@example.invalid"
        request = ContextRequest("backend", private, "20.0", "community", 8000, "json")
        output = render(build_context(ROOT, request), "json")
        self.assertNotIn(private, output)
        purchase = ContextRequest("backend", PURCHASE, "20.0", "community", 8000, "json")
        with patch("eoc.context.knowledge_entry", return_value={"id": "EOC-KB-PUR-002", "title": private}):
            packet = build_context(ROOT, purchase)
        self.assertFalse(packet["knowledge"])
        self.assertIn("EOC-KB-PUR-002: suspected restricted data", packet["excluded"])
        self.assertNotIn(private, render(packet, "json"))

    def test_portable_context_cannot_promote_an_incompatible_claim(self):
        community = self.catalog.document("EOC-KB-PUR-002")
        metadata = {**community.metadata, "editions": ["community", "enterprise"]}
        document = Document(community.path, metadata, community.body)
        entry = knowledge_entry(
            document, {"verification_status": "UNVERIFIED", "freshness": "CURRENT"},
            self.catalog.sources, "20.0", "enterprise",
        )
        self.assertEqual(entry["verification_status"], "UNVERIFIED")
        self.assertTrue(all(claim["status"] != "VERIFIED" for claim in entry["claims"]))
        self.assertFalse(entry["references"])
        self.assertTrue(any("requested version and edition" in item for item in entry["missing_evidence"]))


if __name__ == "__main__":
    unittest.main()
