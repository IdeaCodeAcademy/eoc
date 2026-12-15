"""End-to-end tests of the read-only CLI, local isolation, gates and inert report output."""

import base64
import csv
import hashlib
import io
import json
import re
import shutil
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc.__main__ import main
from eoc.migration import analyze, compare_report
from eoc.migration_report import render
from eoc.migration_snapshot import capture, digest, load_snapshot, read_config, validate
from scripts.demonstrate_phase_11a import fixture
from scripts.demonstrate_phase_11b import reconcile


class LocalMigration(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = {"name": "sample", "source": {"core_path": "old/odoo", "version": "16.0", "edition": "community"},
                       "target": {"core_path": "new/odoo", "version": "20.0", "edition": "community"},
                       "custom_addons": ["old/custom-addons"]}
        fixture(self.root / "old", "16.0")
        fixture(self.root / "new", "20.0")
        self.file = self.root / "old/custom-addons/example_asset/asset.py"

    def cli(self, *args, code=0, raw=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            actual = main([*args, "--project", str(self.root)])
        self.assertEqual(actual, code, err.getvalue())
        text = err.getvalue() if code == 2 else out.getvalue()
        return text if raw else json.loads(text)

    def write_config(self):
        (self.root / "migration.yaml").write_text(json.dumps({"migration": self.config}))

    def capture(self):
        return capture(self.root, self.config, "source")

    def test_snapshot_identity_and_precedence(self):
        snap = self.capture()
        self.assertEqual(snap["detected"], "16.0")
        self.assertEqual([r["origin"] for r in snap["repositories"]], ["custom", "community"])
        self.assertEqual(snap["modules"]["example_asset"]["origin"], "custom")
        self.assertIn("example_asset/asset.py", snap["files"]["custom_0"])
        self.assertFalse(snap["coverage"]["complete"])
        self.assertEqual(snap["id"], self.capture()["id"])
        self.assertEqual(snap, load_snapshot(self.root, self.config, "source", snap["id"]))

    def test_changed_file_new_id_and_preserved_history(self):
        snap = self.capture()
        self.file.write_text(self.file.read_text().replace("Char(required=True)", "Char(required=False)"))
        with self.assertRaisesRegex(ValueError, "stale"):
            capture(self.root, self.config, "source", write=False)
        updated = self.capture()
        self.assertNotEqual(snap["id"], updated["id"])
        self.assertEqual(snap, load_snapshot(self.root, self.config, "source", snap["id"]))
        change = compare_report(snap, updated, kind="field", name="name")
        self.assertEqual(change["counts"], {"MODIFIED": 1})

    def test_copy_and_tamper_fail_closed(self):
        snap = self.capture()
        with TemporaryDirectory() as clone:
            other = Path(clone).resolve()
            shutil.copytree(self.root / ".eoc", other / ".eoc")
            with self.assertRaises(ValueError):
                load_snapshot(other, self.config, "source", snap["id"])
            with self.assertRaises(ValueError):
                compare_report(snap, {**snap, "project_id": digest(str(other))})
        path = next(self.root.rglob(snap["id"] + ".json"))
        path.write_text(json.dumps({**snap, "modules": {}}))
        with self.assertRaises(ValueError):
            self.capture()

    def test_stale_extractor_changes_identity(self):
        original = self.capture()
        with patch("eoc.migration_snapshot.EXTRACTOR_SCHEMA", 101):
            with self.assertRaises(ValueError):
                capture(self.root, self.config, "source", write=False)
            self.assertNotEqual(original["id"], self.capture()["id"])

    def test_target_pins_and_release_conflict(self):
        self.config["source"]["revision"] = "a" * 40
        with self.assertRaisesRegex(ValueError, "revision"):
            self.capture()
        self.config["source"]["version"] = "17.0"
        with self.assertRaisesRegex(ValueError, "release metadata"):
            self.capture()

    def test_unobserved_enterprise_and_missing_revision(self):
        self.config["source"].update(edition="enterprise", enterprise_path="missing", complete=True)
        data = analyze(self.root, self.config)
        self.assertFalse(data["source"]["coverage"]["enterprise"])
        self.assertFalse(data["source"]["coverage"]["complete"])
        self.assertEqual(data["quality"][0]["status"], "UNVERIFIED")
        self.assertEqual(data["production"], "BLOCKED")
        self.assertTrue(all(r["official_upgrade_support"] == "UNVERIFIED" for r in data["paths"]))

    def test_invalid_paths_and_write_permission(self):
        (self.root / "link").symlink_to(self.root / "old", target_is_directory=True)
        for path in ("link", "../outside", "old/.git/hooks", ".eoc", "/tmp"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate(self.root, {**self.config, "custom_addons": [path]})
        with self.assertRaises(ValueError):
            validate(self.root, {**self.config, "behavior": {"read_only": False}})
        with self.assertRaises(ValueError):
            validate(self.root, {**self.config, "source": {**self.config["source"], "reference": True}})

    def test_init_is_exclusive_and_validate_read_only(self):
        self.cli("migration", "init", "--from-edition", "enterprise")
        self.cli("migration", "init", code=2)
        self.assertEqual(read_config(self.root)["source"]["edition"], "enterprise")
        self.assertEqual(self.cli("migration", "validate")["status"], "PARTIAL")
        self.assertFalse((self.root / ".eoc").exists())
        self.cli("migration", "validate", "--to", "19.0", code=2)
        self.cli("migration", "init", "--config", "migration.yaml", code=2)

    def test_output_never_overwrites_or_writes_into_sources(self):
        self.write_config()
        self.cli("migration", "inventory", "--output", "old/odoo/a.json", code=2)
        self.assertFalse((self.root / "old/odoo/a.json").exists())
        (self.root / "source/odoo").mkdir(parents=True)
        self.cli("migration", "init", "--config", "source/odoo/x.json", code=2)
        self.cli("migration", "inventory", "--output", "data.json")
        path = self.root / "data.json"
        previous = path.read_bytes()
        self.cli("migration", "report", "--output", "data.json", code=2)
        self.assertEqual(path.read_bytes(), previous)

    def test_snapshot_cli_operations(self):
        self.write_config()

        def run(op, *args, **kw):
            return self.cli("migration", "snapshot", op, "--side", "source", *args, **kw)

        first = run("create")
        self.assertEqual(run("status")["id"], first["id"])
        self.file.write_text(self.file.read_text() + "\n# Editorial change\n")
        run("status", code=3)
        updated = run("refresh")
        self.assertNotEqual(first["id"], updated["id"])
        self.assertEqual(run("status", "--id", first["id"], code=3)["status"], "STALE")
        self.assertIn("rows", run("export", "--id", first["id"]))
        diff = run("compare", "--id", first["id"], "--other-id", updated["id"])
        self.assertEqual(set(diff["counts"]), {"UNCHANGED"})

    def test_reference_queries_and_partial_results(self):
        for params, symbol in [(("field", "purchase.order", "amount_total"), "amount_total"),
                               (("method", "purchase.order", "button_confirm"), "button_confirm"),
                               (("model", "purchase.order"), "purchase.order"), (("security",), "security.access"),
                               (("--module", "purchase"), "purchase")]:
            with self.subTest(query=params):
                result = self.cli("compare", *params, "--from", "19.0", "--to", "20.0")
                self.assertIn(symbol, [r["name"] for r in result["differences"]])
                self.assertFalse(result["target"]["coverage"]["complete"])
        self.assertFalse((self.root / ".eoc").exists())
        self.cli("compare", "field", "purchase.order", "--from", "16.0", "--to", "20.0", code=2)

    def test_unknown_version_and_same_version_edition_review(self):
        result = self.cli("migration", "analyze", "--from", "19.0", "--to", "99.0")
        self.assertEqual(result["status"], "UNVERIFIED")
        self.assertNotIn("REMOVED", result["counts"])
        result = self.cli("migration", "analyze", "--from", "19.0", "--from-edition", "enterprise", "--to", "19.0")
        self.assertIn("same version", result["recommendation"])
        self.assertFalse(result["source"]["coverage"]["enterprise"])
        self.assertEqual(result["vendor"]["edition_change"], "OUTSIDE_UPGRADE_SCOPE")

    def test_all_projections_and_known_gates(self):
        self.write_config()
        self.cli("migration", "analyze", "--config", "migration.yaml")
        for section in ("dependencies", "replacements", "risks", "estimate", "plan", "paths"):
            result = self.cli("migration", section)
            self.assertIn(section, result)
            self.assertNotIn("differences", result)
            self.assertEqual(result["runtime"], "NOT RUN")
        self.assertEqual(self.cli("migration", "report"), self.cli("migration", "analyze"))

    def test_existing_roles_workflow_budget_and_memory_opt_in(self):
        data = analyze(self.root, self.config)
        self.assertEqual(len(data["handoffs"]), 6)
        self.assertTrue(all(r["status"] == "REVIEW_REQUIRED" for r in data["handoffs"]))
        self.assertLess(len(json.dumps(data["handoffs"])), 4000)
        self.assertEqual(data["workflow"]["execution"], "NOT RUN")
        self.assertEqual(data["skill"], "odoo-version-migration")
        self.assertEqual(data["ai_assessment"], "NOT RUN")
        self.assertEqual(data["lessons"], [])
        self.assertFalse(list(self.root.rglob("memory.sqlite*")))

    def test_synthetic_totals_detect_duplicates_and_archive_loss(self):
        control = [("A", "East", "MMK", False, 15), ("B", "West", "MMK", True, 20)]
        bad = reconcile([control[0], control[0]])
        self.assertEqual(bad["duplicates"], ["A"])
        self.assertNotEqual(reconcile(control)["archived"], bad["archived"])
        self.assertNotEqual(reconcile(control)["totals"], bad["totals"])

    def test_escaped_offline_html_and_csv(self):
        data = analyze(self.root, self.config)
        attack = '</script><script>alert("test")</script><img onerror="alert(1)">'
        data["risks"][0]["features"] = [attack]
        data["decisions"].append(" =2+3")
        for audience in ("management", "technical"):
            page = render(data, "html", audience)
            self.assertNotIn(attack, page)
            self.assertNotIn("innerHTML", page)
            self.assertNotIn("<script src", page)
            self.assertIn("default-src 'none'", page)
            payload, script = re.findall(r"<script[^>]*>(.*?)</script>", page, re.DOTALL)
            self.assertIn(attack, str(json.loads(payload)))
            self.assertIn(base64.b64encode(hashlib.sha256(script.encode()).digest()).decode(), page)
            self.assertNotIn("<img ", render(data, "markdown", audience))
            cells = list(csv.reader(io.StringIO(render(data, "csv", audience))))
            self.assertEqual(cells[-1][2], "' =2+3")
        self.assertNotIn("differences", json.loads(render(data, "json", "management")))
        self.assertIn("differences", json.loads(render(data)))
