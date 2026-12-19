"""Quality gate regressions. Runtime result fixtures test consumption without starting Docker."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc.quality import render_report, run_quality
from eoc.quality_catalog import load_quality_catalog
from eoc.quality_scope import prepare_scope
from eoc.quality_store import get_report
from eoc.source_index import scan
from eoc.source_project import load_project

V20 = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
V19 = "dceed838e08cffe12ff944f9188afe8ac15a83d5"
MODULE = "sample_register"
CSV = "id,name,model_id,group_id/id,operation,domain\nread_register,Read Register,sample.register,sample_register.group_user,r,\n"
LEGACY = ("id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
          "read_register,Read Register,model_sample_register,sample_register.group_user,1,0,0,0\n")
GROUP = '<odoo><record id="group_user" model="res.groups"><field name="name">Reader</field></record></odoo>\n'
MODEL = '''from odoo import fields, models

class SampleRegister(models.Model):
    _name = "sample.register"
    name = fields.Char(required=True)
'''


class QualityGateTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory(prefix="eoc-quality-regression-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.addon = self.root / MODULE
        self.write("__init__.py", "from . import register\n")
        self.write("register.py", MODEL)
        self.write("security/groups.xml", GROUP)
        self.write("security/ir.access.csv", CSV)
        self.manifest()

    def write(self, path, value):
        location = self.addon / path
        location.parent.mkdir(parents=True, exist_ok=True)
        location.write_text(value, encoding="utf-8")
        return location

    def manifest(self, *, acl="ir.access.csv", depends=("base",), data=None):
        self.write("__manifest__.py", repr({"name": "Sample Register", "depends": list(depends),
                   "data": data or ["security/groups.xml", f"security/{acl}"]}) + "\n")

    def run_gate(self, **options):
        return run_quality(self.root, module=MODULE, revision=options.pop("revision", V20), **options)

    def observe(self, report, check, status):
        self.assertTrue(any(row["check_id"] == check and row["status"] == status for row in report["results"]),
                        [(row["check_id"], row["status"]) for row in report["results"]])

    def test_empty_submission(self):
        self.write("register.py", "")
        self.write("static/src/cart.js", "\ufeff \n")
        result = self.run_gate()
        failures = {(row["check_id"], row["path"]) for row in result["results"] if row["status"] == "FAIL"}
        self.assertIn(("python-content", f"{MODULE}/register.py"), failures)
        self.assertIn(("frontend-content", f"{MODULE}/static/src/cart.js"), failures)
        self.assertEqual(result["status"], "FAIL")

    def test_empty_initializer_and_real_script(self):
        self.write("tests/__init__.py", "")
        self.write("static/src/cart.js", "export const total = 0;")
        result = self.run_gate()
        self.assertFalse(any(row["status"] == "FAIL" for row in result["results"]))
        self.observe(result, "view-reference", "NOT_RUN")

    def test_component_template_link(self):
        self.write("static/src/app.js", 'class App extends Component { static template = "sample_register.App"; }')
        self.write("static/src/app.xml", '<templates><t t-inherit="sample_register.App"/></templates>')
        self.observe(self.run_gate(), "owl-template", "WARNING")
        self.write("static/src/app.xml", '<templates><t t-name="sample_register.App"/></templates>')
        result = self.run_gate()
        self.assertFalse(any(r["check_id"] == "owl-template" for r in result["results"]))
        self.observe(result, "view-reference", "NOT_RUN")
        self.write("static/src/app.js", 'class App extends Component { static template = "external.App"; }')
        self.assertFalse(any(r["check_id"] == "owl-template" for r in self.run_gate()["results"]))

    def test_valid_module(self):
        result = self.run_gate()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["scope"]["modules"], {MODULE: MODULE})
        self.assertTrue(all(row["content_fingerprint"] for row in result["results"]))
        self.assertEqual(json.loads(render_report(result, "sarif"))["runs"][0]["results"], [])

    def test_invalid_python(self):
        self.write("register.py", "if True print(1)\n")
        result = self.run_gate()
        self.assertTrue(result["blocking"])
        self.observe(result, "python-syntax", "FAIL")

    def test_invalid_xml(self):
        for content in ("<odoo><child></odoo>\n", "<!DOCTYPE odoo><odoo/>\n"):
            with self.subTest(content=content):
                self.write("security/groups.xml", content)
                self.observe(self.run_gate(), "xml", "FAIL")

    def test_legacy_access_dialect(self):
        (self.addon / "security/ir.access.csv").unlink()
        self.write("security/ir.model.access.csv", LEGACY)
        self.manifest(acl="ir.model.access.csv")
        self.observe(self.run_gate(), "access-filename", "FAIL")
        older = self.run_gate(version="19.0", revision=V19)
        self.observe(older, "access-schema", "PASS")
        self.assertFalse(older["blocking"])

    def test_invalid_csv_schema(self):
        self.write("security/ir.access.csv", CSV.replace("operation,domain", "operation,invented"))
        self.observe(self.run_gate(), "access-schema", "FAIL")

    def test_missing_dependency(self):
        self.manifest(depends=("base", "unavailable_addon"))
        self.observe(self.run_gate(), "manifest-dependency", "WARNING")

    def test_missing_xml_reference(self):
        self.write("security/groups.xml", GROUP.replace(
            "</odoo>", '<record id="missing_ref" model="ir.ui.view">'
            '<field name="inherit_id" ref="sample_register.view_missing"/></record></odoo>',
        ))
        self.observe(self.run_gate(), "xml-reference", "FAIL")

    def test_incorrect_compute_dependency(self):
        self.write("register.py", MODEL.replace("import fields", "import api, fields") + """
    total = fields.Integer(compute="_compute_total")

    @api.depends("missing_metric")
    def _compute_total(self):
        for rec in self:
            rec.total = 0
