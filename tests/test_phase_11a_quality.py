"""Phase 11A static compatibility scenarios. No Odoo import, database or network."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.compatibility import (
    CONFIRMED,
    MISSING,
    POTENTIAL,
    UNSUPPORTED,
    VERIFIED,
    check,
)
from eoc.quality import run_quality
from eoc.security_conventions import FIELDS, access_profile, verify_security_design
from eoc.versions import facts, source
from scripts.demonstrate_phase_10 import prepare

SERIES = ("16.0", "17.0", "18.0", "19.0", "20.0")
LEGACY = ("id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
          "read_item,Read,model_example_item,example.group_reader,1,0,0,0\n")
UNIFIED = ("id,name,model_id,group_id/id,operation,domain\n"
           "read_item,Read,example.item,example.group_reader,r,\n"
           'company,Company,example.item,,crud,"[(\'company_id\', \'in\', company_ids)]"\n')
GROUP = '<record id="group_reader" model="res.groups"><field name="name">Reader</field></record>'
RULE = """<record id="company" model="ir.rule">
<field name="model_id" ref="model_example_item"/>
<field name="domain_force">[('company_id', 'in', company_ids)]</field></record>"""
MODEL = """from odoo import fields, models
class Example(models.Model):
    _name = 'example.item'
    company_id = fields.Many2one('res.company')
    title = fields.Char()
"""
INHERIT = """from odoo import models
class Extension(models.Model):
    _inherit = 'purchase.order'
    def run(self):
