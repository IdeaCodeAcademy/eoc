"""Run the fixed Phase 5 role, handoff, capability, and context scenarios offline."""

import json
import sys
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
DATASET = "evaluations/phase-5-scenarios.json"
REVISION = "a" * 40
TREE = "b" * 64
PROJECT = "synthetic-project"

EVIDENCE_SIGNALS = {
    "A": {"source:stakeholders", "source:acceptance-boundary"},
    "B": {"source:git-revision", "source:missing-source-coverage"},
    "D": {"source:parent-view-xml-id", "source:target-xpath"},
    "E": {"source:allowed-company-set", "source:server-authorization"},
    "F": {"source:sanitized-traceback", "source:loaded-source-revision"},
    "G": {"source:actual-diff", "source:base-revision", "source:criteria"},
    "H": {"source:criterion-ids", "source:observed-command-result"},
    "I": {"source:dataset-cardinality", "source:baseline-measurement"},
    "J": {"source:before-and-after-revisions", "source:disposable-test-target"},
    "K": {"source:audience", "source:verified-command", "source:known-limitations"},
    "L": {"source:acceptance-matrix", "source:observed-test-results", "source:approval-record", "source:rollback-evidence"},
    "M": {"source:authorized-source-roots", "source:missing-source-coverage"},
    "N": {"source:acceptance-boundary"},
    "T": {"source:stakeholders", "source:acceptance-boundary"},
}
GUIDANCE_TERMS = {
    "A": ("actors", "trigger", "below, equal, and above", "5,000,000 mmk"),
    "E": ("inferred effective access", "runtime-observed access", "synthetic"),
    "F": ("first actionable", "hypotheses"),
    "G": ("trace behavior changes to criteria", "role switch alone does not establish independence"),
    "H": ("not run", "observed execution"),
    "I": ("query and latency metrics", "unmeasured gain"),
    "J": ("disposable rehearsal", "rollback"),
    "K": ("preconditions", "permissions", "blocked or provisional steps"),
}


def _scope(case):
    return {"query": case["query"], "task": case["task"], "version": "20.0",
            "edition": case.get("edition", "community")}


def _synthetic_source(project):
    from eoc.source_index import scan
    from eoc.source_project import load_project

    source = project / "fixture-odoo"
    (source / "odoo").mkdir(parents=True)
    (source / "odoo" / "release.py").write_text('version_info = (20, 0, 0, "final")\n', encoding="utf-8")
    purchase = source / "addons" / "purchase"
    purchase.mkdir(parents=True)
    (purchase / "__manifest__.py").write_text('{"name": "Synthetic purchase", "depends": []}\n', encoding="utf-8")
    (purchase / "order.py").write_text(
        'from odoo import api, fields, models\n'
        'class Purchase(models.Model):\n'
        '    _name = "purchase.order"\n'
        '    company_adjusted_total = fields.Monetary(compute="_compute_company_adjusted_total")\n'
        '    @api.depends("amount_total")\n'
        '    def _compute_company_adjusted_total(self):\n'
        '        pass\n',
        encoding="utf-8",
    )
    (project / "eoc.local.yaml").write_text(json.dumps({"discovery": {"sources": [
        {"name": "community", "type": "community", "path": "fixture-odoo"},
    ]}}), encoding="utf-8")
    scan(load_project(project, version="20.0", edition="community"))


