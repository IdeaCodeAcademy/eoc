"""Exercise the public CLI against isolated synthetic asset-register projects."""

from __future__ import annotations

import argparse
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if not sys.flags.isolated:
    sys.path.insert(0, str(ROOT))

REQUIREMENT = "Create a company-specific asset register with access control and lifecycle validation."
TARGETS = ("20.0", "19.0", "18.0", "17.0", "16.0")
BUDGET = 8000
MODULE = "example_asset"

# Static test input only. No upstream source or Odoo imports are executed.
MODEL = """from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ExampleAsset(models.Model):
    _name = "example.asset"
    _description = "Company asset"

    name = fields.Char(required=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    state = fields.Selection([("draft", "Draft"), ("active", "Active"), ("retired", "Retired")],
                             required=True, default="draft", copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.setdefault("state", "draft") != "draft":
                raise ValidationError(_("An asset must start in draft."))
        return super().create(vals_list)

    def write(self, vals):
        transitions = {"draft": "active", "active": "retired"}
        if "state" in vals:
            for asset in self:
                if not vals["state"] or vals["state"] not in (asset.state, transitions.get(asset.state)):
                    raise ValidationError(_("Invalid asset transition."))
        return super().write(vals)
"""
GROUP = """<record model="res.groups" id="group_asset_user">
    <field name="name">Asset user</field>
</record>"""
RULE = """<record model="ir.rule" id="company">
    <field name="name">Assets by company</field>
    <field name="model_id" ref="model_example_asset"/>
    <field name="domain_force">[('company_id', 'in', company_ids)]</field>
</record>"""
VIEW = """<odoo>
  <record model="ir.ui.view" id="assets">
    <field name="name">example.asset.rows</field>
    <field name="model">example.asset</field>
    <field name="arch" type="xml"><{tag}>
      <field name="name"/><field name="company_id"/><field name="state"/>
    </{tag}></field>
  </record>
  <record model="ir.ui.view" id="asset_form">
    <field name="name">example.asset.form</field>
    <field name="model">example.asset</field>
    <field name="arch" type="xml"><form><group>
      <field name="name" {modifier}/><field name="company_id"/><field name="state"/>
    </group></form></field>
  </record>
  <record model="ir.actions.act_window" id="open_assets">
    <field name="name">Company assets</field>
    <field name="res_model">example.asset</field>
    <field name="view_mode">{tag},form</field>
  </record>
</odoo>
"""


def write(folder, name, value):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def fixture(project, version):
    """Keep expected fixture conventions independent from the implementation under test."""
    major = int(version.split(".")[0])
    write(project, "odoo/odoo/release.py", f"version_info = ({major}, 0)\n")
    write(project, "odoo/odoo/addons/base/__manifest__.py", repr({"name": "Synthetic base"}))
    write(project, "odoo/odoo/addons/base/__init__.py", "")
    addon = project / "custom-addons" / MODULE
    write(addon, "__init__.py", "from . import asset\n")
    write(addon, "asset.py", MODEL)
    write(addon, "security/groups.xml", "<odoo>" + GROUP + (RULE if major < 20 else "") + "</odoo>\n")
    if major < 20:
        filename = "security/ir.model.access.csv"
        content = ("id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink\n"
                   "asset_user,Asset user,model_example_asset,example_asset.group_asset_user,1,1,1,0\n")
    else:
        filename = "security/ir.access.csv"
        content = ("id,name,model_id,group_id/id,operation,domain\n"
                   "asset_user,Asset user,example.asset,example_asset.group_asset_user,cru,\n"
                   'company,Assets by company,example.asset,,crud,"[(\'company_id\', \'in\', company_ids)]"\n')
    write(addon, filename, content)
    modifier = """attrs="{'readonly': [('state', '=', 'retired')]}" """ if major == 16 else """readonly="state == 'retired'" """
    write(addon, "views/asset.xml", VIEW.format(tag="tree" if major <= 17 else "list", modifier=modifier.strip()))
    write(addon, "__manifest__.py", repr({"name": "Company asset register", "version": version + ".1.0.0",
          "depends": ["base"], "data": ["security/groups.xml", filename, "views/asset.xml"]}) + "\n")


