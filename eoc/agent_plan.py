"""Plan ordered role handoffs without executing a workflow."""

import re
from itertools import pairwise

BUSINESS = ("odoo-business-analyst", "odoo-source-researcher", "odoo-functional-consultant", "odoo-gap-analyst")
ENGINEERING = {
    "odoo-backend-developer", "odoo-frontend-developer", "odoo-report-developer", "odoo-integration-engineer",
    "odoo-migration-engineer", "odoo-devops-engineer",
}
REVIEW_ROLES = {"odoo-code-reviewer", "odoo-security-reviewer", "odoo-qa-engineer", "odoo-release-manager"}
REVIEW_METHODS = {"same_ai_session", "separate_ai_session", "separate_model", "human", "deterministic_validator"}
STAGE_ARTIFACTS = {
    "odoo-business-analyst": "criterion-level requirements and open decisions",
    "odoo-source-researcher": "revision-scoped declaration and override evidence",
    "odoo-functional-consultant": "standard behavior and configuration comparison",
    "odoo-gap-analyst": "criterion-level fit and gap classification",
    "odoo-architect": "smallest design decision and rollback conditions",
    "odoo-code-reviewer": "evidence-backed findings and regression requests",
    "odoo-qa-engineer": "criterion coverage and verification evidence status",
    "odoo-release-manager": "readiness recommendation and outstanding approvals",
}


def review_provenance(method: str, *, evidence: str) -> dict:
    if method not in REVIEW_METHODS or not isinstance(evidence, str) or not evidence.strip():
        raise ValueError("review provenance needs a recognized review method and evidence identifier")
    return {"method": method, "evidence": evidence, "independence": (
        "SAME_SESSION" if method == "same_ai_session" else "DETERMINISTIC_CHECK" if method == "deterministic_validator"
        else "SEPARATION_RECORDED"
    )}


def validate_plan(stages: list[dict]) -> None:
    pending = {stage["id"]: set(stage["dependencies"]) for stage in stages}
    if len(pending) != len(stages):
        raise ValueError("duplicate plan stage")
    if any(deps - pending.keys() for deps in pending.values()):
        raise ValueError("unknown plan stage dependency")
    while pending:
        ready = {name for name, deps in pending.items() if not deps}
        if not ready:
            raise ValueError("cycle in plan dependencies")
        pending = {name: deps - ready for name, deps in pending.items() if name not in ready}
    complete = set()
    for stage in stages:
        if set(stage["dependencies"]) - complete:
            raise ValueError("plan stage is out of dependency order")
        complete.add(stage["id"])


def plan_roles(catalog, request, routing: dict) -> dict:
    from .target_selection import agents_for

    catalog = agents_for(catalog, request.version, request.edition)
    primary = routing["primary"]
    if primary is None:
        return {"mode": "TEAM_PLAN", "status": "NEEDS_INFORMATION", "stages": [], "handoffs": [],
                "clarification": routing["clarification"], "execution": "NOT RUN"}
    available = catalog.agents
    query = request.query.casefold()
    implementation = primary in ENGINEERING or bool(re.search(r"\b(implement|build|develop|add|migrate)\b", query))
    business = primary in BUSINESS or bool(re.search(r"\b(approval|workflow|requirement|configuration)\b", query))
    allowed = {id_ for id_, item in available.items()
               if (request.version is None or "*" in item.metadata["supported_versions"]
                   or request.version in item.metadata["supported_versions"])
               and (request.edition is None or request.edition in item.metadata["supported_editions"])}
    if implementation:
        engineer = primary if primary in ENGINEERING else (
            "odoo-integration-engineer" if re.search(r"\b(api|webhook|integration)\b", query) else
            "odoo-frontend-developer" if re.search(r"\b(view|owl|frontend)\b", query) else "odoo-backend-developer"
        )
        order = [*(BUSINESS if business else ("odoo-source-researcher",)), "odoo-architect", primary, engineer,
                 "odoo-code-reviewer", "odoo-qa-engineer", "odoo-release-manager"]
    elif primary in BUSINESS:
        order = [primary, *(role for role in BUSINESS if role in {"odoo-source-researcher", "odoo-functional-consultant",
                                                                    "odoo-gap-analyst"} and role != primary)]
    else:
        order = [primary, *routing.get("supporting", ())]
    roles = list(dict.fromkeys(role for role in order if role in allowed))
    stages = []
    for index, role in enumerate(roles):
        metadata = available[role].metadata
        output = STAGE_ARTIFACTS.get(role, "reviewable " + metadata["role"].replace("_", " ") + " artifact")
        parent = stages[-1] if stages else None
        gates = []
        if role in ENGINEERING:
            gates.append("User-approved scope before any implementation or runtime work.")
        if role == "odoo-release-manager":
            gates.append("Human approval is required for production deployment outside this plan.")
        stages.append({"id": f"stage-{index + 1:02}", "agent": role,
                       "input_artifact": parent["output_artifact"] if parent else "authorized task brief",
                       "output_artifact": output, "required_skills": metadata["required_skills"],
                       "dependencies": [parent["id"]] if parent else [], "approval_requirements": gates,
                       "completion_conditions": metadata["verification"], "stop_conditions": metadata["stop_conditions"],
                       "review_provenance": "NOT RUN" if role in REVIEW_ROLES else None, "status": "PLANNED"})
    validate_plan(stages)
    links = [{"from_agent": left["agent"], "to_agent": right["agent"], "artifact": left["output_artifact"],
              "status": "PLANNED" if right["agent"] in available[left["agent"]].metadata["handoff_targets"]
              else "OPERATOR_HANDOFF_REQUIRED", "approval_granted": False}
             for left, right in pairwise(stages)]
    return {"mode": "TEAM_PLAN", "status": "PLANNED", "primary": primary, "stages": stages, "handoffs": links,
            "execution": "NOT RUN"}