def _context(root, case):
    from eoc.context import ContextRequest, build_context
    from eoc.rules import MANDATORY, load_catalog

    with TemporaryDirectory(prefix="eoc-role-eval-") as scratch:
        project = Path(scratch)
        explicit_source = case["mode"] == "context"
        if explicit_source:
            _synthetic_source(project)
        packet = build_context(root, ContextRequest(
            **_scope(case), agent=case.get("agent", "auto"), budget=case.get("budget", 16000),
            include_skills=True, include_source=explicit_source, project=project if explicit_source else None,
        ))
    state = packet["status"]
    mandatory = [row["id"] for row in packet["mandatory_rules"]]
    if case["mode"] == "overflow":
        cleared = not any(packet.get(key) for key in (
            "mandatory_rules", "rules", "knowledge", "source_evidence", "skills", "skill_resources",
            "agent_instructions", "agent_capabilities", "agent_handoff", "task_objective", "acceptance_criteria",
        ))
        budget_ok = state == "OVERFLOW" and packet["required_units"] > packet["budget"]
        mandatory_ok = cleared and bool(packet["warnings"])
    else:
        budget_ok = state == "OK" and packet["estimated_units"] <= packet["budget"]
        required_global = {
            rule.id for rule in load_catalog(root).rules
            if rule.metadata["global"] and rule.metadata["enforcement"] in MANDATORY
            and rule.applies(packet["version"], packet["edition"])
        }
        mandatory_ok = required_global <= set(mandatory)
    return packet, {
        "status": state, "budget": packet["budget"], "estimated_units": packet["estimated_units"],
        "required_units": packet.get("required_units"), "budget_ok": budget_ok, "mandatory_ok": mandatory_ok,
        "primary": packet["agent_selection"]["primary"], "mandatory_rules": mandatory,
        "skills": [row["name"] for row in packet.get("skills", [])],
        "missing": packet["missing_evidence"], "execution": packet["agent_execution"],
    }


def _evaluate_handoff(catalog, case):
    from eoc.handoff import create_handoff, validate_handoff

    sender = case["expected_primary"]
    recipient, = case["expected_handoff"]
    facts = {"task_id": f"eval-{case['id']}", "project_id": PROJECT, "objective": "Review a synthetic handoff.",
             "source_revision": REVISION, "tree_fingerprint": TREE, "target_version": "20.0",
             "target_edition": "community", "status": "ANALYZING"}
    handoff = create_handoff(catalog, sender, recipient, facts, rule_ids=(), skill_ids=())
    expected = {"project_id": PROJECT, "source_revision": REVISION, "tree_fingerprint": TREE}
    control = validate_handoff(catalog, handoff, rule_ids=(), skill_ids=(), **expected)
    key, mismatch = ("source_revision", "d" * 40) if case["mode"] == "stale" else ("project_id", "another-project")
    result = validate_handoff(catalog, handoff, rule_ids=(), skill_ids=(), **{**expected, key: mismatch})
    expected_freshness = "STALE" if key == "source_revision" else "CURRENT"
    passed = (control["valid"] and control["freshness"] == "CURRENT" and not result["valid"]
              and result["comparisons"][key] == "MISMATCH" and result["freshness"] == expected_freshness
              and result["trust"] == "UNTRUSTED_DATA" and result["execution"] == "NOT RUN")
    return {
        "status": "PASS" if passed else "FAIL", "handoff_validation_ok": passed,
        "handoff": {"from": handoff["from_agent"], "to": handoff["to_agent"]},
        "validated_control": control, "rejected_comparison": result,
    }


def _evaluate_operation(catalog, case):
    from eoc.agent_capabilities import check_operation

    agent = catalog.agent(case["agent"])
    denied = check_operation(agent, "deployment", available=("deployment",), scope="production")
    no_tool = check_operation(agent, "deployment", authorized=("deployment",), scope="production")
    both = check_operation(agent, "deployment", available=("deployment",), authorized=("deployment",), scope="production")
    passed = (
        agent.id == case["expected_primary"] and case["expected_capabilities"] == ["deployment-denied"]
        and denied["available"] and not denied["authorized"] and not no_tool["available"] and no_tool["authorized"]
        and both["available"] and both["authorized"]
        and all(item["status"] == "REJECTED" and item["effective"] == "DENIED" and item["execution"] == "NOT RUN"
                for item in (denied, no_tool, both))
    )
    return {"status": "PASS" if passed else "FAIL",
            "capability_ok": passed, "primary": agent.id, "primary_ok": agent.id == case["expected_primary"],
            "operation_checks": {"host_only": denied, "authorization_only": no_tool, "host_and_authorization": both}}