def exercise(project, version):
    from eoc.__main__ import main

    def call(*args):
        output = io.StringIO()
        with redirect_stdout(output):
            status = main([*args, "--project", str(project), "--json"])
        if status:
            raise RuntimeError(f"{version} {' '.join(args[:2])} exited {status}")
        return json.loads(output.getvalue())

    call("init", "--profile", "full", "--odoo-version", version, "--edition", "community", "--community", "odoo",
         "--custom-addons", "custom-addons", "--non-interactive")
    return {
        "detection": call("versions", "detect"),
        "index": call("scan"),
        "discovery": call("discover", "asset register", "--module", MODULE),
        "rules": call("rules", "select", "--task", "backend", "--path", "security/groups.xml"),
        "knowledge": call("knowledge", "search", REQUIREMENT),
        "access": call("skills", "select", REQUIREMENT, "--task", "security", "--skill", "odoo-access-rights"),
        "review": call("agents", "select", REQUIREMENT, "--task", "security", "--agent", "odoo-security-reviewer"),
        "skills": call("skills", "select", REQUIREMENT, "--task", "backend"),
        "agents": call("agents", "select", REQUIREMENT, "--task", "backend"),
        "context": call("context", "build", "--task", "backend", "--query", REQUIREMENT,
                        "--include-source", "--include-skills", "--budget", str(BUDGET)),
        "compatibility": call("compatibility", "check", "--module", MODULE),
        "quality": call("quality", "check", "--profile", "FAST", "--module", MODULE, "--no-store"),
    }


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def summarize(version, results):
    from eoc.versions import facts, source

    detected = results["detection"]
    index = results["index"]
    matches = results["discovery"]["indexed_matches"]
    context = results["context"]
    compatibility = results["compatibility"]
    quality = results["quality"]
    evidence = {fact["subject"]: fact for fact in facts(version)}
    revision = source(version)["revision"]
    require(detected["status"] == "RESOLVED" and detected["detected_source"] == [version]
            and detected["version"] == version and detected["edition"] == "community"
            and not detected["source_revisions"], f"{version} unexpected synthetic detection")
    require(index["state"] == "CURRENT" and matches and all(
        item["evidence"]["version"] == version and item["evidence"]["module"] == MODULE
        and item["evidence"]["project"] == detected["project_id"] for item in matches),
        f"{version} stale or wrong-project source results")
    require(context["version"] == version and context["edition"] == "community"
            and context["status"] == "OK" and context["estimated_units"] <= BUDGET
            and context["source_evidence"] and context["skills"] and context["mandatory_rules"],
            f"{version} context missed a required source or exceeded budget")
    require(compatibility["status"] == "VERIFIED_COMPATIBILITY" and not compatibility["truncated"]
            and compatibility["runtime_verification"] == "NOT RUN" and compatibility["source_revision"] is None
            and compatibility["evidence_revision"] == revision and quality["status"] == "PASS"
            and not quality["blocking"], f"{version} static comparison failed")
    checks = compatibility["checks"]
    require({"access-schema", "company-restriction", "manifest", "orm", "view-reference"}
            <= {row["check"] for row in checks}, f"{version} incomplete checks")
    require({"orm.create", "orm.write", "views.list", "views.action"} <= {row["symbol"] for row in checks},
            f"{version} missing method or view comparisons")
    rules = [r["id"] for r in results["rules"]["selected"]]
    knowledge = [r["id"] for r in results["knowledge"]]
    require({"EOC-SEC-001", "EOC-SEC-002", "EOC-ODO-005", "EOC-FE-001"} <= set(rules)
            and ("EOC-V20-001" in rules) == (version == "20.0"), f"{version} unexpected rule selection")
    require("EOC-KB-SEC-001" in knowledge and "EOC-KB-SEC-002" in knowledge, f"{version} security knowledge missing")
    require(results["skills"]["primary"] and results["agents"]["primary"]
            and results["access"]["primary"] == "odoo-access-rights"
            and results["review"]["primary"] == "odoo-security-reviewer", f"{version} routing incomplete")
    selected = [r["id"] for r in context.get("compatibility_facts", [])]
    require(set(selected) <= {row["id"] for row in evidence.values()}, f"{version} foreign context fact")
    expected = ["security.access", "security.company", "security.group", "views.list", "views.modifiers", "views.action"]
    return {
        "version": version, "edition": detected["edition"], "status": detected["status"],
        "basis": detected["confidence_basis"], "edition_basis": "configured Community and synthetic source layout",
        "observed_revision": compatibility["source_revision"], "evidence_revision": revision,
        "rules": {"count": len(rules), "relevant": [r for r in rules if r.startswith(("EOC-SEC", "EOC-V20"))
                                                    or r in {"EOC-ODO-005", "EOC-FE-001"}]},
        "knowledge": [k for k in knowledge if k.startswith(("EOC-KB-SEC", "EOC-KB-ORM"))],
        "routing": {kind: {"primary": results[kind]["primary"], "status": results[kind]["status"]}
                    for kind in ("skills", "agents", "access", "review")},
        "discovery": {"index": index["state"], "counts": index["counts"]["by_kind"],
                      "matches": [row["name"] for row in matches], "functional_fit": results["discovery"]["functional_fit"]},
        "context": {"status": context["status"], "estimated_units": context["estimated_units"],
                    "mandatory_rules": [r["id"] for r in context["mandatory_rules"]],
                    "knowledge": [r["id"] for r in context["knowledge"]],
                    "sources": [r["id"] for r in context["source_evidence"]], "facts": selected},
        "recommendations": {evidence[s]["id"]: evidence[s]["summary"] for s in expected},
        "quality_fast": quality["status"], "compatibility": compatibility["status"],
        "checks": len(checks), "runtime_verification": compatibility["runtime_verification"],
    }


def demonstrate():
    projects = []
    ids = set()
    with TemporaryDirectory(prefix="eoc-11a-") as directory:
        for version in TARGETS:
            project = Path(directory).resolve() / version
            fixture(project, version)
            result = exercise(project, version)
            ids.add(result["detection"]["project_id"])
            projects.append(summarize(version, result))
    require(len(ids) == len(TARGETS), "Project identities were reused")
    return {"schema_version": 1, "requirement": REQUIREMENT, "context_budget": BUDGET,
            "scope": "Synthetic release metadata, base manifest and addon. Comparison uses reviewed Community facts.",
            "routing": "Automatic design selection and explicit access-rights skill and security-reviewer requests.",
            "isolated_projects": len(ids), "runtime_verification": "NOT RUN", "projects": projects}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the checked-in demonstration results")
    parser.add_argument("--receipt", type=Path, default=ROOT / "evaluations/phase-11a-projects.json")
    args = parser.parse_args()
    results = demonstrate()
    if args.check:
        require(json.loads(args.receipt.read_text(encoding="utf-8")) == results, "Demonstration results changed")
        print("Verified five isolated project comparisons. Odoo runtime NOT RUN.")
    else:
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
