"""Build only the allowlisted, synthetic asset register in a fresh workspace."""

from pathlib import Path

from .platform_support import redirected
from .versions import facts

MODULE = "eoc_matrix_asset"
MODEL = "eoc.matrix.asset"
SERIES = ("20.0", "19.0", "18.0", "17.0", "16.0")
TESTS = (
    "test_registered", "test_draft_defaults", "test_authorized_lifecycle", "test_invalid_lifecycle",
    "test_negative_amount", "test_duplicate_scope", "test_company_domains", "test_company_switch",
    "test_immutable_company", "test_unauthorized", "test_delete_denied", "test_revision",
)


def conventions(version):
    """Resolve these conventions from the reviewed exact Community profiles only."""
    if version not in SERIES:
        raise ValueError("Unsupported matrix fixture version.")
    rows = {fact["subject"]: fact["value"] for fact in facts(version)}
    return {"rows": rows["views.list"], "mode": rows["views.action"],
            "legacy": rows["views.modifiers"] == "attrs", "access": rows["security.access"],
            "groups": rows["security.user_groups"], "major": int(version[:2])}


def module_version(version, revision):
    if version not in SERIES or type(revision) is not int or revision not in (1, 2):
        raise ValueError("Select a supported series and fixture revision 1 or 2.")
    return f"{version}.1.{revision - 1}.0"


_GROUP = """<odoo>
  <record model="res.groups" id="group_asset">
    <field name="name">Matrix Asset Operator</field>
    <field name="implied_ids" eval="[(4, ref('base.group_user'))]"/>
  </record>
"""
_RULE = """  <record model="ir.rule" id="rule_asset">
    <field name="name">Matrix companies</field>
    <field name="model_id" ref="model_eoc_matrix_asset"/>
    <field name="domain_force">[('company_id', 'in', company_ids)]</field>
  </record>
"""
_LEGACY = "asset_user,Matrix operator,model_eoc_matrix_asset,eoc_matrix_asset.group_asset,1,1,1,0\n"
_UNIFIED = """asset_user,Matrix operator,eoc.matrix.asset,eoc_matrix_asset.group_asset,cru,
asset_scope,Matrix companies,eoc.matrix.asset,,crud,"[('company_id', 'in', company_ids)]"
"""

_MODEL = '''from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class MatrixAsset(models.Model):
    _name = "eoc.matrix.asset"
    _description = "Matrix Asset"
    _check_company_auto = True

    reference = fields.Char(required=True)
    name = fields.Char(required=True)
    category_id = fields.Many2one("res.partner.category", ondelete="restrict")
    purchase_amount = fields.Monetary(currency_field="currency_id", required=True, default=0)
    currency_id = fields.Many2one("res.currency", required=True, default=lambda self: self.env.company.currency_id)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    responsible_id = fields.Many2one("res.users", check_company=True, default=lambda self: self.env.user)
    active = fields.Boolean(default=True)
    state = fields.Selection([("draft", "Draft"), ("active", "Active"), ("retired", "Retired")],
                             default="draft", required=True)
@EXTRA@
@CONSTRAINTS@
    @api.model_create_multi
    def create(self, values):
        defaults = self.default_get(["state", "company_id", "purchase_amount"])
        for vals in values:
            effective = dict(defaults, **vals)
            if effective.get("company_id") not in self.env.companies.ids:
                raise AccessError(_("Choose an allowed company."))
            if effective.get("state") != "draft":
                raise ValidationError(_("Create assets in draft."))
            if float(effective.get("purchase_amount") or 0) < 0:
                raise ValidationError(_("The amount cannot be negative."))
        return super().create(values)

    def write(self, vals):
        if {"state", "company_id"} & vals.keys():
@ACCESS@
        if float(vals.get("purchase_amount") or 0) < 0:
            raise ValidationError(_("The amount cannot be negative."))
        if "company_id" in vals and any(row.company_id.id != vals["company_id"] for row in self):
            raise ValidationError(_("The company cannot change."))
        if self and "state" in vals:
@LOCK@
            self.invalidate_recordset(["state"])
            transitions = {"draft": "active", "active": "retired"}
            if not vals["state"] or any(transitions.get(row.state) != vals["state"] for row in self):
                raise ValidationError(_("Invalid asset transition."))
        return super().write(vals)

    def action_activate(self):
        return self.write({"state": "active"})

    def action_retire(self):
        return self.write({"state": "retired"})
'''

_SQL = '''    _sql_constraints = [
        ("reference_company", "UNIQUE(company_id, reference)", "Duplicate reference for this company."),
        ("valid_amount", "CHECK(purchase_amount >= 0)", "The amount cannot be negative."),
    ]
'''
_CONSTRAINTS = '''    _reference_company = models.Constraint(
        "UNIQUE(company_id, reference)", "Duplicate reference for this company.",
    )
    _valid_amount = models.Constraint("CHECK(purchase_amount >= 0)", "The amount cannot be negative.")
'''
_LOCK = '''            self.flush_recordset(["state"])
            self.env.cr.execute(
                "SELECT id FROM eoc_matrix_asset WHERE id IN %s ORDER BY id FOR UPDATE", (tuple(self.ids),)
            )'''


