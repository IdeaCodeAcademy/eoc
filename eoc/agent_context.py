"""Assemble a single reviewed role and an optional verified-data handoff."""

import json
import re
from dataclasses import dataclass, replace
from html import escape
from pathlib import Path

from .agent_capabilities import declared_state, load_capability_policy
from .agent_cli import read_portable_file, references
from .context import private_like
from .rules import safe_path
from .skill_context import current_source_signals

WARNING = "This role is a planning and context boundary. The host and user authorize actions. Role execution: NOT RUN."
MARKDOWN_META = re.compile(r"([\\`*_\[\]{}#!~|:])")


@dataclass
class AgentLayer:
    selection: dict
    instructions: dict | None
    capabilities: dict
    objective: str | None
    criteria: list[dict]
    handoff: dict | None
    rule_ids: tuple[str, ...]
    knowledge: tuple[str, ...]
    requested_skills: tuple[str, ...]
    missing: list[str]

    def apply(self, packet):
        packet.update(agent_selection=self.selection, agent_instructions=self.instructions,
                      agent_capabilities=self.capabilities, task_objective=self.objective,
                      acceptance_criteria=self.criteria, agent_handoff=self.handoff, agent_execution="NOT RUN")
        packet["warnings"].append(WARNING)
        packet["missing_evidence"].extend(self.missing)

    def overflow(self, packet):
        packet.update(agent_instructions=None, agent_capabilities={}, task_objective=None,
                      acceptance_criteria=[], agent_handoff=None)
        if self.selection["primary"]:
            packet["missing_evidence"].append(f"Required agent instructions and capability envelope: {self.selection['primary']}.")


def agent_catalog_and_policy(root, request):
    from .agents import load_agent_registry
    from .target_selection import agents_for

    catalog = load_agent_registry(root, project=request.project, extension_config=request.agent_config,
                                  skill_config=request.skill_config)
    policy = load_capability_policy(request.project, request.capability_policy)
    return agents_for(catalog, request.version, request.edition, revision=request.community_revision), policy


def allow_source(request, catalog, policies):
    if request.operation_scope == "production" or any(declared_state(layer.get("source_read", True)) in {"DENIED", "UNAVAILABLE"}
                                                       for layer in policies.values()):
        return False
    if request.agent == "auto":
        return True
    meta = catalog.agent(request.agent).metadata
    state = declared_state(meta["capabilities"].get("source_read", False))
    return state not in {"DENIED", "UNAVAILABLE"} and "source_read" in meta["allowed_operations"]


def _task_data(root, catalog, request, primary, source):
    handoff = None
    objective = request.objective or request.query
    criteria = []
    if request.handoff is not None:
        from .handoff import validate_handoff

        if request.project is None or not request.project_id:
            raise ValueError("--handoff requires --project and an observed --project-id")
        path = safe_path(Path(request.project).resolve(strict=True), request.handoff)
        document = read_portable_file(path)
        observed_revision = request.expected_revision
        if observed_revision is None and source is not None and source["scope"]["index_state"] == "CURRENT":
            revisions = {row["evidence"]["revision"] for row in source["findings"] if row.get("evidence", {}).get("revision")}
            if len(revisions) == 1:
                observed_revision = next(iter(revisions))
        if document.get("source_revision") and not observed_revision:
            raise ValueError("handoff provenance requires an observed source revision")
        if document.get("tree_fingerprint") and not request.tree_fingerprint:
            raise ValueError("handoff provenance requires an observed working-tree fingerprint")
        result = validate_handoff(catalog, document, **references(root, catalog), project_id=request.project_id,
                                  source_revision=observed_revision, tree_fingerprint=request.tree_fingerprint,
                                  target_version=request.version, target_edition=request.edition)
        if not result["valid"]:
            codes = ", ".join(item["code"] for item in result["findings"])
            raise ValueError(f"handoff validation failed: {codes}")
        if primary != document["to_agent"]:
            raise ValueError("handoff recipient must match the selected role")
        objective = request.objective or document["objective"]
        criteria = list(document["acceptance_criteria"])
        handoff = {key: value for key, value in document.items() if key not in {"objective", "acceptance_criteria"}}
        handoff["trust"] = "UNTRUSTED_DATA"
    by_id = {criterion["id"]: criterion for criterion in criteria}
    for criterion in request.criteria:
        id_, separator, description = criterion.partition("=")
        if not separator or not id_ or not description.strip() or not all(c.isascii() and (c.isalnum() or c in "-_") for c in id_):
            raise ValueError("--criterion requires ID=DESCRIPTION")
        if id_ in by_id:
            raise ValueError("duplicate acceptance criterion")
        by_id[id_] = {"id": id_, "description": description.strip(), "status": "PROPOSED", "required": True}
    if private_like((objective, by_id, handoff)):
        raise ValueError("review the objective, acceptance criteria or handoff for restricted material")
    return objective, list(by_id.values()), handoff