"""
VIEW = """<odoo><record id="example_view" model="ir.ui.view">
<field name="model">example.item</field><field name="arch" type="xml">{}</field>
</record></odoo>"""


def matches(report, *, symbol=None, name=None):
    return [row["status"] for row in report["checks"] if (not symbol or row["symbol"] == symbol)
            and (not name or row["check"] == name)]


class VersionQualityTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.project = Path(directory.name).resolve()
        self.addon = self.project / "example"
        self.write("__init__.py", "")
        self.manifest()

    def write(self, path, text):
        file = self.addon / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        return file

    def manifest(self, **metadata):
        self.write("__manifest__.py", repr({"name": "Example", **metadata}))

    def access(self, *, unified, groups=GROUP):
        self.write("models.py", MODEL)
        self.write("groups.xml", "<odoo>" + groups + ("" if unified else RULE) + "</odoo>")
        name = "security/ir.access.csv" if unified else "security/ir.model.access.csv"
        self.manifest(data=["groups.xml", name])
        return self.write(name, UNIFIED if unified else LEGACY)

    def test_l_security_access_matrix(self):
        for unified in (True, False):
            access = self.access(unified=unified)
            for series in SERIES:
                with self.subTest(series=series, unified=unified):
                    result = check(self.project, version=series)
                    correct = unified == (series == "20.0")
                    self.assertEqual(result["status"], VERIFIED if correct else CONFIRMED, result["checks"][:2])
                    self.assertEqual(matches(result, name="company-restriction"), [VERIFIED if correct else POTENTIAL])
                    self.assertEqual(result["runtime_verification"], "NOT RUN")
                    self.assertIsNone(result["source_revision"])
                    self.assertEqual(result["evidence_revision"], source(series)["revision"])
            access.unlink()

    def test_security_design_requires_exact_convention(self):
        for series in SERIES:
            revision = source(series)["revision"]
            selected = access_profile(series, "community", revision)
            contract = next(f["value"].copy() for f in facts(series) if f["subject"] == "security.access")
            self.assertEqual({key: selected[key] for key in FIELDS}, {key: contract[key] for key in FIELDS})
            if series == "20.0":
                contract.pop("company_context")
                contract.update(grant_operation="r", restriction_operation="crud",
                                company_domain="[('company_id', 'in', company_ids)]")
            outputs = {"security_design": ["EOC-ACCESS " + json.dumps(contract)]}
            result = verify_security_design(outputs, version=series, edition="community", revision=revision)
            self.assertEqual(result["status"], "PASS", result)
            self.assertEqual(result["runtime_verification"], "NOT RUN")
            self.assertIsNone(access_profile(series, "enterprise", revision))
            self.assertIsNone(access_profile(series, "community", "1" * 40))

    def test_security_rejects_mixed_and_invalid_permissions(self):
        path = self.access(unified=False)
        for file in (LEGACY.replace(",1,0,0,0", ",read,0,0,0"), LEGACY.replace("model_example_item", "example.item"),
                     LEGACY.replace("perm_unlink", "perm_unlink,operation").replace(",1,0,0,0", ",1,0,0,0,r")):
            path.write_text(file)
            self.assertEqual(check(self.project, version="19.0")["status"], CONFIRMED)
        path.unlink()
        path = self.access(unified=True)
        for file in (UNIFIED.replace(",r,", ",ur,"), UNIFIED.replace("company_ids", "allowed_company_ids"),
                     UNIFIED.replace("example.group_reader", "example.missing"), UNIFIED.replace("Read,", ",")):
            path.write_text(file)
            self.assertEqual(check(self.project, version="20.0")["status"], CONFIRMED)

    def test_restriction_does_not_grant_access(self):
        path = self.access(unified=True)
        path.write_text(UNIFIED.replace("read_item,Read,example.item,example.group_reader,r,\n", ""))
        result = check(self.project, version="20.0")
        self.assertEqual(matches(result, name="company-restriction"), [VERIFIED])
        self.assertIn(MISSING, matches(result, name="access-model"))
        path.write_text(UNIFIED.replace(",,crud,", ",example.group_reader,crud,"))
        self.assertEqual(matches(check(self.project, version="20.0"), name="company-restriction"), [POTENTIAL])

    def test_group_fields_and_conditional_record_rules(self):
        self.access(unified=False, groups=GROUP.replace("</record>", '<field name="category_id"/></record>'))
        self.assertEqual(matches(check(self.project, version="18.0"), symbol="security.group"), [VERIFIED])
        self.assertEqual(matches(check(self.project, version="19.0"), symbol="security.group"), [POTENTIAL])
        self.write("groups.xml", "<odoo>" + GROUP + RULE.replace("</record>",
                   '<field name="perm_write" eval="False"/></record>') + "</odoo>")
        self.assertEqual(matches(check(self.project, version="19.0"), name="company-restriction"), [POTENTIAL])
        self.manifest()
        self.assertIn(CONFIRMED, matches(check(self.project, version="19.0"), name="access-loading"))

    def test_unified_xml_restrictions(self):
        self.write("models.py", MODEL)
        self.manifest(data=["security.xml"])
        definition = """<record model="ir.access" id="grant">
         <field name="group_id" ref="group_reader"/>
         <field name="model_id" ref="model_example_item"/>
         <field name="name">Reader grant</field>
         <field name="operation">r</field>
        </record>"""
        restriction = RULE.replace("ir.rule", "ir.access").replace("domain_force", "domain").replace(
            "</record>", '<field name="name">Company restriction</field><field name="operation">crud</field></record>')
        content = "<odoo>" + GROUP + definition + restriction + "</odoo>"
        self.write("security.xml", content)
        self.assertEqual(matches(check(self.project, version="20.0"), name="company-restriction"), [VERIFIED])
        self.assertIn(CONFIRMED, matches(check(self.project, version="19.0"), name="access-schema"))
        self.write("security.xml", content.replace(">crud<", ">r<"))
        self.assertEqual(matches(check(self.project, version="20.0"), name="company-restriction"), [POTENTIAL])

    def test_m_view_conventions_and_action_modes(self):
        self.write("view.xml", VIEW.format('<tree><field name="title" attrs="{}"/></tree>'))
        self.write("action.xml", '<odoo><record model="ir.actions.act_window" id="act">'
                   '<field name="view_mode">tree,form</field></record></odoo>')
        for version in SERIES:
            with self.subTest(version=version):
                report = check(self.project, version=version)
                legacy = version in {"16.0", "17.0"}
                self.assertEqual(matches(report, symbol="views.list"), [VERIFIED if legacy else CONFIRMED])
                self.assertEqual(matches(report, symbol="views.action"), [VERIFIED if legacy else POTENTIAL])
                self.assertEqual(matches(report, symbol="views.modifiers"), [VERIFIED if version == "16.0" else CONFIRMED])
        self.write("view.xml", VIEW.format('<list/>'))
        self.assertEqual(matches(check(self.project, version="17.0"), symbol="views.list"), [CONFIRMED])

    def test_qweb_and_javascript_literals_are_not_backend_declarations(self):
        self.write("template.xml", '<templates><t t-name="example.Sample"><tree attrs="{}"/></t></templates>')
        self.write("patch.js", """import {patch as apply} from '@web/core/utils/patch';
            // apply(target, {fake: false})
            const value = "apply(target, {})";
            apply(target.prototype, 'example.feature', {example: true});
        """)
        for version in ("16.0", "20.0"):
            report = check(self.project, version=version)
            self.assertFalse(matches(report, symbol="views.list"))
            self.assertEqual(matches(report, symbol="javascript.patch"), [VERIFIED if version == "16.0" else POTENTIAL])
            self.assertIn(UNSUPPORTED, matches(report, name="view-reference"))

    def test_n_orm_signatures_and_known_field_declarations(self):
        self.write("models.py", INHERIT + """
        self.search([], count=True)
        self._read_group([], fields=[], groupby=[])
        self.read_group([], fields=[], groupby=[])
        self.search_fetch([], [])
        self.check_access_rights("read")
