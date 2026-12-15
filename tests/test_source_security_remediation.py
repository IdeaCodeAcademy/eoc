"""Check current and legacy access discovery without executing addon code."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from eoc.source_analysis import security
from eoc.source_index import entities, scan
from eoc.source_parsers import parse_source
from eoc.source_project import Project, Source

HEADER = "id,name,model_id,group_id/id,operation,domain\n"
ACCESS = HEADER + (
    "asset_grant,Asset manager,example.asset,base.group_user,cru,\n"
    'asset_company,Example company boundary,example.asset,,crud,"[(\'company_id\', \'in\', company_ids)]"\n'
    'asset_parent,Parent access,example.asset,example.group_manager,R,"[(\'parent_id\', \'access\', \'read\')]"\n'
    'asset_empty,Empty domain,example.asset,False,r,\n'
)


class SecurityRemediationTests(unittest.TestCase):
    def test_current_20_csv_declares_permissions_and_restrictions(self):
        rows, issues = parse_source("example/security/ir.access-company.csv", ACCESS.encode(), "example")
        self.assertEqual(issues, [])
        grant, company, delegation, empty = rows
        self.assertEqual(grant["record_model"], "ir.access")
        self.assertEqual(grant["declaration_name"], "Asset manager")
        self.assertEqual(grant["xml_id"], "example.asset_grant")
        self.assertEqual(grant["model"], "example.asset")
        self.assertEqual(grant["group"], "base.group_user")
        self.assertEqual((grant["operation"], set(grant["operations"])), ("cru", {"create", "read", "write"}))
        self.assertFalse(grant["restriction"])
        self.assertTrue(company["restriction"])
        self.assertEqual(company["operation"], "crud")
        self.assertEqual(company["domain"]["company_variables"], ["company_ids"])
        self.assertEqual(company["domain"]["clauses"], [{"field": "company_id", "operator": "in"}])
        self.assertEqual(delegation["operation"], "r")
        self.assertEqual(delegation["domain"]["clauses"], [{"field": "parent_id", "operator": "access"}])
        self.assertTrue(empty["restriction"])
        self.assertNotIn("domain", empty)

    def test_unresolved_current_declarations_do_not_imply_permissions_or_global_scope(self):
        for operation in ("ur", "rurd", "", "unknown"):
            with self.subTest(operation=operation):
                raw = HEADER + f"asset_rule,Asset restriction,example.asset,not an XML ID,{operation},compute_domain()\n"
                rows, issues = parse_source("example/security/ir.access.csv", raw.encode(), "example")
                declaration, = rows
                self.assertEqual(issues[0]["code"], "csv_operation")
                self.assertEqual(declaration["permissions"], {})
                self.assertEqual(declaration["operations"], [])
                self.assertEqual(declaration["unresolved_refs"], ["group_id", "operation"])
                self.assertEqual(declaration["domain"], {"kind": "unresolved"})
                self.assertNotIn("restriction", declaration)

    def test_current_xml_normalizes_scoped_access_and_redacts_domain_values(self):
        raw = """
        <odoo><record id="access_company" model="ir.access">
            <field name="name">Company access</field>
            <field name="model_id" ref="model_example_asset"/>
            <field name="group_id" eval="False"/>
            <field name="operation">r</field>
            <field name="domain">[('company_id', 'in', company_ids), ('name', '=', 'private-domain-literal')]</field>
        </record></odoo>
        """
        rows, issues = parse_source("example/security/access.xml", raw.encode(), "example")
        restriction, = rows
        self.assertEqual(issues, [])
        self.assertEqual(restriction["model_ref"], "example.model_example_asset")
        self.assertEqual(restriction["declaration_name"], "Company access")
        self.assertEqual(restriction["operation"], "r")
        self.assertEqual(restriction["unresolved_refs"], [])
        self.assertTrue(restriction["restriction"])
        self.assertEqual(restriction["domain"]["company_variables"], ["company_ids"])
        self.assertNotIn("private-domain-literal", json.dumps(rows))

    def test_legacy_csv_keeps_external_model_ids_and_permission_booleans(self):
        raw = ("id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
               "asset_grant,Asset grant,model_example_asset,base.group_user,1,0,1,0\n")
        rows, issues = parse_source("example/security/ir.model.access.csv", raw.encode(), "example")
        grant, = rows
        self.assertEqual(issues, [])
        self.assertEqual(grant["record_model"], "ir.model.access")
        self.assertEqual(grant["model_ref"], "example.model_example_asset")
        self.assertEqual(grant["group"], "base.group_user")
        self.assertEqual(grant["permissions"], {"read": True, "write": False, "create": True, "unlink": False})
        self.assertNotIn("operation", grant)

    def test_security_query_retains_provenance_and_leaves_runtime_permissions_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            addons = root / "addons"
            module = addons / "example"
            access = module / "security" / "ir.access.csv"
            access.parent.mkdir(parents=True)
            access.write_text(ACCESS, encoding="utf-8")
            (module / "__manifest__.py").write_text(
                repr({"name": "Synthetic assets", "data": ["security/ir.access.csv"]}), encoding="utf-8",
            )
            source = Source("fixture", "custom", root, "a" * 40, "20.0", False, (addons,))
            project = Project(root, "b" * 64, "20.0", "community", (source,), True, {})
            scan(project)
            result = security(entities(project), "example.asset")

        self.assertEqual(result["effective_permissions"], "UNKNOWN")
        self.assertFalse(result["runtime_verified"])
        self.assertCountEqual(result["missing_group_declarations"], ["base.group_user", "example.group_manager"])
        company = next(row for row in result["access"] if row["xml_id"] == "example.asset_company")
        self.assertEqual((company["module"], company["operation"]), ("example", "crud"))
        self.assertEqual(company["evidence"]["path"], "addons/example/security/ir.access.csv")
        self.assertEqual(company["evidence"]["revision"], "a" * 40)
        self.assertEqual(company["evidence"]["fingerprint"], hashlib.sha256(ACCESS.encode()).hexdigest())
