"""Static edition-transition demonstrations using reviewed public files and fictional customizations."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.migration import analyze
from eoc.migration_report import render, safe
from eoc.migration_snapshot import _samples, require, validate
from scripts.demonstrate_phase_11a import fixture, write

FEATURES = [
    {"module": "demo_buy", "name": "Purchase approval threshold", "model": "purchase.order",
     "configuration": "po_double_validation_amount", "target_module": "purchase",
     "purpose": "Confirm the exact threshold, currency and buyer approval boundary per company."},
    {"module": "demo_buy", "name": "Second purchase review", "model": "purchase.order",
     "target_method": "button_confirm", "enterprise_module": "fiction_review", "target_module": "purchase",
     "oca_module": "purchase_tier_validation", "purpose": "Verify separation of reviewers and retained approval history."},
    {"module": "demo_leave", "name": "Leave approval", "model": "hr.leave", "target_method": "action_approve",
     "enterprise_module": "fiction_review", "target_module": "hr_holidays",
     "purpose": "Map HR delegation, negative permissions and balances."},
    {"module": "demo_stock", "name": "Legacy inventory printout", "model": "stock.picking",
     "target_module": "stock", "retire": True, "purpose": "Check report usage and retain historical PDFs."},
    {"module": "demo_ledger", "name": "Company accounting reports", "model": "account.move",
     "target_module": "account", "enterprise_module": "fiction_statements", "stored": True,
     "oca_module": "account_financial_report", "purpose": "Reconcile opening and closing balances with finance."},
    {"module": "demo_sync", "name": "External integration", "model": "demo.sync",
     "service": "Fictional shipping service", "enterprise_module": "fiction_bridge", "stored": True,
     "purpose": "Reconcile external keys, failures and replay safety in an isolated fixture."},
    {"module": "example_asset", "name": "Asset register", "model": "example.asset", "stored": True,
     "purpose": "Preserve historical lifecycle and company-specific custody."},
    {"module": "demo_access", "name": "Custom access control", "model": "example.asset",
     "purpose": "Review company domains and deny scenarios for assets."},
    {"module": "demo_site", "name": "Website customization", "model": "demo.page",
     "enterprise_module": "fiction_theme", "purpose": "Review template inheritance, mobile rendering and translations."},
]
DEPENDENCIES = {"demo_buy": "purchase", "demo_leave": "hr_holidays", "demo_stock": "stock", "demo_ledger": "account",
                "demo_sync": "base", "demo_access": "example_asset", "demo_site": "web"}


def fictional_project(root, version):
    """Reuse the earlier controlled asset addon and add seven inert declaration fixtures."""
    fixture(root, version)
    for name, dependency in DEPENDENCIES.items():
        addon = root / "custom-addons" / name
        items = [r for r in FEATURES if r["module"] == name]
        deps = [dependency, *(r["enterprise_module"] for r in items if "enterprise_module" in r)]
        manifest = {"name": items[0]["name"], "depends": deps, "version": version + ".1.0.0", "data": []}
        model = items[0]["model"]
        declaration = "_name" if model.startswith("demo.") else "_inherit"
        body = ("from odoo import fields, models\n\nclass Fictional(models.Model):\n"
                f"    {declaration} = {model!r}\n    x_review = fields.Char()\n")
        if name == "demo_buy":
            body += "\n    def button_confirm(self):\n        return super().button_confirm()\n"
        if name == "demo_sync":
            manifest["external_dependencies"] = {"python": ["fictional_carrier_sdk"]}
        if name == "demo_access":
            manifest["data"].append("security/groups.xml")
            write(addon, "security/groups.xml", '<odoo><record id="review" model="res.groups">'
                  '<field name="name">Asset reviewer</field></record></odoo>')
        if name == "demo_site":
            manifest["data"].append("views/site.xml")
            write(addon, "views/site.xml", '<odoo><template id="portal"><div>Sample</div></template></odoo>')
        if name in {"demo_stock", "demo_ledger"}:
            manifest["data"].append("report.xml")
            write(addon, "report.xml", '<odoo><record id="summary" model="ir.actions.report">'
                  f'<field name="model">{model}</field></record></odoo>')
        write(addon, "__manifest__.py", repr(manifest) + "\n")
        write(addon, "__init__.py", "from . import sample\n")
        write(addon, "sample.py", body)


def scenario(root, parent, source, target):
    fictional_project(root, source)
    samples = _samples()
    for series in (source, target):
        for name, sha in samples[series]["files"].items():
            path = parent / series / name
            require(path.resolve() == path and path.is_relative_to(parent / series), "Unsafe sample path.")
            body = path.read_bytes()
            require(hashlib.sha256(body).hexdigest() == sha, "Wrong Community sample.")
            dest = root / series / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
    config = {"name": f"fictional-{source}e-to-{target}c", "synthetic": True,
              "source": {"version": source, "edition": "enterprise", "core_path": source,
                         "revision": samples[source]["revision"]},
              "target": {"version": target, "edition": "community", "core_path": target,
                         "revision": samples[target]["revision"]},
              "custom_addons": ["custom-addons"], "behavior": {"read_only": True, "include_tests": True},
              "options": {"features": FEATURES, "criticality": {"demo_ledger": "CRITICAL", "demo_sync": "HIGH"},
                          "effort": {"unit": "person_days"}}}
    result = analyze(root, validate(root, config))
    require(not result["source"]["coverage"]["enterprise"], "Expected a purely fictional edition assumption.")
    require(len(result["dependencies"]["roots"]) == 8 and len(result["paths"]) == 3, "Scenario scope changed.")
    require(all(not r["retirement_allowed"] for r in result["replacements"]), "Retirement gate changed.")
    return result


def reconcile(rows):
    keys = Counter(row[0] for row in rows)
    totals = Counter()
    for _, company, currency, _, amount in rows:
        totals[f"{company}/{currency}"] += amount
    return {"rows": len(rows), "duplicates": sorted(k for k in keys if keys[k] > 1),
            "archived": sum(int(r[3]) for r in rows), "totals": dict(totals)}


def run(parent, out):
    out.mkdir(parents=True, exist_ok=False)
    before = [("A", "East", "MMK", False, 5000000), ("B", "West", "MMK", True, 200000),
              ("C", "West", "USD", False, 200)]
    mismatch = [before[0], before[0], before[2]]
    results = {"scope": "Synthetic requirements, fictional private modules, unverified OCA names and reviewed public files.",
               "runtime": "NOT RUN", "production": "BLOCKED", "scenarios": [],
               "reconciliation": {"fictional_control": reconcile(before), "deliberate_mismatch": reconcile(mismatch),
                                  "decision": "Reject duplicate A, missing archived B and company imbalance. Finance review required."}}
    for src, dst in (("16.0", "20.0"), ("16.0", "19.0"), ("19.0", "20.0")):
        with TemporaryDirectory() as folder:
            data = scenario(Path(folder).resolve(), parent, src, dst)
        overview = {k: data[k] for k in ("name", "status", "risk_distribution", "paths", "vendor")}
        overview["effort"] = {k: data["estimate"][k] for k in ("unit", "basis", "optimistic", "expected", "pessimistic")}
        for key in ("source", "target"):
            overview[key] = {k: data[key][k] for k in ("version", "revision", "edition", "coverage", "file_count")}
        overview["decisions"] = [{k: r.get(k) for k in ("name", "module", "status", "oca", "retirement_allowed")}
                                 for r in data["replacements"] if r["scope"] == "feature"]
        results["scenarios"].append(overview)
        if (src, dst) != ("16.0", "20.0"):
            continue
        data["reconciliation"] = results["reconciliation"]
        for audience, formats in (("management", ("html", "markdown", "json")), ("technical", ("html", "csv", "json"))):
            for fmt in formats:
                ext = "md" if fmt == "markdown" else fmt
                (out / f"{audience}.{ext}").write_text(render(data, fmt, audience), encoding="utf-8")
        (out / "dependency-graph.mmd").write_text(data["dependencies"]["mermaid"] + "\n")
        for key in ("edition", "replacements", "dependencies", "risks", "estimate", "paths", "plan", "mappings"):
            (out / f"{key}.json").write_text(json.dumps(safe(data[key]), indent=2, sort_keys=True) + "\n")
    return safe(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help="reviewed Community subsets by version")
    parser.add_argument("--output", type=Path, required=True, help="new private directory")
    args = parser.parse_args()
    print(json.dumps(run(args.sources.resolve(), args.output), indent=2, sort_keys=True))
