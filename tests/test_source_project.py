"""Project detection exercises authorized, synthetic workspaces only."""

import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.source_project import load_project


class ProjectDetectionTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()

    def write(self, path, content):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
        return file

    def config(self, values, name="eoc.discovery.yaml"):
        return self.write(name, json.dumps({"discovery": values}))

    def test_native_and_docker_hints_do_not_leak_configuration(self):
        self.write("odoo/odoo/release.py", 'version_info = (20, 0, 0, "final", 0, "")\n')
        self.write("odoo/addons/purchase/__manifest__.py", '{"name": "Purchase"}')
        self.write("odoo/odoo/addons/base/__manifest__.py", '{"name": "Base"}')
        self.write("custom-addons/sample/__manifest__.py", '{"name": "Sample"}')
        self.write("odoo.conf", "[options]\naddons_path=/mnt/test-addons,odoo/odoo/addons\nadmin_passwd=not-for-sharing\n")
        self.write("compose.yaml", "services:\n  odoo:\n    image: odoo:20.0\n    volumes:\n      - ./custom-addons:/mnt/test-addons\n    environment:\n      PGPASSWORD: secret-value\n")
        self.write("pyproject.toml", '[project]\nname="dummy"\n')
        project = load_project(self.root)
        self.assertEqual((project.version, project.edition), ("20.0", "community"))
        self.assertEqual(project.report["environment"], "compose-declared")
        self.assertEqual(project.report["compose"][0]["local_bind_hints"], 1)
        self.assertTrue(project.report["python_configuration"][0]["project_table"])
        self.assertEqual([row.type for row in project.sources], ["community", "custom"])
        report = json.dumps(project.report)
        for text in ("not-for-sharing", "secret-value", str(self.root)):
            self.assertNotIn(text, report)
        self.assertIn('"installed_modules": "unknown"', report)

    def test_explicit_order_local_override_and_missing_sources(self):
        for name in ("second", "first"):
            self.write(f"custom/{name}/sample/__manifest__.py", '{"name": "Sample"}')
        self.config({"version": "20.0", "sources": [
            {"name": "work", "type": "custom", "path": "custom", "addons": ["second", "first"]},
            {"name": "licensed", "type": "enterprise", "path": "enterprise", "optional": True},
        ]})
        self.config({"behavior": {"include_tests": False}}, "eoc.local.yaml")
        project = load_project(self.root, version="21.0")
        self.assertEqual(project.version, "21.0")
        self.assertFalse(project.include_tests)
        self.assertEqual([path.name for path in project.sources[0].addons], ["second", "first"])
        self.assertTrue(any(entry["origin"] == "enterprise" for entry in project.report["missing"]))

    def test_symlink_traversal_and_unsafe_source_options_are_rejected(self):
        self.write("inside/sample/__manifest__.py", "{}")
        (self.root / "linked").symlink_to("inside", target_is_directory=True)
        for path in ("linked", "../", str(self.root / "inside")):
            with self.subTest(path=path):
                self.config({"sources": [{"name": "work", "type": "custom", "path": path}]})
                with self.assertRaises(ValueError):
                    load_project(self.root)
        self.config({"behavior": {"follow_symlinks": True}})
        with self.assertRaises(ValueError):
            load_project(self.root)

    def test_release_detection_does_not_execute_python_and_records_conflict(self):
        self.write("odoo/release.py", 'version_info = (20, 0, 0, "final", 0, "")\nraise RuntimeError("never execute")\n')
        self.write("addons/base/__manifest__.py", "{}")
        project = load_project(self.root, version="21.0", edition="enterprise")
        self.assertEqual(project.report["conflicts"][0]["observed_versions"], ["20.0"])
        self.assertEqual(project.sources[0].version, "20.0")

    def test_absolute_addon_root_requires_explicitly_chosen_configuration(self):
        with TemporaryDirectory() as external:
            path = Path(external).resolve()
            (path / "sample").mkdir()
            (path / "sample" / "__manifest__.py").write_text("{}", encoding="utf-8")
            self.config({"sources": [{"name": "work", "type": "custom", "path": str(path)}]}, "eoc.local.yaml")
            with self.assertRaises(ValueError):
                load_project(self.root)
            opted_in = load_project(self.root, config="eoc.local.yaml")
            self.assertEqual(opted_in.sources[0].path, path)
            self.assertNotIn(str(path), json.dumps(opted_in.report))

    def test_git_revision_branch_and_dirty_are_read_only(self):
        def git(*args):
            return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

        self.write("sample/__manifest__.py", '{"name": "Sample"}\n')
        git("init", "--initial-branch=main", "-q")
        git("add", ".")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture")
        self.assertEqual(load_project(self.root).report["git"],
                         {"revision": git("rev-parse", "HEAD"), "branch": "main", "dirty": False})
        self.write("sample/__manifest__.py", '{"name": "Changed"}\n')
        self.assertTrue(load_project(self.root).report["git"]["dirty"])


if __name__ == "__main__":
    unittest.main()