""")
        self.observe(self.run_gate(profile="STANDARD"), "orm-depends", "WARNING")

    def test_missing_company_restriction(self):
        self.write("register.py", MODEL + '    company_id = fields.Many2one("res.company", required=True)\n')
        self.observe(self.run_gate(profile="STANDARD"), "company-restriction", "WARNING")

    def test_dependency_cache_invalidates_on_related_manifest(self):
        self.manifest(depends=("base", "related_addon"))
        dependency = self.write("../related_addon/__manifest__.py", "{'name': 'Related Addon', 'depends': ['base']}\n")
        initial = self.run_gate(persist=True)
        self.assertFalse(initial["blocking"])
        dependency.write_text("{'name': 'Related Addon', 'depends': ['sample_register']}\n", encoding="utf-8")
        changed = self.run_gate(persist=True)
        self.assertNotEqual(changed["fingerprint"], initial["fingerprint"])
        self.observe(changed, "manifest-dependency", "FAIL")

    def _index(self):
        self.write("../catalog/standard_register/__manifest__.py", "{'name': 'Sample Register', 'depends': ['base']}\n")
        indexed = self.write("../catalog/standard_register/register.py", MODEL)
        config = self.root / "source-fixture.yaml"
        config.write_text(json.dumps({"sources": [{"name": "catalog", "type": "custom", "path": "catalog",
                                                 "addons": ["."]}]}), encoding="utf-8")
        spec = load_project(self.root, config=config.name)
        scan(spec)
        return config, indexed

    def test_duplicate_candidate(self):
        config, _ = self._index()
        self.observe(self.run_gate(profile="STANDARD", source_config=config.name, query="sample register"),
                     "discovery", "WARNING")

    def test_stale_source_index(self):
        config, indexed = self._index()
        indexed.write_text(MODEL + "\n# an indexed declaration changed on disk\n", encoding="utf-8")
        report = self.run_gate(profile="STRICT", source_config=config.name, query="sample register")
        self.assertTrue(report["blocking"])
        self.observe(report, "source-freshness", "BLOCKED")
        self.observe(report, "discovery", "BLOCKED")

    def test_missing_tool(self):
        with patch("eoc.quality_tools.shutil.which", return_value=None):
            report = self.run_gate(profile="STANDARD")
        self.assertFalse(report["blocking"])
        self.assertTrue(any(row["validation_method"] == "ruff" and row["status"] == "NOT_RUN"
                            for row in report["results"]))

    def _runtime(self, *, state, count):
        scope = prepare_scope(self.root, module=MODULE, revision=V20)
        return {"project_id": scope.project_id, "source_revision": V20, "test_profile": "strict",
                "module": MODULE, "module_sha256": scope.module_digests[MODULE], "result_digest": "d" * 64,
                "environment": {"version": "20.0", "edition": "community"},
                "checks": {"run_module_tests": state}, "test_counts": {"install": {
                    "native_methods": count, "total": count, "failures": int(state == "FAIL"), "errors": 0}}}

    def test_failed_runtime(self):
        with patch("eoc.local_runner.runner_results_for_quality", return_value=self._runtime(state="FAIL", count=1)):
            report = self.run_gate(profile="STRICT", runtime_request_id="runner-fixture")
        self.observe(report, "module-tests", "FAIL")
        self.assertEqual(report["status"], "FAIL")

    def test_test_selection_requires_declarations(self):
        self.write("tests/test_register.py", "# pending implementation")
        self.observe(self.run_gate(profile="STANDARD"), "test-selection", "WARNING")
        self.write("tests/test_register.py", "class RegisterCase:\n    def test_register(self): pass")
        self.observe(self.run_gate(profile="STANDARD"), "test-selection", "PASS")

    def test_zero_runtime(self):
        with patch("eoc.local_runner.runner_results_for_quality", return_value=self._runtime(state="PASS", count=0)):
            report = self.run_gate(profile="STRICT", runtime_request_id="runner-fixture")
        self.observe(report, "module-tests", "BLOCKED")
        self.assertTrue(report["blocking"])

    def test_runner_rejects_wrong_scope(self):
        evidence = self._runtime(state="PASS", count=1)
        evidence["module_sha256"] = "0" * 64
        with patch("eoc.local_runner.runner_results_for_quality", return_value=evidence):
            report = self.run_gate(profile="STRICT", runtime_request_id="runner-fixture")
        self.observe(report, "module-tests", "BLOCKED")

    def test_cache_invalidation_and_project_history(self):
        fresh = self.run_gate(persist=True)
        cached = self.run_gate(persist=True)
        self.assertEqual(fresh["fingerprint"], cached["fingerprint"])
        self.assertEqual(cached["metrics"]["executed_gates"], 0)
        self.assertEqual(get_report(self.root)["fingerprint"], fresh["fingerprint"])
        self.write("security/groups.xml", "<odoo>\n")
        invalid = self.run_gate(persist=True)
        self.assertNotEqual(fresh["fingerprint"], invalid["fingerprint"])
        self.assertEqual(invalid["metrics"]["cache_hits"], 0)
        self.assertTrue(invalid["blocking"])
        self.assertEqual(get_report(self.root, fingerprint=fresh["fingerprint"])["status"], "PASS")

    @unittest.skipUnless(shutil.which("git"), "git is unavailable")
    def test_staged_content(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", MODULE], check=True)
        self.write("register.py", "if True print(1)\n")
        staged = run_quality(self.root, revision=V20, staged=True)
        working = run_quality(self.root, revision=V20, changed=True)
        self.observe(staged, "python-syntax", "PASS")
        self.assertFalse(staged["blocking"])
        self.observe(working, "python-syntax", "FAIL")

    def test_organization_profile(self):
        path = self.root / "quality-org.yaml"
        path.write_text(json.dumps({"schema_version": 1, "profiles": {"ORG": {
            "extends": "FAST", "gates": [], "required_gates": [], "tools": ["ruff"], "required_tools": ["ruff"],
        }}}), encoding="utf-8")
        registry = load_quality_catalog(project=self.root, organization_config=path.name)
        self.assertEqual(registry.profiles["ORG"]["required_gates"], registry.profiles["FAST"]["required_gates"])
        with patch("eoc.quality_tools.shutil.which", return_value=None):
            report = self.run_gate(profile="ORG", organization_config=path.name)
        self.assertTrue(report["blocking"])
        self.observe(report, "tool", "NOT_RUN")

    def test_wrong_company_context_fails(self):
        self.write("security/ir.access.csv", CSV + ('scope_register,Scope,sample.register,,crud,'
                   '"[(\'company_id\', \'in\', company_id)]"\n'))
        self.observe(self.run_gate(), "access-domain", "FAIL")


if __name__ == "__main__":
    unittest.main()
