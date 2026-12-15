"""Behavioral tests for portable knowledge, evidence and cross-references."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eoc.knowledge import REQUIRED, KnowledgeError, load_knowledge

CHECKOUT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40
OTHER_REVISION = "b" * 40
ORM = "EOC-KB-ORM-001"
RELATED = "EOC-KB-ORM-002"
RULE_ID = "EOC-ODO-001"
SECRET_LITERAL = "gh" + "p_" + "b" * 36


class KnowledgeCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "project"
        self.registry = {
            "schema_version": 1,
            "sources": {
                "fixture": {
                    "repository": "https://example.org/odoo-fixture",
                    "revision": REVISION,
                    "version": "20.0",
                    "edition": "community",
                },
            },
            "documents": [],
            "coverage": {},
        }
        self.reference = {
            "id": "src1", "source": "fixture", "revision": REVISION,
            "path": "addons/demo/models/dummy.py", "symbol": "demo.method",
            "lines": [3, 8], "verified_on": "2026-12-14",
            "fingerprint": "sha256:" + "a" * 64, "method": "source-inspection",
        }

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def document(self, slug: str, *, body: str = "## Overview\nSynthetic ORM fixture.", **changes) -> str:
        metadata = {
            "id": ORM, "title": "Computed fields", "category": "core", "topic": "orm",
            "versions": ["20.0"], "editions": ["community"], "verification_status": "VERIFIED",
            "knowledge_type": "technical",
            "modules": ["demo"], "models": ["demo.model"], "fields": ["demo.model.value"],
            "methods": ["demo.model._compute_value"],
            "related_rules": [RULE_ID], "related_knowledge": [],
            "source_references": [self.reference], "keywords": ["computed fields"],
            "aliases": ["တွက်ချက်သော field"],
            "claims": [{"id": "claim1", "text": "Synthetic claim.", "status": "VERIFIED", "sources": ["src1"]}],
            "relationships": [],
            **changes,
        }
        name = f"knowledge/{metadata['category']}/{metadata['topic']}/{slug}.md"
        self.write(name, f"---\n{json.dumps(metadata, ensure_ascii=False)}\n---\n\n{body}\n")
        self.registry["documents"].append(name)
        record = self.registry["coverage"].setdefault(f"{metadata['category']}/{metadata['topic']}", {
            "status": "partial", "documents": [], "reason": "Only the fixture is covered.",
        })
        if metadata["id"] not in record["documents"]:
            record["documents"].append(metadata["id"])
        return name

    def load(self):
        self.write("knowledge/registry.yaml", json.dumps(self.registry))
        with patch("eoc.knowledge.load_rules", return_value=SimpleNamespace(rules=[SimpleNamespace(id=RULE_ID)])):
            return load_knowledge(self.root)

    def test_catalog_and_schema_front_matter_contract(self) -> None:
        path = self.document("one")
        self.registry["coverage"]["core/orm"]["status"] = "covered"
        catalog = self.load()
        document = catalog.document(ORM)
        self.assertEqual(len(catalog.documents), 1)
        self.assertEqual(document.path, path)
        self.assertEqual(document.record()["aliases"], ["တွက်ချက်သော field"])
        self.assertIn("Synthetic ORM fixture", document.record(body=True)["body"])
        self.assertNotIn("body", document.record())
        self.assertEqual(catalog.coverage_report()["core/orm"]["status"], "covered")
        schema_path = CHECKOUT / "configurations/knowledge.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(set(schema["$defs"]["document"]["required"]), REQUIRED)
        self.assertEqual(set(schema["$defs"]["registry"]["required"]), set(self.registry))

    def test_freshness_change_retains_historical_revision_and_evidence_status(self) -> None:
        self.document("one")
        catalog = self.load()
        document = catalog.document(ORM)
        self.assertEqual(catalog.freshness(document), "CURRENT")
        self.assertEqual(catalog.freshness(document, {"fixture": OTHER_REVISION}), "STALE")
        self.assertEqual(document.metadata["source_references"][0]["revision"], REVISION)
        self.assertEqual(catalog.verification(document, "20.0", "community"), "VERIFIED")
        self.registry["sources"]["fixture"]["revision"] = OTHER_REVISION
        updated = self.load()
        self.assertEqual(updated.freshness(updated.document(ORM)), "STALE")
        self.assertEqual(updated.document(ORM).metadata["claims"][0]["status"], "VERIFIED")
        with self.assertRaisesRegex(ValueError, "unknown source revision"):
            catalog.freshness(document, {"missing": OTHER_REVISION})
        with self.assertRaisesRegex(ValueError, "source revision must"):
            catalog.freshness(document, {"fixture": "wrong"})

    def test_unpinned_documentation_is_verified_but_has_unknown_freshness(self) -> None:
        self.registry["sources"]["fixture"]["revision"] = None
        self.document("unpinned", source_references=[
            {"id": "src1", "source": "fixture", "url": "https://example.org/documentation/20.0/example"},
        ])
        catalog = self.load()
        document = catalog.document(ORM)
        self.assertEqual(catalog.freshness(document), "UNKNOWN")
        self.assertEqual(catalog.verification(document, "20.0", "community"), "VERIFIED")

    def test_partial_document_does_not_verify_missing_edition_or_version(self) -> None:
        self.document("partial", verification_status="PARTIALLY_VERIFIED", editions=["community", "enterprise"])
        catalog = self.load()
        document = catalog.document(ORM)
        self.assertTrue(document.applies("20.0", "enterprise"))
        self.assertFalse(document.applies("21.0", "community"))
        self.assertEqual(catalog.verification(document, "20.0", "community"), "PARTIALLY_VERIFIED")
        self.assertEqual(catalog.verification(document, "20.0", "enterprise"), "UNVERIFIED")
        self.assertEqual(catalog.verification(document, "21.0", "community"), "UNVERIFIED")

    def test_verified_document_requires_evidence_for_each_claim_and_scope(self) -> None:
        self.document("bad-claim", claims=[{
            "id": "claim1", "text": "Synthetic claim without a source.", "status": "VERIFIED", "sources": [],
        }])
        self.document("wrong-edition", id=RELATED, editions=["community", "enterprise"])
        with self.assertRaises(KnowledgeError) as failure:
            self.load()
        self.assertIn("VERIFIED claim requires at least one source reference", str(failure.exception))
        self.assertIn("no evidence for 20.0/enterprise", str(failure.exception))

    def test_invalid_status_line_range_and_dangling_sources_are_reported(self) -> None:
        self.document(
            "bad", verification_status="UNCONFIRMED",
            source_references=[{**self.reference, "lines": [8, 3]}],
            claims=[{"id": "claim1", "text": "Fixture.", "status": "UNKNOWN", "sources": ["missing"]}],
        )
        with self.assertRaises(KnowledgeError) as failure:
            self.load()
        message = str(failure.exception)
        self.assertIn("invalid document verification status", message)
        self.assertIn("invalid claim verification status", message)
        self.assertIn("ordered positive line numbers", message)
        self.assertIn("unknown local source reference", message)

    def test_duplicate_ids_and_semantic_coverage_errors(self) -> None:
        self.document("one")
        self.document("two")
        self.registry["coverage"]["deployment"] = {
            "status": "covered", "documents": [RELATED], "reason": "Fictional missing reference.",
        }
        with self.assertRaises(KnowledgeError) as failure:
            self.load()
        self.assertIn(f"duplicate knowledge ID {ORM}", str(failure.exception))
        self.assertIn(f"unknown document '{RELATED}'", str(failure.exception))
        self.assertIn("must cite a VERIFIED document", str(failure.exception))

    def test_graph_allows_bidirectional_relationships_and_exposes_typed_nodes(self) -> None:
        self.document("one", related_knowledge=[RELATED], relationships=[{"type": "depends_on", "target": RELATED}])
        self.document("two", id=RELATED, related_knowledge=[ORM])
        catalog = self.load()
        result = catalog.related(ORM)
        self.assertIn({"type": "related_to", "source": RELATED}, result["incoming"])
        self.assertIn({"type": "depends_on", "target": RELATED}, result["outgoing"])
        self.assertIn({"type": "governed_by", "target": RULE_ID}, result["outgoing"])
        self.assertIn({"type": "related_to", "target": "model:demo.model"}, result["outgoing"])
        self.assertIn({"type": "documented_by", "target": f"source:{ORM}#src1"}, result["outgoing"])

    def test_graph_rejects_cycles_and_dangling_rule_knowledge_and_symbol_targets(self) -> None:
        self.document(
            "one", related_rules=["EOC-ODO-999"], related_knowledge=["EOC-KB-ORM-999"],
            relationships=[
                {"type": "depends_on", "target": RELATED},
                {"type": "supersedes", "target": RELATED},
                {"type": "related_to", "target": "module:missing"},
            ],
        )
        self.document("two", id=RELATED, relationships=[
            {"type": "depends_on", "target": ORM}, {"type": "supersedes", "target": ORM},
        ])
        with self.assertRaises(KnowledgeError) as failure:
            self.load()
        for expected in (
            "unknown related rule", "unknown related knowledge", "module:missing", "depends_on cycle", "supersedes cycle",
        ):
            self.assertIn(expected, str(failure.exception))

    def test_portable_catalog_ignores_unlisted_input_and_blocks_credential_like_data(self) -> None:
        self.document("one")
        self.write("knowledge/private.md", SECRET_LITERAL)
        self.assertEqual(len(self.load().documents), 1)

        path = self.document("sensitive", id=RELATED, body=f"Literal fixture: {SECRET_LITERAL}")
        with self.assertRaises(KnowledgeError) as failure:
            self.load()
        self.assertIn("credential-like literal", str(failure.exception))
        self.assertNotIn(SECRET_LITERAL, str(failure.exception))

        self.registry["documents"].remove(path)
        self.registry["coverage"]["core/orm"]["documents"].remove(RELATED)
        for url in (
            "https://example.org/ref?token=sample",
            "https://user:secret@example.org/ref",
            "http://localhost/doc",
            "http://192.168.1.18/doc",
        ):
            with self.subTest(url=url):
                self.registry["sources"]["fixture"]["repository"] = url
                with self.assertRaisesRegex(KnowledgeError, "portable public HTTP"):
                    self.load()

    def test_paths_cannot_traverse_or_read_document_symlinks(self) -> None:
        path = self.document("one")
        outside = self.root.parent / "private.md"
        (self.root / path).rename(outside)
        (self.root / path).symlink_to(outside)
        with self.assertRaisesRegex(KnowledgeError, "without symlinks"):
            self.load()
        self.registry["documents"] = ["knowledge/../private.md"]
        with self.assertRaisesRegex(KnowledgeError, "invalid knowledge document path"):
            self.load()


if __name__ == "__main__":
    unittest.main()
