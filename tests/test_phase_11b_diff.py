"""Static analysis fixtures. No addon imports or registry required."""

import hashlib
import json
import unittest
from pathlib import Path

from eoc.migration_diff import compare, compare_facts, enrich
from eoc.migration_snapshot import FIELDS, _inventory, reference
from eoc.source_parsers import parse_source


def fixture(files, *, complete=True, origins=None, edition="community"):
    """Represent the exact set of declarations in a small synthetic comparison."""
    rows = []
    for path, text in sorted(files.items()):
        module = path.split("/")[0]
        data = text.encode()
        records, _ = parse_source(path, data, module)
        for row in records:
            evidence = {"origin": (origins or {}).get(module, "community"),
                        "line_start": row.get("line_start"), "fingerprint": hashlib.sha256(data).hexdigest()}
            rows.append(dict(row, module=module, path=path, evidence=evidence, source="local"))
    enriched = enrich(rows, lambda _source, path: files[path].encode())
    return {"version": "19.0", "edition": edition, "revision": None, "dirty": None,
            "coverage": {"complete": complete}, "modules": _inventory(rows),
            "rows": [{k: row[k] for k in FIELDS if k in row} for row in enriched]}


def select(rows, kind, name, module=None):
    return next(r for r in rows if r["kind"] == kind and r["name"] == name and
                (module is None or r["module"] == module))


def records(fields, **kwargs):
    return fixture({"sample/model.py": "from odoo import models, fields, api\nclass Sample(models.Model):\n    _name = 'x.sample'\n" +
                    "".join(f"    {line}\n" for line in fields)}, **kwargs)


def sample(version, edition="community"):
    return reference(Path.cwd(), {"source": {"version": version, "edition": edition, "reference": True}}, "source")


OLD_FIELDS = ["fee = fields.Integer(store=True)", "code = fields.Char()",
              "item = fields.Char()", "visible = fields.Boolean()"]
NEW_FIELDS = ["amount = fields.Integer(oldname='fee', store=True)", "codes = fields.Char()",
              "item = fields.Integer()", "visible = fields.Boolean()"]


def addon(name, *models):
    return {f"{name}/__manifest__.py": "{'depends': ['base']}",
            f"{name}/models.py": "from odoo import models, fields\n" + "".join(
                f"class M{i}(models.Model):\n    _name = 'x.{model}'\n    code = fields.Char()\n"
                for i, model in enumerate(models))}