def _model(major, revision):
    lock = '            for row in self.sorted("id"):\n                row.lock_for_update()'
    acl = '            self.check_access_rights("write")\n            self.check_access_rule("write")'
    return (_MODEL.replace("@EXTRA@", "    review_note = fields.Char()\n" if revision == 2 else "")
            .replace("@CONSTRAINTS@", _CONSTRAINTS if major >= 19 else _SQL)
            .replace("@ACCESS@", '            self.check_access("write")' if major >= 18 else acl)
            .replace("@LOCK@", lock if major >= 19 else _LOCK))


def _views(profile, revision):
    tag = profile["rows"]

    def visible(state):
        if profile["legacy"]:
            return f"""attrs="{{'invisible': [('state','!=','{state}')]}}" """
        return f"""invisible="state != '{state}'" """

    extra = '<field name="review_note"/>' if revision == 2 else ""
    return f"""<odoo>
  <record model="ir.ui.view" id="view_asset_list">
    <field name="name">eoc.matrix.asset.rows</field><field name="model">eoc.matrix.asset</field>
    <field name="arch" type="xml"><{tag}>
      <field name="reference"/><field name="name"/><field name="purchase_amount"/>
      <field name="currency_id"/><field name="company_id"/><field name="state"/>
    </{tag}></field>
  </record>
  <record model="ir.ui.view" id="view_asset_form">
    <field name="name">eoc.matrix.asset.form</field><field name="model">eoc.matrix.asset</field>
    <field name="arch" type="xml"><form string="Matrix Asset">
      <header>
        <button name="action_activate" type="object" string="Activate" {visible("draft")}/>
        <button name="action_retire" type="object" string="Retire" {visible("active")}/>
        <field name="state" widget="statusbar" readonly="1"/>
      </header>
      <sheet><group>
        <field name="reference"/><field name="name"/><field name="category_id"/>
        <field name="purchase_amount"/><field name="currency_id"/>
        <field name="company_id"/><field name="responsible_id"/>{extra}
      </group></sheet>
    </form></field>
  </record>
  <record model="ir.ui.view" id="view_asset_search">
    <field name="name">eoc.matrix.asset.search</field><field name="model">eoc.matrix.asset</field>
    <field name="arch" type="xml"><search>
      <field name="reference"/><field name="name"/>
      <filter name="draft" string="Draft" domain="[('state','=','draft')]"/>
    </search></field>
  </record>
  <record model="ir.actions.act_window" id="action_assets">
    <field name="name">Matrix Assets</field><field name="res_model">eoc.matrix.asset</field>
    <field name="view_mode">{profile["mode"]}</field>
    <field name="view_id" ref="view_asset_list"/>
    <field name="search_view_id" ref="view_asset_search"/>
  </record>
  <menuitem id="menu_assets" name="Matrix Assets" action="action_assets" groups="eoc_matrix_asset.group_asset"/>
</odoo>
"""


