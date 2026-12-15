"""Static source cases with synthetic Odoo declarations and no runtime dependencies."""

from __future__ import annotations

import json
import textwrap
import unittest

from eoc.source_parsers import parse_source


def parse(path: str, text: str | bytes) -> tuple[list[dict], list[dict]]:
    data = textwrap.dedent(text).lstrip("\n").encode() if isinstance(text, str) else text
    return parse_source(path, data, "sample")


def find(rows: list[dict], kind: str, name: str) -> dict:
    return next(row for row in rows if row["kind"] == kind and row["name"] == name)


class ManifestTests(unittest.TestCase):
    def test_manifest_extracts_static_metadata_assets_and_relative_data(self):
        rows, issues = parse("sample/__manifest__.py", """
            {
                "name": "Sample Module",
                "summary": "Fixture purchase flow",
                "description": "A small synthetic workflow.",
                "category": "Purchase",
                "version": "20.0.1.0.0",
                "license": "LGPL-3",
                "depends": ["base", "purchase"],
                "external_dependencies": {"python": ["demo-lib>=2"], "bin": ["sample-cli"]},
                "data": ["views/sample.xml"],
                "demo": ["data/demo.xml"],
                "assets": {"web.assets_backend": [
                    "/sample/static/src/*.js",
                    ("before", "web/static/src/a.js", "sample/static/src/b.js"),
                    ("include", "sample._extra"),
                ]},
                "installable": False,
                "application": True,
                "auto_install": ["base"],
            }
        """)
        row = find(rows, "module", "sample")
        self.assertEqual(row["display_name"], "Sample Module")
        self.assertEqual(row["version"], "20.0.1.0.0")
        self.assertEqual(row["depends"], ["base", "purchase"])
        self.assertEqual(row["external_dependencies"]["python"], ["demo-lib>=2"])
        self.assertEqual(row["data"], ["views/sample.xml"])
        self.assertEqual(row["demo"], ["data/demo.xml"])
        self.assertFalse(row["installable"])
        self.assertTrue(row["application"])
        self.assertEqual(row["auto_install"], ["base"])
        asset = find(rows, "asset", "sample/static/src/b.js")
        self.assertEqual((asset["bundle"], asset["directive"]), ("web.assets_backend", "before"))
        self.assertEqual(find(rows, "asset", "sample/static/src/*.js")["directive"], "append")
        self.assertEqual(len(row["assets"]["web.assets_backend"]), 3)
        self.assertEqual(issues, [])

    def test_manifest_retains_dynamic_indication_without_expression_text(self):
        rows, issues = parse("sample/__manifest__.py", """
            def impossible():
                raise RuntimeError('must not run')
            {
                "name": "Sample",
                "summary": "password=sample-sensitive",
                "depends": ["base", impossible(), "sale"],
                "data": ["/private/local.xml", "data/safe.xml", "../traversal.xml"],
                "installable": impossible(),
                **{"words": "private payload"},
            }
        """)
        result = find(rows, "module", "sample")
        self.assertEqual(result["depends"], ["base", "sale"])
        self.assertEqual(result["data"], ["data/safe.xml"])
        self.assertEqual(result["unresolved"]["installable"]["expression"], "Call")
        self.assertIn("dictionary_keys", result["unresolved"])
        self.assertEqual(issues[0]["code"], "manifest_partial")
        serialized = json.dumps([rows, issues])
        for prohibited in ("sample-sensitive", "/private/local.xml", "must not run", "private payload"):
            self.assertNotIn(prohibited, serialized)

    def test_manifest_missing_malformed_or_ambiguous_dictionary(self):
        for code, data in [
            ("manifest_unresolved", "manifest = factory()"),
            ("manifest_syntax", "{'name': "),
            ("manifest_ambiguous", "{'name': 'a'}\n{'name':'b'}"),
        ]:
            with self.subTest(code=code):
                rows, issues = parse("sample/__manifest__.py", data)
                self.assertEqual(rows, [])
                self.assertEqual(issues[0]["code"], code)


