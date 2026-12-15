"""Offline checks for the target-specific test sources and closed probe contracts."""

import ast
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from eoc.compatibility import check
from eoc.runner_contract import inventory
from eoc.runtime_fixture import MODULE, SERIES, TESTS, build, module_version
from eoc.runtime_mapping import mapping_plan
from eoc.runtime_probes import STAGES, probe, validate_records
from eoc.versions import profile


def records():
    rows = []
    for index, (name, state) in enumerate(zip(("Drill", "Press", "Lathe"), ("draft", "active", "retired"), strict=True)):
        rows.append({"row_id": index + 1, "reference": "MAT-02" if index == 1 else "MAT-01",
                     "name": "Matrix " + name, "state": state, "amount": (125.75, 200.25, 0.5)[index],
                     "category": "Matrix Tools", "currency": "USD", "active": index < 2, "category_pk": 1,
                     "company": "Matrix West" if index == 2 else "Matrix East", "company_pk": 2 if index == 2 else 1,
                     "currency_pk": 1, "responsible": "matrix.operator", "responsible_pk": 2})
    return rows


class FixtureContract(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_dialect_by_series(self):
        for version in SERIES:
            with self.subTest(series=version):
                major = int(version[:2])
                path = build(self.root / version, version, 1)
                manifest = ast.literal_eval((path / "__manifest__.py").read_text())
                self.assertEqual(manifest["depends"], ["base"])
                self.assertEqual(manifest["version"], version + ".1.0.0")
                filename = "security/ir.access.csv" if major == 20 else "security/ir.model.access.csv"
                self.assertEqual(manifest["data"], ["security/groups.xml", filename, "views/assets.xml"])
                with (path / filename).open() as stream:
                    rows = list(csv.DictReader(stream))
                groups = ElementTree.parse(path / "security/groups.xml")
                restrictions = groups.findall(".//record[@model='ir.rule']")
                if major == 20:
                    self.assertEqual(rows[0]["operation"], "cru")
                    self.assertEqual(rows[1]["operation"], "crud")
                    self.assertEqual(rows[1]["group_id/id"], "")
                    self.assertIn("company_ids", rows[1]["domain"])
                    self.assertFalse(restrictions)
                else:
                    self.assertEqual(rows[0]["perm_unlink"], "0")
                    self.assertEqual(len(restrictions), 1)
                    self.assertIn("company_ids", restrictions[0].find("field[@name='domain_force']").text)
                views = ElementTree.parse(path / "views/assets.xml")
                tag = "tree" if major <= 17 else "list"
                self.assertIsNotNone(views.find(f".//{tag}"))
                self.assertEqual(views.find(".//field[@name='view_mode']").text, f"{tag},form")
                buttons = views.findall(".//button")
                self.assertEqual({b.get("name") for b in buttons}, {"action_activate", "action_retire"})
                self.assertTrue(all(("attrs" if major == 16 else "invisible") in b.attrib for b in buttons))

    def test_model_security_and_concurrency_variants(self):
        for version in SERIES:
            major = int(version[:2])
            path = build(self.root / version, version, 1)
            model = (path / "asset.py").read_text()
            self.assertIn("UNIQUE(company_id, reference)", model)
            self.assertIn("CHECK(purchase_amount >= 0)", model)
            self.assertIn("models.Constraint" if major >= 19 else "_sql_constraints", model)
            self.assertIn("lock_for_update()" if major >= 19 else "ORDER BY id FOR UPDATE", model)
            self.assertIn("self.check_access(" if major >= 18 else "self.check_access_rule(", model)
            self.assertNotIn(".sudo(", model)

    def test_both_revisions_compile_and_select_real_cases(self):
        for version in SERIES:
            for revision in (1, 2):
                path = build(self.root / version / str(revision), version, revision)
                for file in path.rglob("*.py"):
                    compile(file.read_text(), str(file), "exec")
                test_body = (path / "tests/test_matrix_asset.py").read_text()
                names = [fn.name for fn in ast.walk(ast.parse(test_body))
                         if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_")]
                self.assertCountEqual(TESTS, names)
                self.assertIn('"post_install"', test_body)
                self.assertNotIn("skip", test_body)
                self.assertIn('"group_ids"' if version in ("19.0", "20.0") else '"groups_id"', test_body)

    def test_new_revision_is_additive(self):
        for version in SERIES:
            old = build(self.root / version / "r1", version, 1)
            new = build(self.root / version / "r2", version, 2)
            self.assertNotEqual(module_version(version, 1), module_version(version, 2))
            self.assertEqual((old / "asset.py").read_text(),
                             (new / "asset.py").read_text().replace("    review_note = fields.Char()\n", ""))
            for entry in (old / "security").iterdir():
                self.assertEqual(entry.read_bytes(), (new / entry.relative_to(old)).read_bytes())

    def test_bound_quality_checks_have_no_confirmed_incompatibility(self):
        for version in SERIES:
            folder = self.root / version
            build(folder / "custom-addons", version, 1)
            report = check(folder, version=version, revision=profile(version)["revision"], module=MODULE)
            self.assertEqual(report["evidence_revision"], profile(version)["revision"])
            self.assertEqual(report["runtime_verification"], "NOT RUN")
            self.assertNotIn("CONFIRMED_INCOMPATIBILITY", [r["status"] for r in report["checks"]])
            self.assertIn("company-restriction", [r["check"] for r in report["checks"]
                                                  if r["status"] == "VERIFIED_COMPATIBILITY"])

    def test_exclusive_build_and_invalid_inputs(self):
        for version, rev in (("15.0", 1), ("21.0", 1), ("16.0", 3), ("16.0", True)):
            with self.assertRaises(ValueError):
                build(self.root, version, rev)
        directory = build(self.root, "17.0", 1)
        before = (directory / "__manifest__.py").read_bytes()
        with self.assertRaises(FileExistsError):
            build(self.root, "17.0", 2)
        self.assertEqual(before, (directory / "__manifest__.py").read_bytes())

    def test_program_selection_rejects_unknown_stages_and_extra_fields(self):
        for stage in ("shell", "database", "seed;quit", ""):
            with self.assertRaises(ValueError):
                probe("20.0", stage)
        for payload in ({"db": "other"}, {"password": "short"}, {"password": "X" * 15, "redirect": "invalid"}):
            with self.assertRaises(ValueError):
                probe("20.0", "browser", payload)
        with self.assertRaises(ValueError):
            probe("20.0", "concurrency", {"workers": 20})
        with self.assertRaises(ValueError):
            probe("15.0", "seed")

    def test_probe_programs_are_guarded_and_compile(self):
        for version in SERIES:
            for stage in STAGES:
                data = records() if stage in ("upgrade", "transfer") else None
                payload = {"password": "printable ' quotation"} if stage == "browser" else data
                program = probe(version, stage, payload)
                compile(program, stage, "exec")
                self.assertLess(program.index("re.fullmatch"), program.index('env["ir.module.module"]'))
                self.assertIn("eoc11c_[0-9a-f]{32}_db", program)
                self.assertIn("version != EXPECTED", program)
                self.assertIn("EOC_PROBE ", program)
                self.assertIn("peak_memory_bytes", program)
                self.assertIn("/sys/fs/cgroup/memory.peak", program)
                self.assertNotIn("print(payload", program)
                if stage == "browser":
                    self.assertEqual(program.count("printable"), 1)
                    self.assertIn("browser_company_fixture", program)

    def test_transfer_rejects_ambiguous_relationships_and_incomplete_history(self):
        validate_records(records())
        for key, value in (("row_id", 2), ("state", "active"), ("active", False), ("amount", float("nan")),
                           ("responsible", "unknown"), ("company", "unknown"), ("currency", "invalid"),
                           ("extra", "unknown"), ("currency_pk", True), ("currency_pk", 99), ("company_pk", 2),
                           ("amount", 125.74), ("category_pk", 9), ("responsible_pk", 4)):
            with self.subTest(key=key):
                sample = records()
                sample[0][key] = value
                with self.assertRaises(ValueError):
                    probe("20.0", "transfer", sample)
        for population in ([], records()[:2], [records()[0]] * 3):
            with self.assertRaises(ValueError):
                probe("20.0", "upgrade", population)

    def test_mapping_is_linked_to_both_addons_and_preserves_scratch(self):
        untouched = self.root / "keep"
        untouched.write_bytes(b"untouched")
        for version in SERIES[1:]:
            result = mapping_plan(self.root, version)
            self.assertEqual(result, mapping_plan(self.root, version))
            self.assertEqual(result["runtime_verification"], "NOT RUN")
            self.assertEqual(set(result["target_only"]), {"review_note"})
            self.assertEqual(len(result["fields"]), 9)
            self.assertIn(["RETENTION_REVIEW"], [p["transformation"] for p in result["proposals"]])
            self.assertTrue({"counts", "totals", "relations", "archived", "complete_mapping", "target_default"}
                            <= set(result["required_checks"]))
            self.assertEqual(list(self.root.iterdir()), [untouched])
            self.assertEqual(untouched.read_bytes(), b"untouched")
            with tempfile.TemporaryDirectory() as workspace:
                folder = Path(workspace)
                self.assertEqual(result["source_sha256"], inventory(build(folder / "a", version, 1))["sha256"])
                self.assertEqual(result["target_sha256"], inventory(build(folder / "b", "20.0", 2))["sha256"])

    def test_mapping_rejects_invalid_directions_and_missing_fields(self):
        for source, target in (("15.0", "20.0"), ("19.0", "21.0"), ("20.0", "19.0"), ("19.0", "19.0")):
            with self.assertRaises(ValueError):
                mapping_plan(self.root, source, target)
        with patch("eoc.runtime_mapping.compare", return_value=[]), self.assertRaises(ValueError):
            mapping_plan(self.root, "19.0")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_offline_guidance_covers_identical_addon_inputs(self):
        path = Path(__file__).resolve().parents[1] / "evaluations/phase-11c-guidance.json"
        receipt = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(receipt["runtime_verification"], "NOT RUN")
        self.assertEqual(set(receipt["series"]), set(SERIES))
        for version, entry in receipt["series"].items():
            self.assertEqual(entry["evidence_revision"], profile(version)["revision"])
            self.assertIsNone(entry["observed_revision"])
            for revision in (1, 2):
                report = entry["revisions"][str(revision)]
                addon = build(self.root / version / str(revision), version, revision)
                self.assertEqual(report["sha256"], inventory(addon)["sha256"])
                self.assertLessEqual(report["context"]["estimated_units"], receipt["context_budget"])
                self.assertEqual(report["quality"]["status"], "PASS")
                self.assertEqual(report["static"]["status"], "MISSING_EVIDENCE")