def build_agent_layer(root, catalog, policies, request, source):
    from .agents import AgentRequest, route_agents
    from .skills import SkillRequest, select_skills

    evidence, source_warnings = current_source_signals(source)
    available = {"knowledge_read", *request.agent_available}
    authorized = {"knowledge_read", *request.agent_authorized}
    if source is not None and source["scope"]["index_state"] == "CURRENT" and not source["scope"]["source_conflicts"]:
        available.update({"source_read", "source_discovery"})
        authorized.update({"source_read", "source_discovery"})
    skill_hints = request.skill_names
    if request.include_skills and not skill_hints:
        matched = select_skills(catalog.skills, SkillRequest(query=request.query, task=request.task,
                                version=request.version, edition=request.edition, paths=request.files,
                                changed_files=request.changed_files, errors=request.errors, modules=request.modules,
                                models=request.models, evidence=evidence, profile=request.profile))
        skill_hints = tuple(value for value in (matched["primary"],) if value)
    route = route_agents(catalog, AgentRequest(
        query=request.query, agent=None if request.agent == "auto" else request.agent, team=request.agent_team,
        task=request.task, stage=request.agent_stage, version=request.version, edition=request.edition,
        files=request.files, changed_files=request.changed_files, modules=request.modules, models=request.models,
        errors=request.errors, skills=skill_hints, capabilities=tuple(sorted(available)),
        authorized_capabilities=tuple(sorted(authorized)), evidence=evidence, operation_scope=request.operation_scope,
        organization_policy=policies.get("organization"), project_policy=policies.get("project"),
    ))
    primary = route["primary"]
    role = catalog.agents.get(primary)
    objective, criteria, handoff = _task_data(root, catalog, request, primary, source)
    selected = {key: route[key] for key in ("status", "primary", "required_skills", "optional_skills", "recommended_next",
                                           "missing_capabilities", "confidence_basis", "clarification")}
    missing = [*source_warnings, *route["missing_evidence"]]
    if route["missing_capabilities"]:
        missing.append("Role capabilities still needed: " + ", ".join(route["missing_capabilities"]))
    if route["clarification"]:
        missing.append(route["clarification"])
    if not role:
        return AgentLayer(selected, None, {}, objective, criteria, handoff, (), (), (), missing)
    body = catalog.load_body(role.id, references=False) if "guide_series" in role.metadata else catalog.load_body(role.id)
    instructions = {"id": role.id, "name": role.name, "trust": role.trust, "body": body}
    if private_like(instructions):
        raise ValueError("review the selected agent for restricted material")
    skill_names = tuple(dict.fromkeys([*skill_hints, *route["required_skills"]]))
    return AgentLayer(selected, instructions, route["capabilities"], objective, criteria, handoff,
                      tuple(role.metadata["rules"]), tuple(role.metadata["knowledge"]), skill_names, missing)


def skill_request(request, agent_layer):
    if not request.include_skills or not agent_layer.instructions:
        return request
    status = agent_layer.capabilities.get("source_read", {}).get("effective")
    capabilities = set(request.capabilities)
    if status == "ALLOWED":
        capabilities.add("source-read")
    else:
        capabilities.discard("source-read")
    return replace(request, skill_names=agent_layer.requested_skills, capabilities=tuple(sorted(capabilities)))


def select_source_reference(handoff, entry):
    """Deduplicate a handoff pointer only when its current index record is admitted."""
    if not handoff or not entry.get("evidence"):
        return None
    evidence = entry["evidence"]
    key = evidence.get("revision"), evidence.get("path"), entry.get("name")
    if not all(key):
        return None
    references = handoff["source_references"]
    selected = [ref for ref in references if (ref.get("revision"), ref.get("path"), ref.get("symbol")) != key]
    if selected != references:
        handoff["source_references"] = selected
        return references
    return None


def _quote(text):
    return ["> " + MARKDOWN_META.sub(r"\\\1", escape(line, quote=False)) for line in text.splitlines()]


def render_agent_layer(packet, heading):
    role = packet["agent_selection"]
    lines = ["", heading("Agent selection"), f"Primary: {role['primary'] or 'unresolved'} | {role['status']} | execution: NOT RUN"]
    if role["required_skills"]:
        lines.append("Required role skills: " + ", ".join(role["required_skills"]))
    if packet["task_objective"]:
        lines.extend(["", heading("Task objective and acceptance criteria"), *_quote(packet["task_objective"])])
        for criterion in packet["acceptance_criteria"]:
            lines.extend(_quote(f"{criterion['id']} [{criterion['status']}] {criterion['description']}"))
    actor = packet["agent_instructions"]
    if actor:
        lines.extend(["", heading(f"Role procedure · {actor['id']} ({actor['trust']})")])
        lines.extend([actor["body"].strip()] if actor["trust"] == "canonical" else _quote(actor["body"].strip()))
    matrix = packet["agent_capabilities"]
    if matrix:
        buckets = {}
        for key, entry in matrix.items():
            buckets.setdefault(entry["effective"], []).append(key)
        lines.extend(["", heading("Effective capabilities")])
        lines.extend(f"- {state}: {', '.join(names)}" for state, names in buckets.items())
    if packet["agent_handoff"]:
        lines.extend(["", heading("Validated handoff data"), *_quote(json.dumps(packet["agent_handoff"], ensure_ascii=False,
                                                                                sort_keys=True, indent=2))])
    return lines