""")
        for version in SERIES:
            with self.subTest(version=version):
                report = check(self.project, version=version)
                for subject in ("orm.search", "orm.group_private"):
                    self.assertEqual(matches(report, symbol=subject), [VERIFIED if version == "16.0" else POTENTIAL])
                for subject in ("orm.read_group", "orm.check_access_rights"):
                    self.assertEqual(matches(report, symbol=subject), [POTENTIAL if version == "20.0" else VERIFIED])
                self.assertEqual(matches(report, symbol="orm.search_fetch"), [POTENTIAL if version == "16.0" else VERIFIED])
        self.write("models.py", MODEL + '    total = fields.Float(compute="_missing")\n')
        report = check(self.project, version="18.0")
        self.assertEqual(matches(report, symbol="fields.compute"), [VERIFIED])
        self.assertEqual(matches(report, name="orm-depends"), [MISSING])

    def test_u_unverified_api_claim_and_local_override(self):
        self.write("models.py", INHERIT + "        self.future_method()\n")
        result = check(self.project, version="20.0")
        self.assertEqual(matches(result, symbol="orm.future_method"), [MISSING])
        self.assertEqual(result["status"], MISSING)
        self.write("models.py", INHERIT + "        self.future_method()\n    def future_method(self): pass\n")
        self.assertEqual(check(self.project, version="20.0")["status"], VERIFIED)
        self.write("models.py", INHERIT.replace("purchase.order", "unseen.target") + "        pass\n")
        self.assertEqual(check(self.project, version="20.0")["status"], MISSING)

    def test_test_conventions(self):
        self.write("tests/test_case.py", "from odoo.tests.common import SavepointCase, TransactionCase\n")
        for version in SERIES:
            report = check(self.project, version=version)
            self.assertEqual(matches(report, symbol="testing.transaction"), [VERIFIED])
            self.assertEqual(matches(report, symbol="testing.savepoint"), [VERIFIED if version == "16.0" else POTENTIAL])

    def test_v_gate_and_cache_isolation(self):
        self.access(unified=False)
        self.write("view.xml", VIEW.format("<tree/>"))

        def run(version, **kwargs):
            return run_quality(self.project, version=version, module="example", persist=True, **kwargs)
        legacy = run("17.0")
        self.assertFalse(legacy["blocking"])
        self.assertGreater(run("17.0")["metrics"]["cache_hits"], 0)
        self.assertNotIn("EOC-V20-001", json.dumps(legacy))
        current = run("20.0")
        self.assertEqual(current["metrics"]["cache_hits"], 0)
        self.assertNotEqual(legacy["fingerprint"], current["fingerprint"])
        self.assertTrue(current["blocking"])
        self.assertTrue(any(r.get("compatibility_status") == CONFIRMED and r["symbol"] == "views.list"
                            for r in current["results"]))
        for opts in ({"revision": "0" * 40}, {"edition": "enterprise"}):
            result = run("17.0", **opts)
            self.assertEqual(result["metrics"]["cache_hits"], 0)
            self.assertIsNone(result["scope"]["evidence_revision"])
            self.assertFalse(any(r.get("symbol") == "views.list" for r in result["results"]))

    def test_missing_scope_unsupported_targets_and_no_writes(self):
        before = set(self.project.rglob("*"))
        self.assertEqual(check(self.project, version="19.0", module="missing")["status"], MISSING)
        self.assertEqual(check(self.project, version="19.0", edition="enterprise")["status"], MISSING)
        self.assertEqual(check(self.project, version="19.0", revision="b" * 40)["status"], MISSING)
        for version in ("15.0", "99.0"):
            self.assertEqual(check(self.project, version=version)["status"], UNSUPPORTED)
            rows = run_quality(self.project, version=version, module="example")["results"]
            self.assertEqual({r["compatibility_status"] for r in rows if "compatibility_status" in r}, {UNSUPPORTED})
        self.assertEqual(check(self.project, version="16.0")["status"], VERIFIED)
        with self.assertRaises(ValueError):
            check(self.project, version="16.0", module="../example")
        self.assertEqual(set(self.project.rglob("*")), before)

    def test_manifest_and_phase_10_warning_diagnosis(self):
        prepare(self.project)
        initial = run_quality(self.project, module="purchase")
        self.assertEqual(sorted(r["check_id"] for r in initial["results"] if r["status"] == "WARNING"),
                         ["access-model", "manifest-dependency"])
        self.manifest(depends=["unseen"], version="18.0.1.0.0")
        result = check(self.project, version="19.0", module="example")
        self.assertIn(POTENTIAL, matches(result, name="manifest"))
        self.assertEqual(matches(result, name="manifest-dependency"), [MISSING])
        self.manifest(depends=["base"])
        self.write("../base/__manifest__.py", '{"name": "Synthetic dependency"}')
        self.assertEqual(check(self.project, version="19.0", module="example")["status"], VERIFIED)
