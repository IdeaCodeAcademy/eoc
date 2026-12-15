"""Validate phase 7 incremental observations in isolated Git and non-Git workspaces."""

import json
import shutil
import subprocess
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.change_detection import (
    affected_modules,
    detect_changes,
    impact,
    read_content,
    snapshot,
)
from eoc.source_index import scan
from eoc.source_project import load_project


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class Phase7SnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()

    def test_snapshot_roles_unchanged_changes_and_explicit_rename(self):
        moved = write(self.root, "addon/models/original.py", "count = 1\n")
        deleted = write(self.root, "addon/views/old.xml", "<odoo/>\n")
        write(self.root, "addon/__manifest__.py", "{}\n")
        untouched = write(self.root, "other/__manifest__.py", "{}\n")
        write(self.root, ".eoc/private.dat", "hidden")
        write(self.root, ".env", "hidden")
        baseline = snapshot(self.root)
        initial = detect_changes(self.root)
        self.assertTrue(all(item.kind == "added" and item.origin == "snapshot" for item in initial.records))
        self.assertEqual(sorted(baseline), [item.path for item in initial.records])
        self.assertEqual((), detect_changes(self.root, baseline=baseline).records)
        moved.rename(moved.with_name("renamed.py"))
        deleted.unlink()
        write(self.root, "addon/tests/test_new.py", "class TestNew: pass\n")
        changes = detect_changes(self.root, baseline=baseline)
        self.assertEqual({"addon/models/renamed.py": "renamed", "addon/views/old.xml": "deleted",
                          "addon/tests/test_new.py": "added"}, {item.path: item.kind for item in changes.records})
        self.assertEqual("addon/models/original.py", changes.records[0].old_path)
        self.assertEqual(changes.fingerprint, detect_changes(self.root, baseline=baseline).fingerprint)
        self.assertEqual({"addon": "addon"}, affected_modules(self.root, (row.path for row in changes.records)))
        self.assertEqual("UNVERIFIED", impact(self.root, changes)["status"])
        self.assertTrue(untouched.exists())

    def test_path_constraints_and_snapshot_binding(self):
        with TemporaryDirectory() as external:
            outside = Path(external)
            write(outside, "module.py", "secret = True\n")
            (self.root / "linked").symlink_to(outside, target_is_directory=True)
            self.assertEqual({}, snapshot(self.root))
            with self.assertRaises(OSError):
                read_content(self.root, "linked/module.py")
            with self.assertRaises(ValueError):
                read_content(self.root, "../module.py")
            with self.assertRaises(ValueError):
                detect_changes(self.root, baseline={"../module.py": "f" * 64})
            with self.assertRaisesRegex(ValueError, "different project"):
                impact(self.root, detect_changes(outside, baseline={}))

    def test_current_phase_three_index_bounds_reverse_dependencies(self):
        write(self.root, "eoc.discovery.yaml", json.dumps({"version": "20.0", "edition": "community", "sources": [
            {"name": "local", "type": "custom", "path": "addons"},
        ]}))
        write(self.root, "addons/changed/__manifest__.py", "{'name': 'Changed', 'depends': ['base']}")
        write(self.root, "addons/dependent/__manifest__.py", "{'name': 'Dependent', 'depends': ['changed']}")
        write(self.root, "addons/unrelated/__manifest__.py", "{'name': 'Unrelated', 'depends': ['base']}")
        write(self.root, "addons/changed/records.py", "from odoo import models\nclass Item(models.Model):\n    _name = 'demo.item'\n")
        write(self.root, "addons/dependent/forms.xml", "<odoo><record id='demo_form' model='ir.ui.view'><field name='model'>demo.item</field></record></odoo>")
        write(self.root, "addons/dependent/tests/test_model.py",
              "from odoo.tests.common import TransactionCase\nclass TestItem(TransactionCase):\n    def test_item(self):\n        pass\n")
        baseline = snapshot(self.root)
        write(self.root, "addons/changed/records.py", "from odoo import models\nclass Item(models.Model):\n    _name = 'demo.item'\n    _description = 'Item'\n")
        changes = detect_changes(self.root, baseline=baseline)
        self.assertEqual("UNVERIFIED", impact(self.root, changes)["status"])
        scan(load_project(self.root))
        observed = impact(self.root, changes)
        self.assertEqual("VERIFIED_STATIC", observed["status"])
        self.assertEqual({"changed": "addons/changed"}, observed["modules"])
        self.assertEqual(["dependent"], observed["dependents"])
        self.assertEqual(["demo.item"], observed["models"])
        self.assertEqual(["dependent.demo_form"], observed["views"])
        self.assertEqual(1, len(observed["tests"]))
        self.assertNotIn("unrelated", str(observed["evidence"]))