class PythonTests(unittest.TestCase):
    def test_models_fields_methods_decorators_and_relationship_candidates(self):
        rows, issues = parse("sample/models/approval.py", """
            from odoo import api as hooks, fields as fld
            from odoo.models import Model as Base, AbstractModel, TransientModel
            from odoo.fields import Char as Text

            class Approval(Base):
                _inherit = "purchase.order"
                _description = "Approval extension"
                _order = "name, id"
                _rec_name = "name"
                _auto = False
                note = Text(default="sensitive-default", tracking=2)
                policy_id: object = fld.Many2one(
                    "sample.policy",
                    related="company_id.approval_policy_id",
                    compute="_compute_policy", inverse="_inverse_policy", search="_search_policy",
                    required=True, readonly=False, store=True, company_dependent=True,
                    groups="sample.group_approver", domain=[("owner", "=", "private-domain-value")],
                )

                @hooks.depends("company_id.approval_policy_id")
                @hooks.depends_context("company")
                def _compute_policy(self, /, *, option="sensitive-method-default"):
                    rules = self.env["sample.policy"]
                    return self.policy_id, rules.search([])

                @hooks.constrains("policy_id")
                def _check_policy(self):
                    self.policy_id

                def button_confirm(self):
                    return super().button_confirm()

            class ApprovalWizard(TransientModel):
                _name = "sample.approval.wizard"

            class ApprovalMixin(AbstractModel):
                _name = "sample.mixin"

            class Extended(Base):
                _name = "sample.combined"
                _inherit = ["purchase.order", "sample.mixin"]
                _inherits = {"sample.policy": "policy_id"}
        """)
        model = find(rows, "model", "purchase.order")
        self.assertEqual((model["model_type"], model["inheritance"]), ("regular", "extension"))
        self.assertEqual(model["inherits"], ["purchase.order"])
        self.assertEqual(model["_rec_name"], "name")
        self.assertFalse(model["_auto"])
        self.assertEqual(find(rows, "model", "sample.approval.wizard")["model_type"], "transient")
        self.assertEqual(find(rows, "model", "sample.mixin")["model_type"], "abstract")
        combined = find(rows, "model", "sample.combined")
        self.assertEqual(combined["inherits"], ["purchase.order", "sample.mixin"])
        self.assertEqual(combined["delegates"], {"sample.policy": "policy_id"})
        self.assertEqual(combined["inheritance"], "classical")

        field = find(rows, "field", "policy_id")
        self.assertEqual(field["comodel"], "sample.policy")
        self.assertEqual(field["related"], "company_id.approval_policy_id")
        self.assertEqual(field["compute"], "_compute_policy")
        self.assertEqual(field["inverse"], "_inverse_policy")
        self.assertEqual(field["search"], "_search_policy")
        self.assertEqual(field["groups"], ["sample.group_approver"])
        self.assertEqual(field["domain"]["clauses"], [{"field": "owner", "operator": "="}])
        self.assertTrue(field["store"])
        self.assertGreater(field["line_end"], field["line_start"])
        self.assertEqual(find(rows, "field", "note")["tracking"], 2)
        method = find(rows, "method", "_compute_policy")
        self.assertEqual(method["signature"], "(self, /, *, option=...)")
        self.assertEqual(method["dependencies"], ["company_id.approval_policy_id"])
        self.assertEqual(method["references"]["models"], ["sample.policy"])
        self.assertEqual(method["references"]["fields"], ["env", "policy_id"])
        self.assertEqual(method["context_dependencies"], ["company"])
        self.assertEqual(find(rows, "decorator", "odoo.api.depends")["method"], "_compute_policy")
        self.assertEqual(find(rows, "method", "button_confirm")["super_calls"], ["button_confirm"])
        self.assertEqual(find(rows, "constraint", "_check_policy")["fields"], ["policy_id"])
        self.assertEqual(issues, [])
        for prohibited in ("sensitive-default", "sensitive-method-default", "private-domain-value"):
            self.assertNotIn(prohibited, json.dumps(rows))

    def test_dynamic_model_does_not_invent_target_and_tests_are_indexed(self):
        rows, issues = parse("sample/tests/test_approval.py", """
            import odoo as od
            class Ambiguous(od.models.Model):
                _name = dynamically()
                value = od.fields.Char()

            class Checks:
                def test_logic(self):
                    self.assertTrue(True)
        """)
        self.assertEqual(find(rows, "class", "Ambiguous")["line_start"], 2)
        self.assertEqual(find(rows, "test", "test_logic")["class_name"], "Checks")
        self.assertFalse(any(row["kind"] == "model" for row in rows))
        self.assertEqual(issues[0]["code"], "model_unresolved")

    def test_sql_constraint_names_are_indexed_without_sql_text(self):
        rows, issues = parse("sample/models/record.py", """
            from odoo import models
            class Record(models.Model):
                _name = "sample.record"
                _nonnegative_qty = models.Constraint("CHECK(private_expression)", "Only positive")
                _sql_constraints = [("name_unique", "unique(sensitive_sql)", "Only unique")]
        """)
        self.assertEqual(issues, [])
        self.assertEqual(find(rows, "constraint", "_nonnegative_qty")["constraint_type"], "Constraint")
        self.assertEqual(find(rows, "constraint", "name_unique")["model"], "sample.record")
        self.assertNotIn("sensitive_sql", json.dumps(rows))
        self.assertNotIn("private_expression", json.dumps(rows))

    def test_python_error_never_serializes_source_line(self):
        rows, issues = parse("sample/models/invalid.py", "def something(private_value\n")
        self.assertEqual(rows, [])
        self.assertEqual(issues[0]["code"], "python_syntax")
        self.assertEqual(issues[0]["line_start"], 1)
        self.assertNotIn("private_value", json.dumps(issues))