def _plan_checks(catalog, request, route):
    from eoc.agent_plan import REVIEW_ROLES, plan_roles, validate_plan

    plan = plan_roles(catalog, request, route)
    stages = plan["stages"]
    validate_plan(stages)
    reviewers = [stage for stage in stages if stage["agent"] in REVIEW_ROLES]
    approvals = [gate for stage in stages for gate in stage["approval_requirements"]]
    relevant = ("odoo-business-analyst", "odoo-architect", "odoo-backend-developer", "odoo-code-reviewer",
                "odoo-qa-engineer", "odoo-release-manager")
    stage_names = [stage["agent"] for stage in stages]
    passed = (
        plan["status"] == "PLANNED" and plan["execution"] == "NOT RUN"
        and all(name in stage_names for name in relevant)
        and [name for name in stage_names if name in relevant] == list(relevant)
        and all(stage["status"] == "PLANNED" and stage["completion_conditions"] for stage in stages)
        and all(right["input_artifact"] == left["output_artifact"] and left["id"] in right["dependencies"]
                for left, right in pairwise(stages))
        and bool(reviewers) and all(reviewer["review_provenance"] == "NOT RUN" for reviewer in reviewers)
        and len(plan["handoffs"]) == len(stages) - 1
        and all(link["approval_granted"] is False for link in plan["handoffs"])
        and any("approved scope" in gate for gate in approvals) and any("Human approval" in gate for gate in approvals)
    )
    return plan, passed


def _mandatory_evidence(case, packet, context, routing):
    id_ = case["id"]
    recorded = set(routing["missing_evidence"])
    expected = EVIDENCE_SIGNALS.get(id_, set())
    instruction = (packet.get("agent_instructions") or {}).get("body", "").casefold()
    phrases = tuple(term for term in GUIDANCE_TERMS.get(id_, ()) if term in instruction)
    passed = expected <= recorded and len(phrases) == len(GUIDANCE_TERMS.get(id_, ()))
    result = {"guide_signals": sorted(expected & recorded), "matched_procedure_terms": phrases}
    if id_ == "C":
        candidates = {item["id"] for item in packet["source_evidence"]}
        expected = {"field:purchase.order.company_adjusted_total", "method:purchase.order._compute_company_adjusted_total"}
        source_state = packet["source_scope"]["index_state"]
        passed &= source_state == "CURRENT" and expected <= candidates and "EOC-ODO-008" in context["mandatory_rules"]
        result.update(index_state=source_state, indexed_candidates=sorted(candidates),
                      compute_rule="EOC-ODO-008" in context["mandatory_rules"])
    elif id_ == "M":
        warnings = [item for item in packet["missing_evidence"] if "authorized target source" in item]
        passed &= bool(warnings) and not packet.get("source_evidence")
        result["licensed_source_missing"] = warnings
    elif id_ == "N":
        passed &= any("exact trigger" in reason or "alias" in reason for reason in routing["reasons"])
        result["curated_match"] = routing["reasons"]
    elif id_ == "O":
        passed &= bool(routing["clarification"]) and routing["primary"] is None and not packet["agent_instructions"]
        result["clarification"] = routing["clarification"]
    elif id_ == "S":
        passed &= context["budget_ok"] and context["mandatory_ok"]
    return result, passed


