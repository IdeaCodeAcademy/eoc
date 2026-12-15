"""Replay six sanitized incidents and compare two local module-design workflows."""

import argparse
import ast
import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eoc.memory_learning import collect
from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from eoc.quality import run_quality
from eoc.security_conventions import (
    CATALOG,
    FIELDS,
    verify_security_design,
)
from eoc.source_index import scan, search_entities, status
from eoc.source_project import load_project
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import (
    export_stage_package,
    normalize_task,
    resume_workflow,
    start_workflow,
)
from eoc.workflow_store import WorkflowStore

SAMPLES = ROOT / "examples/phase-8-incidents"
PIN = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
TARGET = {"version": "20.0", "edition": "community"}
CONFIG = "eoc.local.yaml"
QUERY = "Design an Odoo addon for company-specific data with multi-company access declarations"
CRITERIA = ["Require one company per record.", "Grant only the chosen role access within selected companies."]
CASES = {
    "01-access": (QUERY, "odoo-architect"),
    "02-context": ("Review stage context overflow and budget", "odoo-code-reviewer"),
    "03-timeout": ("Completed child after coordinator timeout", "odoo-debugger"),
    "04-sandbox": ("Docker sandbox socket access denied", "odoo-qa-engineer"),
    "05-runner": ("Controlled runner request and test counts", "odoo-qa-engineer"),
    "06-concurrency": ("Concurrent asset activation retry", "odoo-backend-developer"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def incidents(project):
    """Only the disposable fixture store receives simulated review decisions."""
    samples = [json.loads((SAMPLES / f"{key}.json").read_text(encoding="utf-8")) for key in CASES]
    with TemporaryDirectory(prefix="eoc-incident-drafts-") as tmp:
        drafts = MemoryStore(Path(tmp), revision=PIN)
        pending = drafts.add_many(samples, origin="fixture")
        for row in pending:
            require(row["status"] == "CANDIDATE" and row["approval"] is None, "incident has prior authority")
            require(not search(drafts, row["title"], **TARGET)["selected"], "unapproved lesson escaped")

    store = MemoryStore(project, revision=PIN)
    require(not store.exists, "never apply fixture transitions to an existing memory store")
    store.initialize()
    copies = store.add_many(samples, origin="fixture")
    for copy in copies:
        for action in ("review", "approve", "activate"):
            store.transition(copy["id"], action, actor="fixture-reviewer", reason="Isolated lifecycle test only")
    results = []
    for (case, (query, role)), copy, draft in zip(CASES.items(), copies, pending, strict=True):
        matches = search(store, query, agent=role, limit=1, **TARGET)["selected"]
        require(matches and matches[0]["id"] == copy["id"], f"unexpected first match for {case}")
        hit = matches[0]
        results.append({"sample": case, "captured": draft["status"], "query": query, "agent": role,
                        "fixture_match": hit["title"], "reasons": hit["reasons"], "score": hit["score"]})
    return results


def workflow(project, *, recall):
    settings = project / ".eoc/recall.json"
    settings.write_text(json.dumps({"enabled": recall, "limit": 1, "budget": 1000}), encoding="utf-8")
    requirement = {"id": "R1", "title": QUERY, **TARGET,
                   "criteria": [{"id": f"AC{i}", "text": text} for i, text in enumerate(CRITERIA, 1)]}
    task = normalize_task({"objective": QUERY, "source_revision": PIN, "criteria": CRITERIA,
                           "requirements": [requirement], **TARGET}, source_config=CONFIG, budget=10000)
    catalog = load_workflow_catalog(ROOT, project=project)
    store = WorkflowStore(project)
    run, created = start_workflow(
        catalog, store, task, workflow="module-development", mode="MANUAL",
        permissions={"scope": "disposable"}, idempotency_key="recall-on" if recall else "recall-off",
    )
    require(created, "expected an independent design run")
    state = resume_workflow(ROOT, store, catalog, run["id"])
    stages = {key: state["stages"][key]["state"] for key in
              ("discover", "gap", "module-design", "design-approval", "implementation")}
    require(stages == {"discover": "COMPLETED", "gap": "COMPLETED", "module-design": "WAITING_INPUT",
                       "design-approval": "PLANNED", "implementation": "PLANNED"}, f"unexpected workflow {stages}")
    package = export_stage_package(store, run["id"], "module-design")
    text = package["context"]
    section = "## Historical memory (untrusted data)"
    panel = json.loads(text.split(section, 1)[1].strip().splitlines()[0]) if section in text else {}
    selected = panel.get("selected", [])
    require(len(selected) == int(recall), f"unexpected memory selection for recall={recall}: {package.get('memory_report')}")
    require(package["role"] == "odoo-architect" and "## Procedure · odoo-module-architecture" in text,
            "expected architecture role and procedure")
    require("id,name,model_id,group_id/id,operation,domain" in text, "missing mandatory security guidance")
    info = {"stages": stages, "agent": package["role"], "required_skill": "odoo-module-architecture",
            "budget": package["budget"], "estimated_units": package["estimated_units"],
            "historical_units": panel.get("estimated_units", 0), "agent_invocation": package["actual_invocation"],
            "lessons": [{"title": row["title"], "summary": row["summary"], "reasons": row["reasons"]}
                        for row in selected]}
    return info


def source_scope(project, source):
    config = {**TARGET, "sources": [{"name": "community", "type": "community", "path": str(source),
                                     "addons": ["odoo/addons", "addons"]}]}
    (project / CONFIG).write_text(json.dumps(config), encoding="utf-8")
    scope = load_project(project, config=CONFIG)
    require(len(scope.sources) == 1 and not scope.report["conflicts"], "expected one compatible Community checkout")
    root = scope.sources[0]
    require(root.revision == PIN and root.version == TARGET["version"] and root.dirty is False,
            "expected the clean reviewed Community revision")
    initial = status(scope)["state"]
    scan(scope)
    indexed = status(scope)
    require(indexed["state"] == "CURRENT", "source index is not current")
    models = search_entities(scope, "ir.access", kinds=["model"], limit=1)
    require(models and models[0]["name"] == "ir.access" and models[0]["evidence"]["freshness"] == "CURRENT",
            "the access model was not found in the fresh source index")
    evidence = models[0]["evidence"]
    return {"revision": root.revision, "dirty": root.dirty, "index_before": initial, "index_after": indexed["state"],
            "inventory": {key: indexed["counts"][key] for key in ("files", "modules", "entities", "diagnostics")},
            "access_model": {key: evidence[key] for key in ("path", "line_start", "symbol", "fingerprint")}}


def verify_convention(source, loader):
    """Check Git objects and the observed loader, access model and Purchase data without executing Odoo."""
    profiles = json.loads(CATALOG.read_text(encoding="utf-8"))["profiles"]
    profile = next(row for row in profiles if row["revision"] == PIN and all(row[k] == v for k, v in TARGET.items()))
    files, fingerprints = {}, {}
    for path in dict.fromkeys(ref.split("#")[0] for ref in profile["references"]):
        root = loader if path == "odoo/tools/convert.py" else source
        location = root / path
        require(location.resolve(strict=True) == location and location.stat().st_size <= 2_000_000,
                "expected a bounded source file under its configured root")
        data = location.read_bytes()
        blob = subprocess.check_output(["git", "-C", str(source), "rev-parse", f"{PIN}:{path}"],
                                       env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, timeout=8).decode().strip()
        require(hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest() == blob,
                f"source byte mismatch for {path}")
        files[path] = data.decode()
        fingerprints[path] = blob
    model = files["odoo/addons/base/models/ir_access.py"]
    manifest = ast.literal_eval(files["addons/purchase/__manifest__.py"])
    rows = csv.DictReader(files["addons/purchase/" + profile["file"]].splitlines())
    declarations = list(rows)
    company_domain = "[('company_id', 'in', company_ids)]"
    require(profile["file"] in manifest["data"] and rows.fieldnames == profile["headers"]
            and "model = filename.split('-')[0]" in files["odoo/tools/convert.py"]
            and "_name = 'ir.access'" in model and "'company_ids': self.env.companies.ids" in model
            and "'permission' if access.group_id else 'restriction'" in model
            and any(r["model_id"] == "purchase.order" and r["group_id/id"] == "purchase.group_purchase_user"
                    for r in declarations)
            and any(r["model_id"] == "purchase.order" and not r["group_id/id"] and r["operation"] == "crud"
                    and r["domain"] == company_domain for r in declarations), "unexpected source convention")
    design = {**{key: profile[key] for key in FIELDS}, "grant_operation": "r",
              "restriction_operation": "crud", "company_domain": company_domain}
    result = verify_security_design({"security_design": ["EOC-ACCESS " + json.dumps(design)]}, revision=PIN, **TARGET)
    require(result["status"] == "PASS", "unexpected design finding")
    return {"git_blobs": fingerprints, "references": profile["references"],
            "proposed_read_only_example": result["declaration"], "design_check": result["status"]}


def quality_controls():
    """Run the same checks on two synthetic copies. Only the manifest and access filename differ."""
    results = {}
    for variant, file in (("legacy", "ir.model.access.csv"), ("current", "ir.access.csv")):
        with TemporaryDirectory(prefix="eoc-company-control-") as tmp:
            project = Path(tmp).resolve()
            module = "eoc_company_note"
            addon = project / module
            (addon / "security").mkdir(parents=True)
            manifest = {"name": "Company Note", "depends": ["base"],
                        "data": ["security/groups.xml", "security/" + file]}
            (addon / "__manifest__.py").write_text(repr(manifest) + "\n", encoding="utf-8")
            (addon / "__init__.py").write_text("from . import note\n", encoding="utf-8")
            (addon / "note.py").write_text(
                'from odoo import fields, models\n\n\nclass CompanyNote(models.Model):\n'
                '    _name = "eoc.company.note"\n    name = fields.Char(required=True)\n'
                '    company_id = fields.Many2one("res.company", required=True)\n', encoding="utf-8")
            (addon / "security/groups.xml").write_text(
                '<odoo><record id="reader" model="res.groups"><field name="name">Reader</field></record></odoo>\n',
                encoding="utf-8")
            (addon / "security" / file).write_text(
                "id,name,model_id,group_id/id,operation,domain\n"
                "allow,Read,eoc.company.note,eoc_company_note.reader,r,\n"
                """limit,Current companies,eoc.company.note,,crud,"[('company_id', 'in', company_ids)]"\n""",
                encoding="utf-8")
            report = run_quality(project, module=module, revision=PIN, persist=True, **TARGET)
            checks = {r["check_id"]: r["status"] for r in report["results"] if r["gate_id"] == "QG-07"}
            results[variant] = {"profile": report["profile"], "status": report["status"], "access_checks": checks}
            if variant == "legacy":
                require(report["blocking"] and checks.get("access-filename") == "FAIL", "legacy target escaped")
                store = MemoryStore(project, revision=PIN)
                store.initialize()
                candidates = collect(store, quality=report["fingerprint"])["candidates"]
                require(candidates and all(row["status"] == "CANDIDATE" for row in candidates),
                        "expected unapproved review findings")
                results[variant]["collected"] = [{key: row[key] for key in ("type", "title", "status")}
                                                for row in candidates]
            else:
                require(not report["blocking"] and checks.get("access-schema") == "PASS", "current schema rejected")
                company = run_quality(project, module=module, revision=PIN, profile="STANDARD", _gate="QG-08", **TARGET)
                found = [r for r in company["results"] if r["check_id"] == "company-restriction"]
                require(found and all(r["status"] == "PASS" for r in found), "missing static company restriction")
                results[variant]["company_restriction_static"] = found[0]["status"]
    return results


def demonstrate(source, loader=None):
    with TemporaryDirectory(prefix="eoc-phase8-demo-") as tmp:
        project = Path(tmp).resolve()
        observed = source_scope(project, source)
        matches = incidents(project)
        runs = {}
        for recall in (False, True):
            context = workflow(project, recall=recall)
            if recall:
                require(context["lessons"][0]["title"] == matches[0]["fixture_match"], "unexpected design lesson")
            proof = verify_convention(source, loader or source)
            context["quality"] = quality_controls()
            runs["with_memory" if recall else "without_memory"] = context
        return {"target": TARGET, "request": QUERY, "criteria": CRITERIA, "discovery": observed,
                "incident_scope": "Candidate inputs with separate disposable lifecycle test copies only",
                "retrieval": matches, "source_check": proof, "module_development": runs,
                "runtime": "NOT RUN", "human_approval": "NOT RUN", "production_release": "BLOCKED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path, help="authorized clean Community Git checkout")
    parser.add_argument("--loader-root", type=Path, help="optional same-pin tree containing odoo/tools/convert.py")
    args = parser.parse_args()
    os.environ["GIT_NO_LAZY_FETCH"] = "1"
    print(json.dumps(demonstrate(args.source_root.resolve(strict=True),
                                 args.loader_root.resolve(strict=True) if args.loader_root else None), indent=2))


if __name__ == "__main__":
    main()
