"""Run the fictional purchase ticket through fixture MCP and real local EOC ledgers."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eoc.knowledge import load_knowledge
from eoc.knowledge_index import search as knowledge_search
from eoc.mcp_proposals import (
    assess_proposal,
    capture_review,
    check_revision,
    external_reference,
    propose,
)
from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from eoc.quality import run_quality
from eoc.quality_store import get_report
from eoc.rules import load_catalog
from eoc.selection import Criteria, select
from eoc.source_index import entities, scan, status
from eoc.source_project import load_project
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import (
    export_stage_package,
    import_stage_result,
    normalize_task,
    resume_workflow,
    start_workflow,
)
from eoc.workflow_store import WorkflowStore, verify_artifact

ROOT_TASK = ROOT / "examples/phase-6-purchase-workflow/task.json"
PIN = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
TARGET = {"version": "20.0", "edition": "community"}
CONFIG = "eoc.local.yaml"
TICKET = "EOC-MCP-DEMO-001"
TITLE = "Purchase approval based on company threshold"
TERMS = ["Company A requires manager approval for purchase orders of 5,000,000 MMK or more.",
         "Company B must retain its existing behavior."]


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def _source(project, public):
    if public is None:
        # A minimal parser input without Odoo runtime code or any asserted revision.
        checkout = project / "synthetic"
        (checkout / "odoo").mkdir(parents=True)
        (checkout / "odoo/release.py").write_text('version_info = (20, 0, 0, "final")\n')
        module = checkout / "addons/purchase"
        module.mkdir(parents=True)
        (module / "__manifest__.py").write_text('{"name":"Purchase fixture","depends":[]}\n')
        (module / "models.py").write_text(
            'from odoo import fields, models\nclass Purchase(models.Model):\n'
            '    _name = "purchase.order"\n    company_id = fields.Many2one("res.company")\n'
            '    amount_total = fields.Monetary()\n    state = fields.Char()\n')
    else:
        checkout = public.resolve(strict=True)
    config = {**TARGET, "sources": [{"name": "community", "type": "community", "path": str(checkout)}]}
    (project / CONFIG).write_text(json.dumps(config))
    source = load_project(project, config=CONFIG)
    require(len(source.sources) == 1 and not source.report["conflicts"], "invalid source scope")
    root = source.sources[0]
    if public is not None:
        check_revision(root.revision, PIN)
        require(root.dirty is False and root.version == "20.0", "expected clean reviewed Community source")
    scan(source)
    info = status(source)
    require(info["state"] == "CURRENT", "stale discovery index")
    bindings = []
    if public is not None:
        for kind, symbol in (("field", "po_double_validation_amount"), ("method", "_approval_allowed")):
            matches = entities(source, kinds=kind, name=symbol, module="purchase")
            matches = [item for item in matches if item["path"].endswith(
                "/res_config_settings.py" if kind == "field" else "/purchase_order.py")]
            require(len(matches) == 1, "missing reviewed declaration")
            ref = matches[0]["evidence"]
            require(ref["revision"] == PIN and ref["freshness"] == "CURRENT", "stale source declaration")
            bindings.append({key: ref[key] for key in ("source", "path", "symbol", "line_start", "revision")})
    return source, {"kind": "PUBLIC_COMMUNITY_STATIC" if public else "SYNTHETIC_SOURCE",
                    "revision": root.revision, "index": info["state"], "declarations": bindings,
                    "inventory": {key: info["counts"][key] for key in ("files", "modules", "entities", "diagnostics")}}


def _memory(project):
    store = MemoryStore(project)
    require(not store.exists, "fixture decisions require a fresh private project")
    row = store.add(json.loads((ROOT / "templates/memory-lesson.yaml").read_text()), origin="fixture")
    for action in ("review", "approve", "activate"):
        store.transition(row["id"], action, actor="fixture-reviewer", reason="Private synthetic exercise only")
    (project / ".eoc/recall.json").write_text(json.dumps({"enabled": True, "budget": 950, "limit": 1}))
    hits = search(store, TITLE, agent="odoo-architect", limit=1, **TARGET)["selected"]
    require(hits and hits[0]["id"] == row["id"] and hits[0]["scope"] == "project", "memory retrieval failed")
    return hits[0]


def _task(ticket, indexed):
    # This demonstration is deliberately restricted to reviewed business facts.
    # An arbitrary issue body, stage, approval or extra fields cannot control the workflow.
    data = ticket["data"]
    require(data == {"ticket_id": TICKET, "title": TITLE, "description": " ".join(TERMS),
                     "acceptance_criteria": TERMS, "stage": "Analysis"},
            "fixture business facts changed, review before reuse")
    base = json.loads(ROOT_TASK.read_text())
    criteria = base["acceptance_criteria"]
    criteria[0]["text"] = "Confirm expected buyer behavior below the threshold before acceptance."
    base["requirements"][0]["criteria"] = [
        {**item, "evidence": [] if item["id"] == "PO-B-KEEP" else indexed["declarations"]} for item in criteria
    ]
    return normalize_task({**base, "objective": TITLE, "ticket": TICKET, "source_revision": indexed["revision"],
                           "ticket_digest": ticket["sha256"]}, source_config=CONFIG)


def _manual(store, run_id, package, outputs):
    data = {**package["identity"], "schema_version": 1, "outputs": outputs,
            "evidence": [{"reference": TICKET, "description": "Synthetic task only"}]}
    import_stage_result(store, run_id, package["stage_id"], data, actor="fixture-operator")


def _workflow(project, task, lesson):
    catalog = load_workflow_catalog(ROOT, project=project)
    store = WorkflowStore(project)
    params = {"workflow": "feature-development", "mode": "MANUAL", "permissions": {"scope": "disposable"},
              "idempotency_key": TICKET}
    run, created = start_workflow(catalog, store, task, **params)
    run_id = run["id"]
    same, duplicate = start_workflow(catalog, store, task, **params)
    require(created and not duplicate and same["id"] == run_id, "duplicate intake created another run")
    resume_workflow(ROOT, store, catalog, run_id)
    analyst = export_stage_package(store, run_id, "analyze")
    require(analyst["role"] == "odoo-business-analyst" and "odoo-requirement-analysis" in analyst["context"],
            "missing business analyst or requirement analysis")
    _manual(store, run_id, analyst, {"requirements": task["acceptance_criteria"]})
    resume_workflow(ROOT, store, catalog, run_id)
    design = export_stage_package(store, run_id, "design")
    require(design["role"] == "odoo-architect" and lesson["id"] in design.get("memory_report", {}).get("selected", []),
            "design did not include scoped memory")
    recommendation = ("Evaluate standard two-step approval for Company A and leave Company B unchanged. "
                      "Verify currency, effective rights, current settings and any separation-of-duties rule first.")
    _manual(store, run_id, design, {"architecture_design": recommendation})
    resume_workflow(ROOT, store, catalog, run_id)
    # Reopen the persisted run to observe the boundary rather than inferring it from the plan.
    store = WorkflowStore(project)
    run = store.snapshot(run_id)
    stages = {key: run["stages"][key]["state"] for key in (
        "analyze", "discover", "gap", "impact", "design", "design-approval", "implementation")}
    require(stages["design-approval"] == "WAITING_APPROVAL" and stages["implementation"] == "SKIPPED",
            "expected a pending design decision")
    artifacts = store.artifacts(run_id)
    require(all(verify_artifact(row, project_id=store.project_id, run_id=run_id) for row in artifacts),
            "workflow evidence failed integrity check")
    outputs = {row["stage_id"]: row["content"]["outputs"] for row in artifacts if row["kind"] == "stage-result"}
    gap = outputs["gap"]["gap_evidence"]["requirements"][0]["criteria"]
    discovery = outputs["discover"]["discovery_evidence"]
    rules = select(load_catalog(ROOT), Criteria(tasks=("discovery",), **TARGET))["selected"]
    knowledge = knowledge_search(load_knowledge(ROOT), "purchase approval", module="purchase", limit=2, **TARGET)
    require(discovery["candidates"] and rules and knowledge, "missing canonical evidence")
    return store, run_id, {
        "mode": run["mode"], "states": stages, "duplicate_intake_reused": True,
        "artifacts_verified": len(artifacts), "model_invocation": analyst["actual_invocation"],
        "analyst": analyst["role"], "skill": "odoo-requirement-analysis", "architect": design["role"],
        "rule_ids": [row["id"] for row in rules], "knowledge_ids": [hit["id"] for hit in knowledge],
        "source_candidates": len(discovery["candidates"]),
        "gap": [{"criterion": row["id"], "classification": row["classification"],
                 "matched_references": len(row["evidence"])} for row in gap],
        "design_units": design["estimated_units"], "design_memory_units": design["memory_report"]["estimated_units"],
        "historical_lesson": {key: lesson[key] for key in ("title", "summary", "scope", "freshness")},
        "recommendation": recommendation, "source_support": "RECHECK_REQUIRED" if not task["source_revision"]
        else "Pinned standard option identified. Business fit and runtime remain unverified.",
    }


def _quality(project, run_id, revision):
    observations = {}
    for gate in ("QG-01", "QG-02"):
        report = run_quality(project, changes=[], profile="STANDARD", query="purchase approval amount",
                             source_config=CONFIG, persist=True, revision=revision, purpose="verification",
                             workflow_run_id=run_id, stage_id="design", _gate=gate, **TARGET)
        saved = get_report(project, fingerprint=report["fingerprint"])
        require(saved and saved["scope"]["workflow_run_id"] == run_id, "quality evidence missing")
        checks = [{"check": r["check_id"], "status": r["status"]} for r in saved["results"]]
        observations[gate] = {"fingerprint": report["fingerprint"], "observations": checks}
    return observations


def _proposals(store, run_id, refs, quality, repository):
    evidence = [ref["content_sha256"] for ref in refs] + [gate["fingerprint"] for gate in quality.values()]
    revision = repository["revision"]
    requests = (
        ("gitlab", repository["repository"], "draft_merge_request", {
            "title": "Draft purchase approval verification plan", "target_branch": repository["branch"],
            "source_branch": "proposal/eoc-mcp-demo-001", "summary":
            "Review boundary cases and Company B baseline. No branch or change exists. "
            "Consider a documentation or test change only after design approval.",
        }),
        ("odoo", TICKET, "ticket_update", {
            "status": "Review", "summary": "Evaluate existing company configuration. "
            "Confirm manager self-approval, currency treatment and Company B baseline before any action.",
        }),
    )
    proposals = []
    for name, target, operation, changes in requests:
        draft = propose(store, run_id, connector=name, target=target, operation=operation, changes=changes,
                        evidence=evidence, revision=revision, stage_id="design-approval")
        review = assess_proposal(store, run_id, draft, current_revision=revision)
        require(review["approval"] == "PENDING" and not review["allowed"], "unexpected authorization")
        proposals.append({"draft": draft, "assessment": review})
    return proposals


async def demonstrate(public=None):
    """No parameter can replace the fixture peers or choose request credentials."""
    from eoc.mcp_client import (
        compare_odoo,
        fixture_connectors,
        inspect_connector,
        read_connector,
    )

    peers = fixture_connectors()
    info = await inspect_connector(peers, "odoo")
    require(info["fixture"] and {"ticket", "model"} <= set(info["operations"]),
            "missing fictional Odoo ticket capabilities")
    ticket = await read_connector(peers, "odoo", "ticket", {"ticket_id": TICKET})
    model = await read_connector(peers, "odoo", "model", {"model": "purchase.order"})
    gitlab = await read_connector(peers, "gitlab", "project", {})
    refs = [external_reference(result, connector=name, operation=op, fixture=True)
            for result, name, op in ((ticket, "odoo", "ticket"), (model, "odoo", "model"),
                                     (gitlab, "gitlab", "project"))]
    repo = gitlab["data"]
    require(repo.get("revision_evidence") == "RETURNED" and repo.get("repository") == "demo/approval"
            and repo.get("branch") == "20.0", "unexpected GitLab fixture target")
    check_revision(repo.get("revision"), PIN)
    with TemporaryDirectory(prefix="eoc-ticket-") as tmp:
        project = Path(tmp).resolve()
        source, indexed = _source(project, public)
        comparison = compare_odoo(source, model)
        require(comparison["source_model"] is True and comparison["fixture"], "missing model evidence")
        task = _task(ticket, indexed)
        lesson = _memory(project)
        store, run_id, workflow = _workflow(project, task, lesson)
        quality = _quality(project, run_id, indexed["revision"])
        candidate = capture_review(project, result=ticket, connector="odoo", operation="ticket",
                                   fixture=True, report_id=quality["QG-02"]["fingerprint"], run_id=run_id, confirm=True)
        require(candidate["status"] == "CANDIDATE", "connector evidence must remain unapproved")
        proposals = _proposals(store, run_id, refs, quality, repo)
        return {
            "schema_version": 1, "connector_scope": "Fictional local STDIO peers only",
            "initialized": {key: info[key] for key in ("name", "status", "protocol", "operations", "fixture")},
            "references": refs, "ticket": ticket["data"], "criteria": task["acceptance_criteria"],
            "discovery": indexed, "runtime_metadata_comparison": comparison,
            "workflow": workflow, "quality": quality, "learning_candidate": candidate,
            "implementation_proposal": [
                "Verify Company A's effective purchase policy, currency and user roles before making changes.",
                "Evaluate two-step approval with a company-currency minimum of 5,000,000 if the currency is MMK.",
                "Preserve Company B settings. Compare its matched pre-change and post-change cases.",
                "Reassess any extension only if verified requirements cannot be met by standard behavior.",
            ],
            "verification_plan": [
                "Obtain baseline behavior and applicable exchange rate and rounding rules.",
                "Use ordinary buyers and managers at 4,999,999, 5,000,000 and 5,000,001 MMK.",
                "Check denied direct approval, manager self-approval and alternate entry points.",
                "Check Company B alone, both companies selected and switching the active company.",
            ],
            "proposals": proposals, "live_connectors": "NOT RUN", "runtime_tests": "NOT RUN",
            "external_writes": 0, "human_approval": "NOT RUN", "production_release": "BLOCKED",
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--community", type=Path, help="clean authorized Community source at the recorded pin")
    options = parser.parse_args()
    print(json.dumps(asyncio.run(demonstrate(options.community)), indent=2))