@unittest.skipUnless(shutil.which("git"), "Git is required for index comparison")
class Phase7GitChangeTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.git("init", "-q")
        write(self.root, "module/__manifest__.py", "{}\n")
        write(self.root, "module/model.py", "value = 0\n")
        write(self.root, "module/old.py", "archive = 9\n")
        write(self.root, "module/remove.py", "obsolete = 3\n")
        self.git("add", "--", ".")
        self.git("-c", "user.name=EOC Test", "-c", "user.email=eoc@example.invalid",
                 "-c", "core.hooksPath=/dev/null", "commit", "-qm", "fixture")

    def git(self, *args):
        subprocess.run(["git", *args], check=True, cwd=self.root, capture_output=True)

    def test_staged_and_unstaged_use_distinct_bytes(self):
        state = self.root / "module" / "model.py"
        staged_text = b"value = 1\n"
        state.write_bytes(staged_text)
        self.git("add", "--", "module/model.py")
        state.write_bytes(b"value =\n")
        (self.root / "module" / "old.py").rename(self.root / "module" / "renamed.py")
        (self.root / "module" / "remove.py").unlink()
        write(self.root, "module/added.py", "new = 1\n")
        self.git("add", "--", "module/old.py", "module/renamed.py", "module/remove.py", "module/added.py")
        write(self.root, "module/new scratch.py", "scratch = True\n")
        write(self.root, "module/.env.local", "skip")
        staged = detect_changes(self.root, staged=True)
        self.assertEqual("git-index", staged.source)
        self.assertEqual({"module/added.py": "added", "module/model.py": "modified", "module/remove.py": "deleted",
                          "module/renamed.py": "renamed"}, {row.path: row.kind for row in staged.records})
        self.assertTrue(all(row.origin == "staged" for row in staged.records))
        self.assertEqual("module/old.py", staged.records[-1].old_path)
        self.assertEqual(staged_text, read_content(self.root, "module/model.py", staged=True))
        self.assertEqual(b"value =\n", read_content(self.root, "module/model.py"))
        all_changes = detect_changes(self.root)
        dirty = {row.origin: row.after_hash for row in all_changes.records if row.path == "module/model.py"}
        self.assertEqual({"staged": sha256(staged_text).hexdigest(), "unstaged": sha256(b"value =\n").hexdigest()}, dirty)
        self.assertNotEqual(staged.fingerprint, all_changes.fingerprint)
        self.assertEqual(["module/new scratch.py"], [row.path for row in all_changes.records if row.origin == "untracked"])
        self.assertEqual("UNVERIFIED", impact(self.root, staged)["status"])

    def test_unstaged_unique_rename_and_deleted_manifest_preserve_module_scope(self):
        (self.root / "module" / "old.py").rename(self.root / "module" / "renamed.py")
        changes = detect_changes(self.root)
        event, = changes.records
        self.assertEqual(("renamed", "module/old.py", "module/renamed.py"), (event.kind, event.old_path, event.path))
        (self.root / "module" / "__manifest__.py").unlink()
        self.git("add", "--", "module/__manifest__.py")
        self.assertEqual({"module": "module"},
                         affected_modules(self.root, ["module/__manifest__.py"], staged=True))


if __name__ == "__main__":
    unittest.main()