_TESTS = '''from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase, tagged
from odoo.tools import mute_logger
from psycopg2 import IntegrityError


@tagged("post_install", "-at_install")
class TestMatrixAsset(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.east, cls.west = cls.env["res.company"].create([{"name": "Case East"}, {"name": "Case West"}])
        internal = cls.env.ref("base.group_user")
        group = internal | cls.env.ref("eoc_matrix_asset.group_asset")
        companies = cls.east | cls.west

        def user(login, groups, allowed):
            return cls.env["res.users"].with_context(no_reset_password=True).create({
                "name": login, "login": login, "company_id": allowed[0].id,
                "company_ids": [Command.set(allowed.ids)], "@GROUPS@": [Command.set(groups.ids)],
            })

        cls.operator = user("case.operator", group, companies)
        cls.outsider = user("case.denied", internal, cls.east)
        cls.model = cls.env["eoc.matrix.asset"].with_user(cls.operator)
        cls.a = cls.model.with_context(allowed_company_ids=cls.east.ids)
        cls.b = cls.model.with_context(allowed_company_ids=cls.west.ids)
        cls.asset = cls.a.create({"name": "Drill", "reference": "A-01"})

    def test_registered(self):
        for name in ("view_asset_list", "view_asset_form", "view_asset_search", "action_assets", "menu_assets"):
            self.assertTrue(self.env.ref("eoc_matrix_asset." + name).exists())
        self.assertEqual(self.env.ref("eoc_matrix_asset.action_assets").view_mode, "@MODE@")

    def test_draft_defaults(self):
        self.assertEqual(self.asset.state, "draft")
        self.assertEqual(self.asset.company_id, self.east)
        self.assertEqual(self.asset.responsible_id, self.operator)
        self.assertEqual(self.asset.currency_id, self.east.currency_id)

    def test_authorized_lifecycle(self):
        self.assertFalse(self.a.env.su)
        self.asset.write({"purchase_amount": 12.50})
        self.assertEqual(self.asset.purchase_amount, 12.50)
        self.assertTrue(self.asset.action_activate())
        self.assertEqual(self.asset.state, "active")
        self.assertTrue(self.asset.action_retire())
        self.assertEqual(self.asset.state, "retired")
        with self.assertRaises(ValidationError):
            self.asset.action_activate()
        self.assertEqual(self.asset.state, "retired")

    def test_invalid_lifecycle(self):
        with self.assertRaises(ValidationError):
            self.asset.action_retire()
        with self.assertRaises(ValidationError):
            self.a.with_context(default_state="active").create({"name": "Mill", "reference": "X-01"})
        self.assertEqual(self.asset.state, "draft")

    def test_negative_amount(self):
        with self.assertRaises(ValidationError):
            self.a.create({"name": "Mill", "reference": "X-02", "purchase_amount": -1.00})
        with self.assertRaises(ValidationError):
            self.asset.write({"purchase_amount": -0.001})
        self.assertEqual(self.asset.purchase_amount, 0.0)

    def test_duplicate_scope(self):
        vals = {"name": "Duplicate", "reference": "A-01"}
        with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"), self.env.cr.savepoint():
            self.a.create(vals).flush_recordset()
        alternate = self.b.create(dict(vals))
        self.assertEqual(alternate.reference, self.asset.reference)
        self.assertNotEqual(alternate.company_id, self.asset.company_id)

    def test_company_domains(self):
        west = self.b.create({"name": "West", "reference": "B-02"})
        self.assertFalse(self.a.search([("id", "=", west.id)]))
        with self.assertRaises(AccessError):
            self.a.browse(west.id).read(["name"])
        with self.assertRaises(AccessError):
            self.a.browse(west.id).write({"name": "Denied"})
        with self.assertRaises(AccessError):
            self.a.create({"name": "West", "reference": "B-03", "company_id": self.west.id})
        self.assertEqual(west.name, "West")

    def test_company_switch(self):
        west = self.b.create({"name": "Company asset", "reference": "W-01"})
        both = self.model.with_context(allowed_company_ids=[self.west.id, self.east.id])
        self.assertEqual(both.env.company, self.west)
        self.assertEqual(both.search_count([("id", "in", [west.id, self.asset.id])]), 2)
        self.assertFalse(self.b.search([("id", "=", self.asset.id)]))

    def test_immutable_company(self):
        with self.assertRaises(ValidationError):
            self.asset.with_context(allowed_company_ids=[self.east.id, self.west.id]).write({"company_id": self.west.id})
        self.assertEqual(self.asset.company_id, self.east)

    def test_unauthorized(self):
        denied = self.a.with_user(self.outsider)
        with self.assertRaises(AccessError):
            denied.browse(self.asset.id).read(["name"])
        with self.assertRaises(AccessError):
            denied.create({"name": "Denied", "reference": "DENY"})
        with self.assertRaises(AccessError):
            denied.browse(self.asset.id).write({"name": "Denied"})

    def test_delete_denied(self):
        with self.assertRaises(AccessError):
            self.asset.unlink()
        self.assertTrue(self.asset.exists())

    def test_revision(self):
@REVISION@
'''


def build(root: Path, version: str, revision: int) -> Path:
    """Create a fresh addon. Consumers must snapshot and review it before execution."""
    release = module_version(version, revision)
    profile = conventions(version)
    spec = profile["access"]
    unified = spec["access_model"] == "ir.access"
    second = '''        self.asset.write({"review_note": "Reviewed"})
        self.assertEqual(self.asset.review_note, "Reviewed")'''
    first = '        self.assertNotIn("review_note", self.asset._fields)'
    manifest = {"name": "EOC Matrix Assets", "version": release, "license": "LGPL-3", "author": "EOC",
                "summary": "Disposable company asset fixture", "application": True, "depends": ["base"],
                "data": ["security/groups.xml", spec["file"], "views/assets.xml"]}
    files = {
        "__init__.py": "from . import asset as asset\n",
        "__manifest__.py": repr(manifest) + "\n",
        "asset.py": _model(profile["major"], revision),
        "security/groups.xml": _GROUP + ("" if unified else _RULE) + "</odoo>\n",
        spec["file"]: ",".join(spec["headers"]) + "\n" + (_UNIFIED if unified else _LEGACY),
        "views/assets.xml": _views(profile, revision),
        "tests/__init__.py": "from . import test_matrix_asset as test_matrix_asset\n",
        "tests/test_matrix_asset.py": (_TESTS.replace("@GROUPS@", profile["groups"]).replace("@MODE@", profile["mode"])
                                       .replace("@REVISION@", second if revision == 2 else first)),
    }
    if redirected(root):
        raise ValueError("Use a regular fixture directory.")
    dest = root / MODULE
    dest.mkdir(parents=True)
    for name, data in files.items():
        path = dest / name
        path.parent.mkdir(exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(data)
    return dest