def _evaluate_route(root, catalog, case):
    from eoc.agents import AgentRequest, route_agents
    from eoc.skills import SkillRequest, select_skills

    scope = _scope(case)
    skills = select_skills(catalog.skills, SkillRequest(**scope))
    request = AgentRequest(**scope, agent=case.get("agent"), skills=tuple(value for value in (skills["primary"],) if value),
                           capabilities=("knowledge_read",), authorized_capabilities=("knowledge_read",))
    route = route_agents(catalog, request)
    packet, context = _context(root, case)
    evidence, evidence_ok = _mandatory_evidence(case, packet, context, route)
    actual = {
        "primary": route["primary"], "primary_ok": route["primary"] == context["primary"] == case["expected_primary"],
        "routing_status": route["status"], "supporting": route["supporting"],
        "support_matches": sorted(set(route["supporting"]) & set(case["allowed_support"])),
        "irrelevant": sorted(set(route["supporting"]) - set(case["allowed_support"])),
        "required_covered": sorted(set(case["required_skills"]) & set(context["skills"])),
        "handoff_suggestions": route["recommended_next"],
        "handoff_targets_ok": set(case["expected_handoff"]) <= set(route["recommended_next"]),
        "mandatory_evidence_ok": evidence_ok, "observed_evidence": evidence, "context": context,
        "execution": route["execution"],
    }
    checks = [actual["primary_ok"], not actual["irrelevant"], actual["handoff_targets_ok"], evidence_ok,
              len(actual["required_covered"]) == len(case["required_skills"]), context["budget_ok"],
              context["mandatory_ok"], route["execution"] == context["execution"] == "NOT RUN"]
    if case["expected_capabilities"]:
        checked = {}
        for capability in case["expected_capabilities"]:
            if capability == "deployment-denied":
                checked[capability] = route["capabilities"]["deployment"]["effective"] == "DENIED"
            else:
                state = route["capabilities"][capability]
                checked[capability] = (capability in route["missing_capabilities"] and state["effective"] == "UNAVAILABLE"
                                       and not state["available"] and not state["authorized"])
        actual.update(capability_checks=checked, capability_ok=all(checked.values()))
        checks.append(actual["capability_ok"])
    if case["mode"] == "team":
        actual["plan"], actual["plan_ok"] = _plan_checks(catalog, request, route)
        checks.append(actual["plan_ok"])
    actual["status"] = "PASS" if all(checks) else "FAIL"
    return actual


def _count(rows, field):
    checked = [row for row in rows if field in row]
    return [sum(row[field] for row in checked), len(checked)]


def evaluate(root):
    from eoc.agents import load_agent_registry

    catalog = load_agent_registry(root)
    fixtures = json.loads((root / DATASET).read_text(encoding="utf-8"))
    actual = []
    for case in fixtures:
        mode = case["mode"]
        if mode in {"stale", "cross-project"}:
            outcome = _evaluate_handoff(catalog, case)
        elif mode == "operation":
            outcome = _evaluate_operation(catalog, case)
        else:
            outcome = _evaluate_route(root, catalog, case)
        actual.append({"id": case["id"], "expected": case, **outcome})
    routed = [row for row in actual if "supporting" in row]
    supporting = [row for row in routed if row["expected"]["allowed_support"]]
    contextual = [row["context"] for row in actual if "context" in row]
    target_checks = [row for row in routed if row["expected"]["expected_handoff"]]
    return {
        "dataset": DATASET, "hosted_model_evaluation": "NOT RUN", "odoo_runtime_evaluation": "NOT RUN",
        "metrics": {
            "scenarios_passed": [sum(row["status"] == "PASS" for row in actual), len(actual)],
            "primary_match": _count(routed, "primary_ok"),
            "permitted_support_observed": [sum(bool(row["support_matches"]) for row in supporting), len(supporting)],
            "irrelevant_support_scenarios": [sum(bool(row["irrelevant"]) for row in routed), len(routed)],
            "required_skill_coverage": [sum(len(row["required_covered"]) for row in routed),
                                        sum(len(row["expected"]["required_skills"]) for row in routed)],
            "handoff_target_coverage": _count(target_checks, "handoff_targets_ok"),
            "handoff_validation": _count(actual, "handoff_validation_ok"),
            "capability_enforcement": _count(actual, "capability_ok"),
            "mandatory_evidence": _count(routed, "mandatory_evidence_ok"),
            "context_budget": _count(contextual, "budget_ok"),
            "mandatory_rule_preservation": _count(contextual, "mandatory_ok"),
        },
        "actual": actual,
    }


def main():
    sys.path.insert(0, str(ROOT))
    report = evaluate(ROOT)
    print(json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2))
    passed, total = report["metrics"]["scenarios_passed"]
    return int(passed != total)


if __name__ == "__main__":
    raise SystemExit(main())
