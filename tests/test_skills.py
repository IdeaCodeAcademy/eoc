"""Synthetic regressions for skill metadata, progressive loading and selection."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eoc.skills import (
    REQUIRED_FIELDS,
    SkillError,
    SkillRequest,
    load_skill_registry,
    resolve_dependencies,
    select_skills,
)

CHECKOUT = Path(__file__).resolve().parents[1]


class SkillCatalogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "checkout"
        self.rows = []

    def file(self, name, contents):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def register(self, name, **changes):
        text = f"---\nname: {name}\ndescription: Describe {name}.\n---\n\n# Procedure\n\nInspect the fixture declaration.\n"
        body = self.file(f"skills/{name}/SKILL.md", text)
        row = {
            "id": f"EOC-SKILL-{len(self.rows)+1:03d}", "name": name, "description": f"Describe {name}.",
            "category": "backend", "versions": ["20.0"], "editions": ["community", "enterprise"],
            "triggers": [name.replace("-", " ")], "negative_triggers": [], "aliases": {"en": [], "my": []},
            "tasks": ["backend"], "extensions": [".py"], "models": [], "modules": [],
            "rules": [], "knowledge": [], "evidence": [], "depends_on": [], "optional_dependencies": [],
            "conditional_dependencies": [], "incompatible": [], "related": [], "inputs": ["Fixture input"],
            "outputs": ["Observed declaration"], "capabilities": [], "side_effect": "read_only",
            "verification": ["Check declaration location."], "revision": 1, "resources": [],
            "fingerprint": hashlib.sha256(body.read_bytes()).hexdigest(),
            **changes,
        }
        self.rows.append(row)
        return body

    def load(self, *, validate_bodies=False):
        self.file("skills/registry.yaml", json.dumps({"schema_version": 1, "skills": self.rows}))
        with patch("eoc.skills.load_catalog", return_value=SimpleNamespace(rules=[])), patch(
            "eoc.skills.load_knowledge", return_value=SimpleNamespace(documents=[]),
        ):
            return load_skill_registry(self.root, validate_bodies=validate_bodies)

    def test_portable_frontmatter_metadata_and_schema(self):
        self.register("computed-field")
        catalog = self.load(validate_bodies=True)
        self.assertEqual(catalog.skills["computed-field"].record()["id"], "EOC-SKILL-001")
        self.assertEqual(catalog.load_body("computed-field"), "# Procedure\n\nInspect the fixture declaration.\n")
        schema = json.loads((CHECKOUT / "configurations/skills.schema.json").read_text())
        self.assertEqual(set(schema["$defs"]["skill"]["required"]), REQUIRED_FIELDS)

    def test_progressive_disclosure_only_opens_requested_instructions_and_resources(self):
        first = self.register("computed-field", resources=[{"path": "references/example.md", "kind": "reference"}])
        other = self.register("view-inheritance")
        self.file("skills/computed-field/references/example.md", "Example fixture text.\n")
        catalog = self.load()
        other.write_text("corrupt fixture fails if read", encoding="utf-8")
        result = select_skills(catalog, SkillRequest(skills=("computed-field",), version="20.0"))
        self.assertEqual(result["primary"], "computed-field")
        self.assertNotIn("body", result["selected"][0])
        self.assertIn("Inspect", catalog.load_body("computed-field"))
        self.assertEqual(catalog.load_resource("computed-field", "references/example.md"), "Example fixture text.\n")
        with self.assertRaisesRegex(ValueError, "must be registered"):
            catalog.load_resource("computed-field", "references/unlisted.md")
        with self.assertRaisesRegex(SkillError, "fingerprint mismatch"):
            catalog.load_body("view-inheritance")
        self.assertTrue(first.is_file())

    def test_missing_files_registered_resources_and_bad_frontmatter(self):
        body = self.register("computed-field", resources=[{"path": "examples/sample.md", "kind": "example"}])
        with self.assertRaisesRegex(SkillError, "examples/sample.md: missing"):
            self.load()
        self.file("skills/computed-field/examples/sample.md", "Example content.")
        body.unlink()
        with self.assertRaisesRegex(SkillError, "SKILL.md: missing"):
            self.load()
        body = self.file("skills/computed-field/SKILL.md", "---\nname: different\ndescription: A body.\n---\nProcedure.\n")
        self.rows[0]["fingerprint"] = hashlib.sha256(body.read_bytes()).hexdigest()
        with self.assertRaisesRegex(SkillError, "frontmatter name or description differs"):
            self.load(validate_bodies=True)

    def test_duplicate_ids_invalid_edition_and_broken_cross_catalog_references(self):
        self.register("computed-field", rules=["EOC-ODO-999"], knowledge=["EOC-KB-ORM-999"])
        self.register("xml-view", id="EOC-SKILL-001", editions=["bad"])
        with self.assertRaisesRegex(SkillError, "invalid versions or editions"):
            self.load()
        self.rows[1]["editions"] = ["enterprise"]
        with self.assertRaisesRegex(SkillError, "duplicate skill ID"):
            self.load()
        self.rows[1]["id"] = "EOC-SKILL-002"
        with self.assertRaises(SkillError) as failure:
            self.load(validate_bodies=True)
        self.assertIn("unknown rules reference", str(failure.exception))
        self.assertIn("unknown knowledge reference", str(failure.exception))

    def test_missing_dependency_and_conditional_cycle(self):
        self.register("computed-field", depends_on=["missing-skill"])
        with self.assertRaisesRegex(SkillError, "invalid depends_on target"):
            self.load()
        self.rows[0]["depends_on"] = ["field-discovery"]
        self.register("field-discovery", conditional_dependencies=[
            {"skill": "computed-field", "when": {"tasks": ["backend"]}},
        ])
        with self.assertRaisesRegex(SkillError, "dependency cycle"):
            self.load()

    def test_conditional_expansion_optional_metadata_and_deterministic_order(self):
        self.register(
            "computed-field", depends_on=["source-check"], optional_dependencies=["test-check"],
            conditional_dependencies=[{"skill": "security-review", "when": {"models": ["purchase.order"]}}],
            related=["test-check"],
        )
        self.register("source-check")
        self.register("test-check")
        self.register("security-review")
        catalog = self.load()
        scope = SkillRequest(version="20.0", edition="community", models=("purchase.order",))
        plan = resolve_dependencies(catalog, ["computed-field"], scope)
        self.assertEqual(plan["ordering"], ["security-review", "source-check", "computed-field"])
        self.assertEqual(plan["optional"], ["test-check"])
        self.assertEqual(resolve_dependencies(catalog, ["computed-field"], SkillRequest())["ordering"],
                         ["source-check", "computed-field"])
        graph = catalog.graph("computed-field")
        self.assertIn({"from": "computed-field", "to": "source-check", "kind": "required"}, graph["edges"])

    def test_version_conflict_is_reported_without_suppressing_explicit_scope(self):
        self.register("computed-field", versions=["19.0", "20.0"], depends_on=["source-check"])
        self.register("source-check", versions=["20.0"], editions=["enterprise"])
        result = select_skills(self.load(), SkillRequest(
            version="20.0", edition="community", skills=("computed-field",),
        ))
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIsNone(result["primary"])
        self.assertIn("required dependencies are unavailable", " ".join(result["warnings"]))

    def test_blocked_root_does_not_leave_dependencies_in_an_independent_plan(self):
        self.register("first", depends_on=["early", "missing-scope"])
        self.register("early", incompatible=["independent"])
        self.register("missing-scope", editions=["enterprise"])
        self.register("independent")
        catalog = self.load()
        plan = resolve_dependencies(catalog, ["first", "independent"], SkillRequest(edition="community"))
        self.assertEqual(plan["status"], "BLOCKED")
        self.assertEqual(plan["ordering"], ["independent"])
        self.assertEqual(plan["required_dependencies"], [])

    def test_negative_trigger_scope_and_unsupplied_capability_are_explicit(self):
        self.register("computed-field", triggers=["compute total"], negative_triggers=["documentation only"],
                      capabilities=["source-read"])
        self.register("xml-view", editions=["enterprise"])
        catalog = self.load()
        result = select_skills(catalog, SkillRequest(query="compute total", edition="community"))
        self.assertEqual(result["primary"], "computed-field")
        self.assertEqual(result["missing_capabilities"], ["source-read"])
        self.assertEqual(result["selected"][0]["load_status"], "GUIDE_ONLY")
        self.assertEqual(result["execution"], "NOT RUN")
        self.assertIsNone(select_skills(catalog, SkillRequest(query="compute total for documentation only"))["primary"])

    def test_myanmar_alias_literal_match_does_not_leak_partial_english_triggers(self):
        self.register("field-discovery", triggers=["find a field"], aliases={"my": ["Odoo module မှီခိုမှု"], "en": []})
        self.register("version-migration", triggers=["migrate a module from an older odoo version"])
        catalog = self.load()
        request = SkillRequest(query="Migrate a module from an older Odoo version")
        self.assertEqual(select_skills(catalog, request)["supporting"], [])
        burmese = select_skills(catalog, SkillRequest(query="Odoo module မှီခိုမှု"))
        self.assertEqual(burmese["primary"], "field-discovery")

    def test_ambiguous_task_retains_candidates_without_loading_a_body(self):
        self.register("computed-field")
        self.register("source-check")
        result = select_skills(self.load(), SkillRequest(query="Help with Odoo", task="backend"))
        self.assertIsNone(result["primary"])
        self.assertEqual(result["status"], "CLARIFICATION_REQUIRED")
        self.assertEqual(result["selected"], [])
        self.assertTrue(result["clarification"])
        self.assertEqual([row["name"] for row in result["candidates"]], ["computed-field", "source-check"])

    def test_stale_evidence_does_not_affect_recommendations(self):
        self.register("computed-field", models=["purchase.order"])
        result = select_skills(self.load(), SkillRequest(
            query="computed field", evidence=({"state": "STALE", "id": "field:purchase.order.total", "model": "purchase.order"},),
        ))
        self.assertEqual(result["relevant_evidence"], [])
        self.assertIn("stale", " ".join(result["warnings"]))
        self.assertEqual(result["primary"], "computed-field")


if __name__ == "__main__":
    unittest.main()