class ComparisonTests(unittest.TestCase):
    def test_no_change_and_no_execution(self):
        code = "from odoo import fields\nraise RuntimeError()\nclass X:\n    _name = 'x'\n    lab = fields.Integer()"
        a = fixture({"x/model.py": code})
        b = fixture({"x/model.py": "# shifted source\n" + code})
        row = select(compare(a, b), "field", "lab")
        self.assertEqual("UNCHANGED", row["status"])
        self.assertEqual(["NO_CHANGE_REQUIRED"], row["implications"])
        self.assertNotEqual(row["before"]["line_start"], row["after"]["line_start"])

    def test_changed_file_refused(self):
        with self.assertRaisesRegex(ValueError, "changed after indexing"):
            enrich(records(OLD_FIELDS)["rows"], lambda _src, _path: b"redacted")

    def test_manifest_dependencies_order_assets_and_installability(self):
        before = {"depends": ["sale"], "data": ["first.xml", "second.xml"], "installable": True,
                  "assets": {"web.assets_backend": ["x/static/app.js"]}}
        after = {"depends": ["account"], "data": ["second.xml", "first.xml"], "installable": False,
                 "assets": {"web.assets_backend": ["x/static/ui.js"]}, "external_dependencies": {"python": ["lxml"]}}
        a, b = (fixture({"x/__manifest__.py": str(d)}) for d in (before, after))
        changes = select(compare(a, b), "module", "x")["changes"]
        self.assertEqual(set(changes), {"depends", "installable", "data", "assets", "external_dependencies"})
        self.assertEqual(after["data"], changes["data"]["after"])

    def test_split_merge_and_module_rename(self):
        joined = fixture(addon("combined", "item", "order"))
        split = fixture({**addon("first", "item"), **addon("second", "order")})
        edge = select(compare(joined, split), "module", "combined")
        self.assertEqual("SPLIT_CANDIDATE", edge["status"])
        self.assertEqual(["first", "second"], [r["module"] for r in edge["candidates"]])
        self.assertEqual("MERGE_CANDIDATE", select(compare(split, joined), "module", "first")["status"])
        renamed = fixture(addon("third", "item", "order"))
        self.assertEqual("RENAME_CANDIDATE", select(compare(joined, renamed), "module", "combined")["status"])

    def test_coverage_and_provenance(self):
        source = fixture(addon("core", "item"))
        for a, b, status in ((source, fixture({}, complete=False), "UNVERIFIED"),
                             (fixture({}, complete=False), source, "UNVERIFIED"),
                             (source, fixture({}), "REMOVED"), (fixture({}), source, "ADDED")):
            self.assertEqual(status, select(compare(a, b), "module", "core")["status"])
        custom = fixture(addon("core", "item"), origins={"core": "custom"})
        self.assertEqual({"UNVERIFIED", "ADDED"}, {r["status"] for r in compare(custom, source)})
        restricted = fixture(addon("core", "item"), origins={"core": "enterprise"}, edition="enterprise")
        self.assertEqual("EDITION_RESTRICTED", select(compare(source, restricted), "module", "core")["status"])
        self.assertEqual("EDITION_RESTRICTED", select(compare(restricted, fixture({})), "module", "core")["status"])

    def test_model_declarations_and_inheritance(self):
        a = records(["_table = 'orders'", "_description = 'private customer text'", "_order = 'id'",
                     "_check_company_auto = True", "_inherit = ['x.thread']", "_sql_constraints = []"])
        b = records(["_table = 'items'", "_description = 'other text'", "_order = 'name'",
                     "_check_company_auto = False", "_inherits = {'x.thread': 'thread_id'}"])
        model = select(compare(a, b), "model", "x.sample")
        self.assertTrue({"_table", "_description", "_order", "_check_company_auto", "inherits", "delegates",
                         "inheritance", "_sql_constraints"} <= model["changes"].keys())
        self.assertNotIn("private customer text", json.dumps(model))
        self.assertIn("RELATION_REMAPPING", model["implications"])

    def test_model_rename_needs_binding(self):
        raw = "class X:\n    _name = 'x.before'\n    _table = 'same_table'"
        a, b = (fixture({"x/a.py": text}) for text in (raw, raw.replace("x.before", "x.after")))
        model = select(compare(a, b), "model", "x.before")
        self.assertEqual(("RENAME_CANDIDATE", "x.after", "LOW"),
                         (model["status"], model["candidate"], model["confidence"]))

    def test_field_declarations_and_private_values(self):
        a = records([("value = fields.Many2one('x.old', required=False, store=True, related='order.name', "
                     "default='private default', domain=[('code', '=', 'private operand')])"),
                     "state = fields.Selection([('old', 'Private label')])"])
        b = records([("value = fields.Many2one('x.new', required=True, store=False, readonly=True, "
                     "tracking=True, groups='x.group', related='order.title', compute='_read', inverse='_write', "
                     "search='_find', company_dependent=True, check_company=True, currency_field='currency_id')"),
                     "state = fields.Selection([('new', 'Changed')])"])
        rows = compare(a, b)
        row = select(rows, "field", "value")
        self.assertTrue({"comodel", "required", "store", "related", "default", "domain", "readonly", "tracking",
                         "groups", "company_dependent", "check_company", "currency_field", "inverse", "search",
                         "compute"} <= row["changes"].keys())
        self.assertTrue({"RELATION_REMAPPING", "RECOMPUTE_REVIEW", "REQUIRED_VALUE_BACKFILL_REVIEW",
                         "DATA_LOSS_RISK"} <= set(row["implications"]))
        self.assertIn("SELECTION_MAPPING", select(rows, "field", "state")["implications"])
        self.assertNotIn("private", json.dumps(rows).lower())

    def test_ambiguous_and_false_rename(self):
        a = records(["key = fields.Char(related='item.code')", "name = fields.Char()"])
        b = records(["first = fields.Char(related='item.code')", "second = fields.Char(related='item.code')",
                     "names = fields.Char()"])
        self.assertNotIn("RENAME_CANDIDATE", {r["status"] for r in compare(a, b)})
        candidate = select(compare(records(OLD_FIELDS), records(NEW_FIELDS)), "field", "fee")
        self.assertEqual({"before": "fee", "after": "amount"}, candidate["changes"]["name"])

    def test_methods_callers_tests_and_overrides(self):
        files = {"order/model.py": """from odoo import api, models
class Order(models.Model):
    _name = 'x.sale'
    @api.depends('code')
    def run(self, flag=True):
        return super().run() or self.code
""", "local/model.py": """class Local:
    _inherit = 'x.sale'
    def run(self): return super().run()
""", "local/tests/test_order.py": """class TestOrder:
    def test_call(self): self.env['x.sale'].run()
"""}
        a = fixture(files, origins={"local": "custom"})
        b = fixture({"order/model.py": """from odoo import api, models
class Order(models.Model):
    _name = 'x.sale'
    @api.model
    def run(self, mode='private option'):
        return self.env['x.other'].lookup()
"""})
        row = select(compare(a, b), "method", "run", "order")
        self.assertTrue({"signature", "decorators", "defaults", "returns", "super_calls", "references"}
                        <= row["changes"].keys())
        self.assertFalse(row["behavior_verified"])
        self.assertEqual("API_COMPATIBILITY_RISK", row["assessment"])
        self.assertEqual(["local"], row["affected_modules"])
        self.assertEqual({"method", "test"}, {r["kind"] for r in row["callers"]})
        self.assertEqual(2, len(row["observed_override_change"]["before"]))
        self.assertNotIn("private option", json.dumps(row))

    def test_method_body_and_rename(self):
        a = records(["def validate(self): return self.code", "def token(self): return True"])
        b = records(["def check(self): return self.code", "def item(self): return True"])
        rows = compare(a, b)
        self.assertEqual("check", select(rows, "method", "validate")["candidate"])
        self.assertEqual("REMOVED", select(rows, "method", "token")["status"])
        changed = compare(a, records(["def validate(self): return self.total"]))
        self.assertEqual("POTENTIAL_BEHAVIOR_CHANGE", select(changed, "method", "validate")["assessment"])


    def test_view_and_missing_bindings(self):
        xml = """<odoo>
<record id="verify" model="ir.ui.view">
  <field name="model">x.sale</field>
  <field name="inherit_id" ref="x.parent"/>
  <field name="arch" type="xml">
    <xpath expr="//field[@name='code']" position="before">
      <field name="lab" attrs="{}" groups="x.buyer" />
      <button name="run" type="object" />
    </xpath>
  </field>
</record>
<record id="show" model="ir.actions.act_window">
  <field name="res_model">x.sale</field>
  <field name="view_mode">tree,form</field>
</record>
<menuitem id="menu" action="show" groups="x.buyer" />
</odoo>"""
        a = fixture({"x/view.xml": xml})
        b = fixture({"x/view.xml": xml.replace("x.buyer", "x.manager").replace("tree", "list").replace(
            "before", "after").replace("x.sale", "x.order").replace('name="run"', 'name="save"')})
        b["version"], b["revision"] = "20.0", sample("20.0")["revision"]
        rows = compare(a, b)
        view = select(rows, "xml", "x.verify")
        self.assertTrue({"xpaths", "buttons", "groups", "modifiers", "definition"} <= view["changes"].keys())
        self.assertEqual({"parent", "field", "button_method", "syntax_review"},
                         {item["kind"] for item in view["unresolved_target_references"]})
        self.assertIn("view_mode", select(rows, "xml", "x.show")["changes"])
        self.assertIn("groups", select(rows, "xml", "x.menu")["changes"])
        parent = """<record id="parent" model="ir.ui.view"><field name="model">x.sale</field>
          <field name="arch" type="xml"><form><field name="other"/></form></field></record>"""
        c = fixture({"x/view.xml": xml.replace("<odoo>", "<odoo>" + parent)})
        gaps = select(compare(a, c), "xml", "x.verify")["unresolved_target_references"]
        self.assertIn({"kind": "xpath_field", "name": "code"}, gaps)

    def test_external_id_candidate(self):
        xml = '<odoo><menuitem id="previous" action="x.show" groups="x.buyer" /></odoo>'
        a, b = (fixture({"x/view.xml": s}) for s in (xml, xml.replace("previous", "current")))
        row = select(compare(a, b), "xml", "x.previous")
        self.assertEqual(("RENAME_CANDIDATE", "x.current"), (row["status"], row["candidate"]))

    def test_access_incident_schema_and_record_rule(self):
        old = ("id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
               "access,buyer,model_x_sale,x.buyer,1,0,0,0")
        new = ("id,name,model_id,group_id/id,operation,domain\n"
               "access,buyer,x.sale,x.approver,ru,[]")
        rule = """<odoo><record id="company" model="ir.rule"><field name="model_id" ref="model_x_sale"/>
          <field name="domain_force">[('company_id','=',False)]</field></record></odoo>"""
        a = fixture({"x/security/ir.model.access.csv": old, "x/rule.xml": rule})
        b = fixture({"x/security/ir.access.csv": new, "x/rule.xml": rule.replace("False", "'private'")})
        rows = compare(a, b)
        access = select(rows, "security", "x.access")
        self.assertTrue({"record_model", "declaration_file", "columns", "operations", "group"}
                        <= access["changes"].keys())
        self.assertIn("domain_digest", select(rows, "security", "x.company")["changes"])
        self.assertNotIn("private", json.dumps(rows))

    def test_security_comparison_requires_exact_revision_in_both_directions(self):
        new = sample("20.0")
        for version in ("16.0", "17.0", "18.0", "19.0"):
            old = sample(version)
            row = select(compare_facts(old, new), "security", "security.model")
            self.assertEqual({"before": "ir.model.access", "after": "ir.access"}, row["changes"]["value"])
            self.assertEqual(old["revision"], row["before"]["revision"])
            self.assertEqual(new["revision"], row["after"]["revision"])
            reverse = select(compare_facts(new, old), "security", "security.model")
            self.assertEqual("ir.model.access", reverse["changes"]["value"]["after"])
        self.assertEqual([], compare_facts(old, {**new, "dirty": True}))
        self.assertEqual([], compare_facts({**old, "revision": "a" * 40}, new))
        self.assertEqual([], compare_facts(old, sample("20.0", "enterprise")))

    def test_frontend_heuristics_and_qweb(self):
        js = """import { patch } from "@web/core/utils/patch";
import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
class Edit extends Component { static template = "x.Edit" }
patch(Edit.prototype, 'name', {});
registry.category("services").add("order", {});
registry.category("actions").add("client", Edit);
"""
        qweb = '<templates><t t-name="x.Edit"><div>private label</div></t></templates>'
        path = "x/static/tests/check.test.js"
        a = fixture({path: js, "x/template.xml": qweb})
        b = fixture({path: js.replace("'name', ", "").replace("x.Edit", "x.Other").replace("order", "item"),
                     "x/template.xml": qweb.replace("private", "updated")})
        rows = compare(a, b)
        patch = select(rows, "frontend", "Edit.prototype")
        self.assertEqual("LOW", patch["confidence"])
        self.assertEqual("named", patch["changes"]["patch_style"]["before"])
        self.assertIn("template", select(rows, "frontend", "Edit")["changes"])
        self.assertIn("template_span", select(rows, "xml", "x.Edit")["changes"])
        self.assertIn("content", select(rows, "frontend", path)["changes"])
        self.assertTrue(select(a["rows"], "js_module", path)["traits"]["test"])
        self.assertEqual("REMOVED", select(rows, "frontend", "order")["status"])
        self.assertTrue(any(r["declaration"] == "action" and r["kind"] == "frontend" for r in rows))
        self.assertNotIn("private label", json.dumps(rows))