class XmlAndCsvTests(unittest.TestCase):
    def test_view_action_menu_and_model_links_preserve_line_numbers(self):
        rows, issues = parse("sample/views/approval.xml", """
            <odoo>
              <record id="approval_form" model="ir.ui.view">
                <field name="model">res.config.settings</field>
                <field name="inherit_id" ref="base.res_config_settings_view_form"/>
                <field name="arch" type="xml">
                  <xpath expr="//field[@name='company_id']" position="after">
                    <setting id="po_order_approval">
                      <field name="policy_id" groups="group_user,!base.group_public"/>
                      <button type="object" name="button_confirm"/>
                      <button type="action" name="%(open_settings)d"/>
                    </setting>
                  </xpath>
                </field>
              </record>
              <record id="open_settings" model="ir.actions.act_window">
                <field name="res_model">res.config.settings</field>
              </record>
              <menuitem id="settings_menu" parent="base.menu_administration" action="open_settings"/>
              <template id="my_report" inherit_id="base.report_doc"/>
              <record id="cron_approval" model="ir.cron">
                <field name="model_id" ref="model_sample_approval"/>
                <field name="code">model._run("sensitive-cron-code")</field>
              </record>
            </odoo>
        """)
        self.assertEqual(issues, [])
        view = find(rows, "view", "sample.approval_form")
        self.assertEqual(view["line_start"], 2)
        self.assertEqual(view["line_end"], 14)
        self.assertEqual(view["parent"], "base.res_config_settings_view_form")
        self.assertEqual(view["fields"], ["policy_id"])
        self.assertEqual(view["settings"], ["po_order_approval"])
        self.assertTrue(view["configuration"])
        self.assertIn("sample.group_user", view["groups"])
        self.assertEqual(view["buttons"][0]["line_start"], 9)
        self.assertEqual(view["buttons"][1]["ref"], "sample.open_settings")
        self.assertEqual(view["xpaths"][0]["expr"], "//field[@name='company_id']")
        action = find(rows, "action", "sample.open_settings")
        self.assertEqual(action["model"], "res.config.settings")
        self.assertEqual(find(rows, "menu", "sample.settings_menu")["action"], "sample.open_settings")
        self.assertEqual(find(rows, "template", "sample.my_report")["parent"], "base.report_doc")
        cron = find(rows, "action", "sample.cron_approval")
        self.assertEqual(cron["model_ref"], "sample.model_sample_approval")
        self.assertNotIn("sensitive-cron-code", json.dumps(rows))

    def test_xml_rules_and_groups_extract_only_declarations(self):
        rows, issues = parse("sample/security/security.xml", """
            <odoo>
              <record id="approver" model="res.groups">
                <field name="implied_ids" eval="[Command.link(ref('group_user')), Command.link(ref('base.group_user'))]"/>
              </record>
              <record id="company_rule" model="ir.rule">
                <field name="model_id" ref="model_purchase_order"/>
                <field name="domain_force">[('company_id', '=', 'private-domain-operand')]</field>
                <field name="perm_read" eval="True"/>
              </record>
            </odoo>
        """)
        self.assertEqual(issues, [])
        group = find(rows, "group", "sample.approver")
        self.assertEqual(group["implied_groups"], ["base.group_user", "sample.group_user"])
        rule = find(rows, "rule", "sample.company_rule")
        self.assertEqual(rule["model_ref"], "sample.model_purchase_order")
        self.assertEqual(rule["model_hint"], "purchase.order")
        self.assertEqual(rule["permissions"], {"read": True})
        self.assertNotIn("model", rule)
        self.assertNotIn("private-domain-operand", json.dumps(rows))

    def test_malformed_utf16_and_doctypes_are_rejected(self):
        for code, text in [
            ("xml_syntax", b"<a><b></a>"),
            ("xml_unsafe", "<odoo/>".encode("utf-16")),
            ("xml_unsafe", "<odoo/>".encode("utf-32")),
            ("xml_unsafe", b'<!DOCTYPE odoo [<!ENTITY label "placeholder">]><odoo/>'),
        ]:
            with self.subTest(code=code, beginning=text[:8]):
                rows, issues = parse("sample/data.xml", text)
                self.assertEqual(rows, [])
                self.assertEqual(issues[0]["code"], code)

    def test_legacy_and_modern_security_csv_cover_declared_permissions(self):
        legacy, issues = parse("sample/security/ir.model.access.csv", """
            id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
            owner_access,Owner,model_sample_policy,base.group_user,1,1,0,0
        """)
        self.assertEqual(issues, [])
        row = find(legacy, "access", "sample.owner_access")
        self.assertEqual(row["model_ref"], "sample.model_sample_policy")
        self.assertEqual(row["group"], "base.group_user")
        self.assertEqual(row["permissions"], {"read": True, "write": True, "create": False, "unlink": False})
        modern, issues = parse("sample/security/ir.access.csv", """
            id,name,model_id,group_id/id,operation,domain
            company_rule,Company,sample.policy,,crud,"[
               ('company_id', 'in', company_ids)
            ]"
            group_access,Approvers,sample.policy,sample.group_approver,ru,
        """)
        self.assertEqual(issues, [])
        restriction = find(modern, "access", "sample.company_rule")
        self.assertEqual(restriction["model"], "sample.policy")
        self.assertEqual((restriction["line_start"], restriction["line_end"]), (2, 4))
        self.assertTrue(restriction["restriction"])
        self.assertEqual(restriction["domain"]["clauses"], [{"field": "company_id", "operator": "in"}])
        grant = find(modern, "access", "sample.group_access")
        self.assertEqual(grant["operations"], ["read", "write"])
        self.assertFalse(grant["restriction"])

    def test_unknown_csv_operations_do_not_imply_permissions(self):
        rows, issues = parse("sample/security/ir.access.csv", """
            id,model_id,group_id/id,operation,domain
            group_access,sample.policy,sample.group_approver,unknown,
        """)
        self.assertEqual(issues[0]["code"], "csv_operation")
        self.assertEqual(find(rows, "access", "sample.group_access")["permissions"], {})


