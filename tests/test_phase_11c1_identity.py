"""Offline import provenance and independent window-action default regressions."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from eoc import runtime_matrix as matrix
from eoc.distribution import resource_root
from eoc.runtime_environment import RuntimeFailure, registry
from eoc.runtime_fixture import MODULE, SERIES
from eoc.runtime_reconcile import reconcile


def standard_receipt(env):
    """Synthetic shell reply. Tiny temporary files stand in for unpinned package initializers."""
    sample = json.loads((resource_root() / "versions/sources.json").read_bytes())["sources"][env.version]
    paths = matrix._module_files(env.version)
    hashes = {}
    for name, path in paths.items():
        if path.startswith("/opt/community/"):
            rel = path.removeprefix("/opt/community/")
            if rel in sample["files"]:
                hashes[name] = sample["files"][rel]
                continue
            file = env.work / "source" / rel
        else:
            file = env.work / "addons" / MODULE / "asset.py"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(name.encode())
        hashes[name] = hashlib.sha256(name.encode()).hexdigest()
    env.data["source"] = {"archive_sha256": env.row["archive_sha256"], "revision": env.row["revision"]}
    mode = "tree,form" if env.version in ("16.0", "17.0") else "list,form"
    return {"database": env.data["database"], "version": env.version, "module_paths": paths,
            "module_sha256": hashes, "outside_mounts": 0, "registered": dict.fromkeys(matrix.STANDARD, True),
            "default_method": "ir.actions.act_window.default_get",
            "observations": {"views.action": mode, "field.default": mode}}


class ImportEvidence(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = self.environment("19.0")

    def environment(self, version):
        row = registry()[version]
        image = "sha256:" + "1" * 64
        data = {"id": "fixture", "version": version, "edition": "community", "database": "test_db",
                "revision": row["revision"], "image_id": image,
                "identity": {"odoo": {"id": image}, "version": version,
                             "digest": row["references"]["odoo/release.py"]}}
        return SimpleNamespace(version=version, row=row, data=data, work=self.folder / version, odoo=Mock())

    def test_mounted_files_are_checked_for_all_profiles(self):
        for version in SERIES:
            with self.subTest(version=version):
                env = self.environment(version)
                reply = standard_receipt(env)
                env.odoo.side_effect = ["", "EOC_PROBE " + json.dumps(reply)]
                observed = matrix.standard(env)
                self.assertTrue(observed["imports_verified"])
                self.assertEqual(observed["module_sha256"]["odoo.release"], env.data["identity"]["digest"])
                for name in matrix.STANDARD:
                    self.assertEqual(observed["module_paths"]["odoo.addons." + name],
                                     f"/opt/community/addons/{name}/__init__.py")
                self.assertEqual(observed["module_paths"]["odoo.addons." + MODULE + ".asset"],
                                 "/mnt/extra-addons/eoc_matrix_asset/asset.py")
                compile(env.odoo.call_args.kwargs["shell"], "standard-probe", "exec")

    def test_incorrect_archive_or_series_invalidates_the_shell_observation(self):
        reply = standard_receipt(self.env)
        with self.assertRaises(RuntimeFailure):
            matrix._verify_imports(self.env, {**reply, "version": "20.0"})
        self.env.data["source"]["archive_sha256"] = registry()["18.0"]["archive_sha256"]
        with self.assertRaises(RuntimeFailure):
            matrix._verify_imports(self.env, reply)

    def test_dependency_image_cannot_supply_odoo_or_an_unchecked_addon(self):
        reply = standard_receipt(self.env)
        with self.assertRaises(RuntimeFailure):
            matrix._verify_imports(self.env, {**reply, "outside_mounts": 1})
        reply["module_paths"]["odoo.release"] = "/usr/lib/python3/dist-packages/odoo/release.py"
        with self.assertRaises(RuntimeFailure):
            matrix._verify_imports(self.env, reply)

    def test_matching_paths_need_valid_content_and_complete_inventory(self):
        for module in ("odoo.orm.models", "odoo.addons.purchase", "odoo.addons.base.models.ir_actions"):
            with self.subTest(module=module):
                reply = standard_receipt(self.env)
                reply["module_sha256"][module] = "0" * 64
                with self.assertRaises(RuntimeFailure):
                    matrix._verify_imports(self.env, reply)
                del reply["module_sha256"][module]
                with self.assertRaises(RuntimeFailure):
                    matrix._verify_imports(self.env, reply)

    def fixture(self, version="19.0"):
        env = self.environment(version)
        stage = standard_receipt(env)
        env.data["stages"] = {
            name: {"status": "PASS", "database": env.data["database"],
                   "observations": {"views.action": stage["observations"]["views.action"]}}
            for name in ("seed", "upgrade")
        }
        env.data["stages"]["standard"] = {**stage, "status": "PASS", "imports_verified": True}
        return env.data

    def action(self, run):
        return next(row for row in reconcile([run])["findings"] if row["id"].startswith("views.action."))

    def test_separate_declared_and_effective_defaults_complete_all_five_cases(self):
        for version in SERIES:
            with self.subTest(version=version):
                run = self.fixture(version)
                row = self.action(run)
                self.assertEqual(row["status"], "CONFIRMED")
                self.assertEqual(len(row["observations"]), 4)
                del run["stages"]["standard"]
                self.assertEqual(self.action(run)["status"], "PARTIALLY_CONFIRMED")

    def test_incomplete_default_evidence_remains_partial(self):
        for key in ("views.action", "field.default"):
            run = self.fixture()
            del run["stages"]["standard"]["observations"][key]
            self.assertEqual(self.action(run)["status"], "PARTIALLY_CONFIRMED")

    def test_wrong_defaults_contradict_an_explicit_matching_fixture(self):
        for key in ("views.action", "field.default"):
            run = self.fixture()
            run["stages"]["standard"]["observations"][key] = "tree,form"
            self.assertEqual(self.action(run)["status"], "CONTRADICTED")

    def test_foreign_database_source_or_probe_cannot_prove_a_default(self):
        for changed in ({"database": "foreign"}, {"version": "18.0"}, {"imports_verified": False},
                        {"module_sha256": {}}, {"module_paths": {}}, {"outside_mounts": 1},
                        {"default_method": "read"}, {"status": "FAIL"}):
            with self.subTest(changed=changed):
                run = self.fixture()
                run["stages"]["standard"].update(changed)
                self.assertNotEqual(self.action(run)["status"], "CONFIRMED")

    def test_default_probe_and_fixture_must_share_the_same_archive_and_database(self):
        for stage in ("seed", "upgrade"):
            run = self.fixture()
            run["stages"][stage]["database"] = "foreign"
            self.assertNotEqual(self.action(run)["status"], "CONFIRMED")
        for field in ("revision", "archive_sha256"):
            run = self.fixture()
            run["source"][field] = registry()["18.0"][field]
            self.assertNotEqual(self.action(run)["status"], "CONFIRMED")
        run = self.fixture()
        del run["revision"]
        self.assertEqual(self.action(run)["status"], "UNRESOLVED")
