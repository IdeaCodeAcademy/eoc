"""Behavioral tests for the offline EOC rules catalog and selector."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from eoc.rules import SECTIONS, CatalogError, load_catalog
from eoc.selection import Criteria, path_matches, select

CHECKOUT = Path(__file__).resolve().parent.parent
FIRST = "EOC-ODO-001"
SECOND = "EOC-SEC-001"


class RuleCatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "checkout"
        self.registry = {
            "schema_version": 1,
            "categories": ["odoo", "security", "frontend"],
            "tasks": {"backend": ["odoo"], "frontend": ["frontend"]},
            "rules": [],
            "exceptions": [],
        }

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def rule(self, slug: str, *, body: str | None = None, **changes) -> str:
        metadata = {
            "id": FIRST,
            "title": "Test a computed field",
            "category": "odoo",
            "severity": "high",
            "enforcement": "SHOULD",
            "versions": ["20.0"],
            "editions": ["community", "enterprise"],
            "verification": "manual",
            "status": "active",
            "authority": "eoc",
            "evidence": "UNVERIFIED",
            "layer": "odoo",
            "global": False,
            "sources": [],
            "related": [],
            **changes,
        }
        if body is None:
            body = "\n\n".join(f"## {heading}\n\nEvidence description for {heading}." for heading in sorted(SECTIONS))
        name = f"rules/{slug}.md"
        self.write(name, f"---\n{json.dumps(metadata)}\n---\n\n{body}\n")
        self.registry["rules"].append(name)
        return name

    def load(self):
        self.write("rules/registry.yaml", json.dumps(self.registry))
        return load_catalog(self.root)

    def cli(self, *args: str) -> subprocess.CompletedProcess:
        self.write("rules/registry.yaml", json.dumps(self.registry))
        return subprocess.run(
            [sys.executable, "-m", "eoc", "--root", str(self.root), "rules", *args],
            cwd=CHECKOUT, check=False, capture_output=True, text=True,
        )

    def conflict(self, *, protected: bool = False) -> None:
        self.rule("first", conflict_key="field-update", enforcement="MUST")
        self.rule(
            "second", id=SECOND, category="security", enforcement="MUST_NOT",
            conflict_key="field-update", **({"layer": "safety", "global": True} if protected else {}),
        )

    def waiver(self, versions=None, editions=None) -> dict:
        return {
            "prefer": FIRST, "waive": SECOND,
            "versions": versions or ["20.0"], "editions": editions or ["community", "enterprise"],
            "approved_by": "QA owner", "rationale": "A reviewed policy decision for this fixture.",
        }

    def test_valid_parse_and_unverified_evidence_remains_explicit(self) -> None:
        self.rule("one", category="odoo", authority="odoo_behavior")
        catalog = self.load()
        self.assertEqual(catalog.rules[0].id, FIRST)
        self.assertEqual(catalog.rules[0].metadata["sources"], [])
        rows = select(catalog, Criteria(version="20.0"))["selected"]
        self.assertEqual(rows[0]["evidence"], "UNVERIFIED")
        self.assertEqual(catalog.summary()["by_evidence"]["UNVERIFIED"], 1)

    def test_invalid_metadata_is_reported_without_crash(self) -> None:
        self.rule(
            "invalid", category="unknown", severity="urgent", enforcement="prohibited",
            versions=["*", "20.0"], editions=[], layer=[], global_=False,
        )
        with self.assertRaises(CatalogError) as failure:
            self.load()
        for field in ("category", "severity", "enforcement", "versions", "editions", "layer", "global_"):
            self.assertIn(field, str(failure.exception))

    def test_invalid_front_matter_sections_and_duplicate_json_keys(self) -> None:
        self.rule("body", body="```md\n## Purpose\n```")
        self.write("rules/bad.md", '---\n{"id":"one","id":"two"}\n---\n')
        self.registry["rules"].append("rules/bad.md")
        with self.assertRaises(CatalogError) as failure:
            self.load()
        self.assertIn("missing H2 section 'Purpose'", str(failure.exception))
        self.assertIn("duplicate JSON field 'id'", str(failure.exception))

    def test_empty_sections_and_nonmandatory_globals_are_rejected(self) -> None:
        self.rule("empty", body="## Purpose\n\n<!-- A comment does not document the purpose. -->",
                  **{"global": True})
        with self.assertRaises(CatalogError) as failure:
            self.load()
        self.assertIn("empty H2 section 'Purpose'", str(failure.exception))
        self.assertIn("global rules must use MUST or MUST_NOT", str(failure.exception))

    def test_duplicate_ids_and_broken_references(self) -> None:
        self.rule("duplicate-a", related=["EOC-ODO-999"])
        self.rule("duplicate-b")
        with self.assertRaises(CatalogError) as failure:
            self.load()
        self.assertIn("duplicate rule ID", str(failure.exception))
        self.assertIn("unknown rule reference EOC-ODO-999", str(failure.exception))

    def test_missing_rule_and_unregistered_inventory_item(self) -> None:
        self.rule("one")
        self.rule("two", id=SECOND)
        self.registry["rules"].remove("rules/two.md")
        self.registry["rules"].append("rules/missing.md")
        result = self.cli("validate", "--format", "json")
        self.assertEqual(result.returncode, 1)
        errors = json.loads(result.stderr)["errors"]
        self.assertIn("rules/missing.md: missing file", errors)
        self.assertIn("rules/two.md: missing from rule registry inventory", errors)

    def test_version_edition_task_and_file_selection_are_deterministic(self) -> None:
        self.rule("xml", id="EOC-FE-001", category="frontend", versions=["19.0"], extensions=[".xml"])
        self.rule("manager", id=SECOND, category="security", enforcement="MUST_NOT",
                  versions=["*"], layer="safety", **{"global": True})
        self.rule("model", editions=["enterprise"], paths=["**/models/**"], extensions=[".py"])
        self.rule("api", id="EOC-ODO-002", paths=["**/controllers/**"])
        catalog = self.load()
        context = Criteria(tasks=("backend",), version="20.0", edition="community")
        self.assertEqual([row["id"] for row in select(catalog, context)["selected"]], [SECOND, "EOC-ODO-002"])
        context = Criteria(paths=("models/order.py",), version="20.0", edition="enterprise")
        results = select(catalog, context)
        self.assertEqual([row["id"] for row in results["selected"]], [SECOND, FIRST])
        self.assertIn("path models/order.py", results["selected"][1]["reasons"])
        self.assertTrue(path_matches("addons/base/models/order.py", "**/models/**"))
        self.assertFalse(path_matches("addons/base/models/nested/order.py", "**/models/*.py"))
        context = Criteria(ids=("EOC-FE-001",), version="19.0", edition="community", categories=("frontend",))
        self.assertEqual([row["id"] for row in select(catalog, context)["selected"]], [SECOND, "EOC-FE-001"])
        self.registry["rules"].reverse()
        self.assertEqual(results, select(self.load(), Criteria(paths=("models/order.py",),
                                                               version="20.0", edition="enterprise")))

    def test_global_rule_cannot_be_filtered_away(self) -> None:
        self.rule("protected", id=SECOND, category="security", layer="safety", enforcement="MUST",
                  **{"global": True})
        self.rule("normal", severity="low")
        rows = select(self.load(), Criteria(
            tasks=("backend",), categories=("odoo",), severities=("low",), ids=(FIRST,),
            extensions=(".xml",), paths=("views/form.xml",), version="20.0", edition="community",
        ))["selected"]
        self.assertEqual([row["id"] for row in rows], [SECOND, FIRST])
        self.assertIn("mandatory global rule", rows[0]["reasons"])

    def test_conflict_coverage_and_auditable_scoped_exceptions(self) -> None:
        self.conflict()
        with self.assertRaisesRegex(CatalogError, "unresolved conflict"):
            self.load()
        self.registry["exceptions"] = [self.waiver(editions=["community"])]
        with self.assertRaisesRegex(CatalogError, "20.0/enterprise"):
            self.load()
        self.registry["exceptions"].append(self.waiver(editions=["enterprise"]))
        catalog = self.load()
        partial = select(catalog, Criteria(version="20.0", ids=(SECOND,)))
        self.assertEqual([row["id"] for row in partial["selected"]], [SECOND])
        self.assertEqual([scope["applied"] for scope in partial["exceptions"]], [False, False])
        resolved = select(catalog, Criteria(version="20.0", edition="community", ids=(SECOND,)))
        self.assertEqual([row["id"] for row in resolved["selected"]], [FIRST])
        self.assertTrue(resolved["exceptions"][0]["applied"])
        self.assertIn("preferred over EOC-SEC-001 by scoped exception", resolved["selected"][0]["reasons"])

    def test_protection_and_non_applicable_exceptions(self) -> None:
        self.conflict(protected=True)
        self.registry["exceptions"] = [self.waiver()]
        with self.assertRaisesRegex(CatalogError, "cannot waive protected mandatory rule"):
            self.load()
        self.registry["exceptions"] = [dict(self.waiver(), prefer=SECOND, waive=FIRST, versions=["*"])]
        with self.assertRaisesRegex(CatalogError, "scope extends beyond"):
            self.load()

    def test_declared_conflicts_on_disjoint_targets_do_not_block(self) -> None:
        self.rule("older", versions=["19.0"], conflicts=[SECOND])
        self.rule("newer", id=SECOND, versions=["20.0"])
        self.assertEqual(len(self.load().rules), 2)

    def test_empty_inputs_and_json_cli_outputs(self) -> None:
        self.rule("one")
        empty_query = self.cli("search", " ")
        self.assertEqual(empty_query.returncode, 2)
        self.assertIn("must not be empty", empty_query.stderr)
        self.assertEqual(json.loads(self.cli("search", "ABSENT", "--format", "json").stdout), [])
        self.assertEqual(json.loads(self.cli("search", "COMPUTED", "--format", "json").stdout)[0]["id"], FIRST)
        self.assertEqual(json.loads(self.cli("search", "UNVERIFIED", "--format", "json").stdout)[0]["id"], FIRST)
        self.assertEqual(json.loads(self.cli("list", "--format", "json").stdout)[0]["id"], FIRST)
        exported = json.loads(self.cli("export", "--format", "json").stdout)
        self.assertIn("## Purpose", exported[0]["body"])
        self.assertNotIn("Traceback", self.cli("select", "--version", "").stderr)
        self.assertEqual(json.loads(self.cli("summary", "--format", "json").stdout)["total"], 1)
        self.registry["rules"] = []
        self.assertEqual(self.cli("validate").returncode, 1)

    def test_source_claims_and_path_safety(self) -> None:
        self.rule("evidence", evidence="VERIFIED", authority="odoo_behavior")
        with self.assertRaisesRegex(CatalogError, "VERIFIED evidence requires a source"):
            self.load()
        self.registry["rules"].clear()
        link = self.root / "rules/evidence.md"
        outside = self.root.parent / "private.md"
        link.rename(outside)
        link.symlink_to(outside)
        self.registry["rules"].append("rules/evidence.md")
        with self.assertRaisesRegex(CatalogError, "without symlinks"):
            self.load()
        self.registry["rules"] = ["rules/../private.md"]
        with self.assertRaisesRegex(CatalogError, "invalid rule file path"):
            self.load()
        self.assertEqual(self.cli("validate").returncode, 1)


if __name__ == "__main__":
    unittest.main()