class FrontendTests(unittest.TestCase):
    def test_javascript_heuristics_label_imports_components_services_actions_and_patches(self):
        rows, issues = parse("sample/static/src/widget.js", """
            import { Component as OwlComponent } from "@odoo/owl";
            import { registry as webRegistry } from "@web/core/registry";
            import { patch as extend } from "@web/core/utils/patch";
            import "./related";
            // registry.category("services").add("commented", {});
            const example = "registry.category('services').add('unrelated', {})";
            export class ApprovalPanel extends OwlComponent {
                static template = "sample.ApprovalPanel";
            }
            const services = webRegistry.category("services");
            services.add("sample_approval", approvalService);
            webRegistry.category("actions").add("sample.action", ApprovalPanel);
            extend(ApprovalPanel.prototype, {});
        """)
        self.assertEqual(issues, [])
        module = find(rows, "js_module", "sample/static/src/widget.js")
        self.assertIn("@odoo/owl", module["imports"])
        self.assertIn("./related", module["imports"])
        self.assertEqual(module["analysis"], "heuristic")
        component = find(rows, "component", "ApprovalPanel")
        self.assertEqual(component["template"], "sample.ApprovalPanel")
        self.assertEqual(component["line_start"], 7)
        self.assertEqual(find(rows, "service", "sample_approval")["target"], "approvalService")
        self.assertEqual(find(rows, "action", "sample.action")["target"], "ApprovalPanel")
        self.assertEqual(find(rows, "patch", "ApprovalPanel.prototype")["analysis"], "heuristic")
        self.assertFalse(any(row["name"] in {"commented", "unrelated"} for row in rows))

    def test_qweb_template_and_inheritance(self):
        rows, issues = parse("sample/static/src/widget.xml", """
            <templates>
              <t t-name="sample.Widget" t-inherit="base.Widget" t-inherit-mode="extension"/>
            </templates>
        """)
        template = find(rows, "template", "sample.Widget")
        self.assertEqual(template["parent"], "base.Widget")
        self.assertEqual(issues, [])

    def test_javascript_ignores_registry_like_regular_expression_content(self):
        rows, issues = parse("sample/static/src/regex.js", """
            import { registry } from "@web/core/registry";
            const ignored = /registry.category("services").add("from-regex", {})/;
            registry.category("actions").add("sample-action", SampleAction);
        """)
        self.assertEqual(issues, [])
        self.assertEqual(find(rows, "action", "sample-action")["target"], "SampleAction")
        self.assertFalse(any(row["name"] == "from-regex" for row in rows))


if __name__ == "__main__":
    unittest.main()
