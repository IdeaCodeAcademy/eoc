"""Exercise the source cache against isolated, synthetic Odoo addons."""

import contextlib
import hashlib
import json
import shutil
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from eoc import source_index
from eoc.source_index import (
    INDEX_PATH,
    SourceIndexError,
    entities,
    scan,
    search_entities,
    status,
)
from eoc.source_project import Project, Source

ORDER = """from odoo import fields, models

class PurchaseOrder(models.Model):
    _name = 'purchase.order'
    amount_total = fields.Float()

    def button_confirm(self):
        return True

# PRIVATE-FIXTURE-COMMENT-MUST-NOT-APPEAR-IN-CACHE
raise RuntimeError('A source parser must never execute this file')
"""


def write_file(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def addon(addons: Path, name: str, manifest: str | None = None) -> Path:
    directory = addons / name
    write_file(directory / "__manifest__.py", manifest or repr({"name": name}))
    return directory


def make_project(root: Path, *sources: Source, include_tests: bool = True) -> Project:
    identity = hashlib.sha256(str(root).encode()).hexdigest()
    return Project(root, identity, "20.0", "community", tuple(sources), include_tests, {})


def make_source(path: Path, name: str = "custom", origin: str = "custom", *roots: Path) -> Source:
    path.mkdir(parents=True, exist_ok=True)
    return Source(name, origin, path, "a" * 40, "20.0", False, roots or (path,), version="20.0" if origin == "community" else None)


class SourceIndexTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = make_source(self.root / "custom-addons")
        self.project = make_project(self.root, self.source)
        self.module = addon(self.source.path, "purchase", "{'name': 'Purchase workflow', 'license': 'LGPL-3'}")
        self.order = write_file(self.module / "models" / "order.py", ORDER)
        self.cache = self.root / INDEX_PATH

    def test_scan_records_relative_provenance_and_private_index(self):
        missing = status(self.project)
        self.assertEqual("MISSING", missing["state"])
        self.assertFalse(self.cache.parent.exists())
        with patch("socket.socket.connect", side_effect=AssertionError("network use")):
            result = scan(self.project)
        self.assertEqual((2, 2, 1), (result["parsed"], result["inserted"], result["counts"]["modules"]))
        self.assertEqual(0, self.cache.stat().st_mode & 0o077)
        self.assertEqual("CURRENT", status(self.project)["state"])
        model, = entities(self.project, kinds=("model",), model="purchase.order")
        method, = entities(self.project, kinds="method", name="button_confirm", model="purchase.order")
        module, = entities(self.project, kinds="module")
        self.assertEqual("purchase.order", model["model"])
        self.assertEqual("DECLARED_INSTALLABLE", module["installability"])
        self.assertIsNone(module["installed"])
        self.assertEqual("UNKNOWN", module["installed_status"])
        self.assertEqual("purchase/models/order.py", method["evidence"]["path"])
        self.assertEqual((7, 8), (method["evidence"]["line_start"], method["evidence"]["line_end"]))
        self.assertEqual(self.source.revision, method["evidence"]["revision"])
        self.assertEqual(self.project.identity, method["evidence"]["project"])
        self.assertEqual("static-declaration", method["evidence"]["confidence"])
        self.assertEqual(hashlib.sha256(self.order.read_bytes()).hexdigest(), method["evidence"]["fingerprint"])
        self.assertNotIn(str(self.root), json.dumps(result) + json.dumps(method))
        self.assertNotIn(b"PRIVATE-FIXTURE-COMMENT", self.cache.read_bytes())

    def test_incremental_change_rename_delete_and_rebuild(self):
        scan(self.project)
        method, = entities(self.project, kinds="method")
        with patch("eoc.source_index.parse_source", side_effect=AssertionError("unchanged file was reparsed")):
            kept = scan(self.project)
        self.assertEqual((2, 0), (kept["unchanged"], kept["parsed"]))
        self.assertEqual(method["id"], entities(self.project, kinds="method")[0]["id"])
        self.order.write_text(ORDER.replace("button_confirm", "button_approve"), encoding="utf-8")
        self.assertEqual("STALE", status(self.project)["state"])
        self.assertEqual("STALE", entities(self.project, kinds="method")[0]["evidence"]["freshness"])
        changed = scan(self.project)
        self.assertEqual((1, 1), (changed["updated"], changed["parsed"]))
        self.assertEqual([], search_entities(self.project, "purchase.order.button_confirm"))
        hit, = search_entities(self.project, "purchase.order.button_approve")
        self.assertEqual("button_approve", hit["name"])
        moved = self.order.rename(self.order.with_name("renamed.py"))
        renamed = scan(self.project)
        self.assertEqual((1, 1, 1), (renamed["inserted"], renamed["deleted"], renamed["parsed"]))
        self.assertTrue(entities(self.project, kinds="method")[0]["path"].endswith("renamed.py"))
        moved.unlink()
        removed = scan(self.project)
        self.assertEqual(1, removed["deleted"])
        self.assertEqual([], entities(self.project, kinds="method"))
        rebuilt = scan(self.project, rebuild=True)
        self.assertTrue(rebuilt["rebuilt"])
        self.assertEqual((1, 1), (rebuilt["updated"], rebuilt["parsed"]))

    def test_revision_and_parser_version_lifecycles(self):
        scan(self.project)
        original, = entities(self.project, kinds="method")
        newer = replace(self.project, sources=(replace(self.source, revision="b" * 40, dirty=True),))
        self.assertEqual("STALE", status(newer)["state"])
        self.assertEqual("a" * 40, entities(newer, kinds="method")[0]["evidence"]["revision"])
        result = scan(newer)
        self.assertEqual(0, result["parsed"])
        method, = entities(newer, kinds="method")
        self.assertEqual(original["id"], method["id"])
        self.assertEqual(original["evidence"]["fingerprint"], method["evidence"]["fingerprint"])
        self.assertEqual("b" * 40, method["evidence"]["revision"])
        self.assertTrue(method["evidence"]["dirty"])
        with patch("eoc.source_index.PARSER_VERSION", source_index.PARSER_VERSION + 1):
            self.assertEqual("STALE", status(newer)["state"])
            reprocessed = scan(newer)
            self.assertTrue(reprocessed["parser_changed"])
            self.assertEqual(2, reprocessed["parsed"])

    def test_invalid_source_clears_prior_rows_and_repair_reindexes(self):
        scan(self.project)
        self.order.write_text("class Broken(:\n", encoding="utf-8")
        broken = scan(self.project)
        self.assertEqual([], entities(self.project, kinds="method"))
        self.assertTrue(any(issue["path"].endswith("order.py") for issue in broken["diagnostics"]))
        self.order.write_text(ORDER, encoding="utf-8")
        fixed = scan(self.project)
        self.assertEqual(1, fixed["parsed"])
        self.assertEqual("button_confirm", entities(self.project, kinds="method")[0]["name"])

    def test_interrupted_scan_preserves_committed_snapshot(self):
        scan(self.project)
        self.order.write_text(ORDER.replace("button_confirm", "button_approve"), encoding="utf-8")
        with (
            patch("eoc.source_index.parse_source", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            scan(self.project)
        self.assertEqual("button_confirm", entities(self.project, kinds="method")[0]["name"])
        self.assertEqual("STALE", status(self.project)["state"])
        scan(self.project)
        self.assertEqual("button_approve", entities(self.project, kinds="method")[0]["name"])

    def test_interrupted_first_scan_can_be_retried(self):
        with (
            patch("eoc.source_index.parse_source", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            scan(self.project)
        self.assertEqual("MISSING", status(self.project)["state"])
        self.assertEqual("CURRENT", scan(self.project)["state"])

    def test_scope_change_hides_unauthorized_rows_and_checkout_copy_is_rejected(self):
        scan(self.project)
        other = self.root / "separate-checkout"
        other.mkdir()
        copied = other / INDEX_PATH
        copied.parent.mkdir()
        shutil.copyfile(self.cache, copied)
        copied.chmod(0o600)
        with self.assertRaisesRegex(SourceIndexError, "another project checkout"):
            entities(make_project(other, self.source))
        restricted = replace(self.project, sources=())
        changed = status(restricted)
        self.assertEqual("STALE", changed["state"])
        self.assertTrue(changed["scope_changed"])
        self.assertEqual([], changed["sources"])
        with self.assertRaisesRegex(SourceIndexError, "scope changed"):
            entities(restricted)
        self.assertEqual(0, scan(restricted)["counts"]["entities"])

    def test_source_and_cache_symlinks_are_not_followed(self):
        outside = self.root / "outside.py"
        outside.write_text(ORDER.replace("button_confirm", "outside_action"))
        self.order.with_name("symlink.py").symlink_to(outside)
        (self.source.path / "foreign").symlink_to(self.module, target_is_directory=True)
        scan(self.project)
        self.assertEqual([], search_entities(self.project, "outside_action"))
        self.assertEqual(2, status(self.project)["counts"]["files"])
        journal = self.cache.with_name(self.cache.name + "-journal")
        journal.symlink_to(outside)
        with self.assertRaisesRegex(SourceIndexError, "unsafe source index file"):
            scan(self.project)
        self.assertIn("outside_action", outside.read_text())

    def test_catalog_issues_and_ordered_shadowing(self):
        self.module.joinpath("__manifest__.py").write_text(
            "{'name': 'Purchase', 'depends': ['stock', 'outside_inventory'], 'data': ['views/absent.xml']}", encoding="utf-8")
        addon(self.source.path, "stock", "{'name': 'Stock', 'depends': ['purchase'], 'installable': False}")
        addon(self.source.path, "broken", "not a manifest")
        addon(self.source.path, "dynamic", "{'name': 'Dynamic', 'installable': should_install()}")
        oca = make_source(self.root / "oca", "oca", "oca")
        addon(oca.path / "purchase-workflow", "purchase", "{'name': 'Alternative purchase'}")
        addon(oca.path / "partner-contact", "partner_alias")
        project = make_project(self.root, self.source, oca)
        result = scan(project)
        codes = {issue["code"] for issue in result["diagnostics"]}
        self.assertTrue({"missing_dependency", "dependency_cycle", "missing_declared_file", "invalid_manifest",
                         "manifest_partial", "shadowed_module"}.issubset(codes))
        purchase = entities(project, kinds="module", name="purchase")
        self.assertEqual(["custom", "oca"], [row["source"] for row in purchase])
        self.assertEqual([False, True], [row["shadowed"] for row in purchase])
        self.assertEqual("DISABLED", entities(project, kinds="module", name="stock")[0]["installability"])
        self.assertEqual("UNKNOWN", entities(project, kinds="module", name="dynamic")[0]["installability"])
        self.assertEqual(1, len(entities(project, kinds="module", name="partner_alias")))

    def test_include_tests_flag_and_existing_fts_fallback(self):
        write_file(self.module / "tests" / "test_workflow.py", "def test_purchase_approval():\n    return True\n")
        self.assertEqual(3, scan(self.project)["counts"]["files"])
        native = search_entities(self.project, "purchase approval amount", model="purchase.order")
        with patch("eoc.source_index._supports_fts5", return_value=False):
            self.assertEqual(native, search_entities(self.project, "purchase approval amount", model="purchase.order"))
        self.assertEqual([], search_entities(self.project, "purchase.nonexistent"))
        self.assertEqual([], search_entities(self.project, '":: ? *'))
        without_tests = replace(self.project, include_tests=False)
        self.assertEqual(2, scan(without_tests)["counts"]["files"])

    def test_corrupt_or_unrecognized_cache_is_preserved(self):
        self.cache.parent.mkdir()
        with contextlib.closing(sqlite3.connect(self.cache)) as connection:
            connection.execute("CREATE TABLE unrelated (value TEXT)")
        self.cache.chmod(0o600)
        payload = self.cache.read_bytes()
        with self.assertRaisesRegex(SourceIndexError, "unknown source index format"):
            scan(self.project, rebuild=True)
        self.assertEqual(payload, self.cache.read_bytes())
