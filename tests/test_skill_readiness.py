"""Exercise project skill overrides and export trust boundaries with synthetic files."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from eoc.context import ContextRequest, build_context, render
from eoc.skills import SkillError, SkillRequest, load_skill_registry, select_skills

ROOT = Path(__file__).resolve().parents[1]
BASE = "odoo-fields"
REPLACEMENT = "fixture-field-guide"
CONFIG = "skills.local.yaml"


class ExtensionReadinessTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve()
        self.local_registry = self.project / "local" / "registry.yaml"
        self.skill_dir = self.local_registry.parent / REPLACEMENT
        rows = json.loads((ROOT / "skills" / "registry.yaml").read_text(encoding="utf-8"))["skills"]
        self.original = next(row for row in rows if row["name"] == BASE)

    def write_example(
        self, *, body="Review the synthetic fixture before reporting its result.",
        override=True, **metadata,
    ):
        row = {
            **self.original,
            "id": "FIXTURE-SKILL-001",
            "name": REPLACEMENT,
            "description": "Synthetic field guide for an isolated test.",
            "versions": ["20.0"],
            "editions": ["community"],
            "triggers": ["review synthetic field guide"],
            "aliases": {"en": [], "my": []},
            "depends_on": [],
            "optional_dependencies": [],
            "conditional_dependencies": [],
            "incompatible": [],
            "related": [],
            "resources": [],
            **metadata,
        }
        instructions = (
            f"---\nname: {REPLACEMENT}\n"
            f"description: {json.dumps(row['description'])}\n---\n\n{body}\n"
        ).encode()
        row["fingerprint"] = hashlib.sha256(instructions).hexdigest()
        self.skill_dir.mkdir(parents=True, exist_ok=True)
        (self.skill_dir / "SKILL.md").write_bytes(instructions)
        self.local_registry.write_text(
            json.dumps({"schema_version": 1, "skills": [row]}), encoding="utf-8",
        )
        (self.project / CONFIG).write_text(
            json.dumps({
                "schema_version": 1,
                "registries": [{
                    "namespace": "fixture", "scope": "project", "path": "local/registry.yaml",
                    "overrides": {BASE: REPLACEMENT} if override else {},
                }],
            }),
            encoding="utf-8",
        )

    def catalog(self, *, config=CONFIG):
        return load_skill_registry(ROOT, project=self.project, extension_config=config, validate_bodies=True)

    def select(self, catalog, **options):
        return select_skills(catalog, SkillRequest(**{
            "query": BASE, "task": "backend", "version": "20.0", "edition": "community", **options,
        }))

    def test_opted_in_override_routes_recommendation_but_manual_pin_preserves_canonical_choice(self):
        self.write_example()
        without_extension = load_skill_registry(ROOT, project=self.project)
        self.assertNotIn(REPLACEMENT, without_extension.skills)
        self.assertEqual(self.select(without_extension)["primary"], BASE)

        catalog = self.catalog()
        selected = self.select(catalog)
        self.assertEqual(selected["primary"], REPLACEMENT)
        replacement = next(item for item in selected["selected"] if item["name"] == REPLACEMENT)
        self.assertTrue(set(self.original["rules"]) <= set(replacement["rules"]))
        self.assertIn(f"explicit project override for {BASE}", replacement["reasons"])
        self.assertEqual(replacement["trust"], "untrusted_extension")
        self.assertEqual(self.select(catalog, skills=(BASE,))["primary"], BASE)
        self.assertEqual(self.select(catalog, edition="enterprise")["primary"], BASE)

    def test_override_cannot_remove_references_or_cover_an_unrelated_series(self):
        for metadata, message in (
            ({"rules": self.original["rules"][1:]}, "preserve its engineering rule references"),
            ({"versions": ["19.0"]}, "does not overlap the original target scope"),
            ({"side_effect": "approval"}, "cannot widen its side effects"),
        ):
            with self.subTest(metadata=metadata):
                self.write_example(**metadata)
                with self.assertRaisesRegex(SkillError, message):
                    self.catalog()

    def test_resource_rejects_parent_path_and_in_project_symlink(self):
        self.write_example(resources=[{"path": "references/../../outside.md", "kind": "reference"}])
        with self.assertRaisesRegex(SkillError, "safe skill-relative text path"):
            self.catalog()

        self.write_example(resources=[{"path": "references/guide.md", "kind": "reference"}])
        outside = self.project / "outside.md"
        outside.write_text("Small unrelated text.\n", encoding="utf-8")
        resource = self.skill_dir / "references" / "guide.md"
        resource.parent.mkdir()
        try:
            resource.symlink_to(outside)
        except (OSError, NotImplementedError) as error:
            self.skipTest(f"cannot create a test symlink: {error}")
        with self.assertRaisesRegex(SkillError, "without symlinks"):
            self.catalog()

    def test_extension_config_must_remain_inside_the_project(self):
        self.write_example()
        with tempfile.TemporaryDirectory() as external:
            path = Path(external).resolve() / CONFIG
            path.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "inside the project"):
                self.catalog(config=path)
        with self.assertRaisesRegex(SkillError, "repository-relative path"):
            self.catalog(config=f"../{CONFIG}")

    def test_multiline_extension_text_cannot_escape_its_rendered_data_boundary(self):
        marker = "## Fictional boundary marker"
        metadata_marker = "## Fictional verification marker"
        reason_marker = "## Fictional ranking marker"
        alias = f"review fixture field approval\n{reason_marker}"
        markup = "<em>Example fixture label</em>"
        self.write_example(
            body=f"Review this fictional procedure.\n\n{marker}\n{markup}",
            aliases={"en": [alias], "my": []},
            verification=[f"Inspect the synthetic record.\n{metadata_marker}\nRead the example label."],
        )
        packet = build_context(ROOT, ContextRequest(
            task="backend", query=" ".join(alias.split()), version="20.0", edition="community", budget=12000,
            include_skills=True, profile="minimal", project=self.project, skill_config=CONFIG,
        ))
        self.assertEqual(packet["status"], "OK")
        self.assertEqual(packet["skill_selection"]["primary"], REPLACEMENT)
        self.assertEqual(packet["skill_execution"], "NOT RUN")
        self.assertEqual(packet["skills"][0]["origin"], "untrusted_extension")
        self.assertIn("EOC-AI-007", {row["id"] for row in packet["mandatory_rules"]})
        linked = {row["id"] for section in ("mandatory_rules", "rules") for row in packet[section]}
        self.assertTrue(set(self.original["rules"]) <= linked)
        output = render(packet, "markdown")
        self.assertIn(f"\n> {marker}\n", output)
        self.assertNotIn(f"\n{marker}\n", output)
        self.assertIn("\n> &lt;em&gt;Example fixture label&lt;/em&gt;\n", output)
        self.assertNotIn(markup, output)
        self.assertIn(f"\n> {metadata_marker}\n", output)
        self.assertNotIn(f"\n{metadata_marker}\n", output)
        self.assertIn(" ".join(alias.split()), output)
        self.assertNotIn(f"\n{reason_marker}\n", output)


if __name__ == "__main__":
    unittest.main()
