"""Validated workflow metadata and deterministic, side-effect-free planning."""

import re
from dataclasses import dataclass, replace
from pathlib import Path

from .agent_capabilities import CAPABILITIES
from .agents import AgentCatalog, AgentRequest, load_agent_registry, route_agents
from .rules import (
    EDITIONS,
    CatalogError,
    check_keys,
    nonempty,
    read_json,
    safe_path,
    string_list,
    valid_path,
    valid_series,
)

COMMAND_REGISTRY = "commands/registry.yaml"
WORKFLOW_REGISTRY = "workflows/registry.yaml"
LOCAL_OPERATIONS = frozenset({
    "rule_selection", "knowledge_search", "source_scan", "source_discovery", "source_analysis", "gap_analysis",
    "impact_analysis", "skill_selection", "agent_selection", "context_generation",
    "handoff_validation", "report_generation",
})
STAGE_TYPES = frozenset({"local", "agent", "approval"})
TERMINAL_STATES = frozenset({"COMPLETED", "FAILED", "CANCELLED", "REJECTED"})
CONDITIONS = frozenset({
    "configuration_only", "implementation_required", "frontend", "accounting", "source_evidence_complete", "scan_requested",
})
CLASSIFICATIONS = frozenset({"STANDARD", "CONFIGURATION", "EXTENSION", "OCA", "CUSTOM", "DUPLICATE", "UNVERIFIED"})
RETRYABLE_ERRORS = frozenset({"TRANSIENT_IO", "TEMPORARY_UNAVAILABLE", "INDEX_BUSY"})
_PROHIBITED_CAPABILITIES = frozenset({"deployment", "database_write", "git_write", "external_communication"})
_GATED_CAPABILITIES = frozenset({"workspace_edit", "test_execution", "database_read"})
_ACTIONS = frozenset({"plan", "run", "status", "approve", "reject", "resume", "cancel", "report"})
_EFFECTS = frozenset({"read_only", "local_state", "proposal", "approval"})
_ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z")
_SYMBOL = re.compile(r"[a-z][a-z0-9_]*\Z")
_VERSION = re.compile(r"[1-9][0-9]*\.[0-9]+(?:\.[0-9]+)?\Z")
_LIMIT = 192 * 1024


class WorkflowCatalogError(CatalogError):
    """Definitions are missing, unsafe, or internally inconsistent."""


WorkflowError = WorkflowCatalogError


@dataclass(frozen=True)
class WorkflowCatalog:
    commands: dict[str, dict]
    workflows: dict[str, dict]
    agents: AgentCatalog


def _label(pattern: re.Pattern, value) -> bool:
    return isinstance(value, str) and len(value) <= 100 and bool(pattern.fullmatch(value))


def _read(root: Path, path: str) -> dict:
    destination = safe_path(root, path)
    if not destination.is_file():
        raise ValueError("missing catalog file")
    with destination.open("rb") as stream:
        data = stream.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError("catalog file exceeds the portable size limit")
    return read_json(data.decode("utf-8"))


def _shape(value: object) -> bool:
    if not isinstance(value, dict) or set(value) != {"type", "properties", "required", "additionalProperties"}:
        return False
    properties = value["properties"]
    if (value["type"] != "object" or value["additionalProperties"] is not False
            or not isinstance(properties, dict) or not properties or not string_list(value["required"], empty=True)):
        return False
    return set(value["required"]) <= properties.keys() and all(
        _label(_SYMBOL, name) and isinstance(spec, dict) and set(spec) == {"type"}
        and isinstance(spec["type"], str) and spec["type"] in {"string", "object", "array", "integer", "boolean"}
        for name, spec in properties.items()
    )


def _list_issues(row, field: str, where: str, issues: list[str], *, choices=None, pattern=None, empty=True) -> None:
    values = row[field]
    if (not string_list(values, empty=empty) or (choices is not None and not set(values) <= choices)
            or (pattern is not None and not all(_label(pattern, value) for value in values))):
        issues.append(f"{where}: invalid {field}")


def _bounded(value, minimum: int, maximum: int) -> bool:
    return type(value) is int and minimum <= value <= maximum


def _validate_stage(stage: dict, where: str, issues: list[str], agents: AgentCatalog) -> None:
    required = {"id", "title", "type", "depends_on", "required_outputs", "required_capabilities",
                "max_attempts", "retryable_errors", "backoff_seconds"}
    optional = {"operation", "agent", "action", "adapter", "task", "required_skills", "when"}
    if not check_keys(stage, required, optional, where, issues):
        return
    if not _label(_ID, stage["id"]) or not nonempty(stage["title"]):
        issues.append(f"{where}: invalid ID or title")
    kind = stage["type"]
    if not isinstance(kind, str) or kind not in STAGE_TYPES:
        issues.append(f"{where}: invalid stage type")
        return
    _list_issues(stage, "depends_on", where, issues, pattern=_ID)
    _list_issues(stage, "required_outputs", where, issues, pattern=_SYMBOL, empty=kind == "approval")
    _list_issues(stage, "required_capabilities", where, issues, choices=set(CAPABILITIES) - _PROHIBITED_CAPABILITIES)
    _list_issues(stage, "retryable_errors", where, issues, choices=RETRYABLE_ERRORS)
    if not _bounded(stage["max_attempts"], 1, 5) or not _bounded(stage["backoff_seconds"], 0, 3600):
        issues.append(f"{where}: retry limits are attempts 1–5 and backoff 0–3600 seconds")
    elif stage["max_attempts"] == 1 and (stage["retryable_errors"] or stage["backoff_seconds"]):
        issues.append(f"{where}: a single-attempt stage cannot schedule retries")
    if "task" in stage and not _label(_ID, stage["task"]):
        issues.append(f"{where}: invalid task tag")
    if "when" in stage:
        when = stage["when"]
        if not isinstance(when, dict) or not when or not when.keys() <= CONDITIONS or any(type(value) is not bool for value in when.values()):
            issues.append(f"{where}: when requires supported boolean conditions")
    if "required_skills" in stage:
        _list_issues(stage, "required_skills", where, issues, choices=agents.skills.skills.keys())
    if kind == "local":
        if (not isinstance(stage.get("operation"), str) or stage["operation"] not in LOCAL_OPERATIONS
                or stage.get("adapter", "local") != "local" or {"agent", "action"} & stage.keys()):
            issues.append(f"{where}: local stage needs a supported deterministic operation")
        if isinstance(stage["required_outputs"], list) and len(stage["required_outputs"]) != 1:
            issues.append(f"{where}: local stages declare exactly one output")
        if isinstance(stage["required_capabilities"], list) and any(
            isinstance(value, str) and value in _GATED_CAPABILITIES for value in stage["required_capabilities"]
        ):
            issues.append(f"{where}: deterministic local registry cannot edit, test, or access databases")
    elif kind == "agent":
        assigned = stage.get("agent")
        adapter = stage.get("adapter", "manual")
        if not isinstance(assigned, str) or assigned not in agents.agents:
            issues.append(f"{where}: unknown agent")
        if not isinstance(adapter, str) or adapter not in {"manual", "codex"} or {"operation", "action"} & stage.keys():
            issues.append(f"{where}: agent stage requires a supported assisted adapter")
    else:
        if not nonempty(stage.get("action")) or {"agent", "operation", "adapter"} & stage.keys():
            issues.append(f"{where}: approval stage requires a named human action")
        if stage["required_outputs"] or stage["required_capabilities"] or stage["max_attempts"] != 1:
            issues.append(f"{where}: only the workflow engine records approval output and no retries are allowed")


def _graph_order(stages: list[dict]) -> list[dict]:
    by_id = {}
    for stage in stages:
        if stage["id"] in by_id:
            raise ValueError(f"duplicate stage {stage['id']!r}")
        by_id[stage["id"]] = stage
    for stage in stages:
        unknown = set(stage["depends_on"]) - by_id.keys()
        if unknown:
            raise ValueError(f"stage {stage['id']!r} has unknown prerequisites: {', '.join(sorted(unknown))}")
    order, visited = [], set()
    while len(visited) < len(stages):
        added = [stage for stage in stages if stage["id"] not in visited and set(stage["depends_on"]) <= visited]
        if not added:
            raise ValueError("stage dependency cycle")
        order.extend(added)
        visited.update(stage["id"] for stage in added)
    return order


def _check_prerequisites(order: list[dict], where: str, issues: list[str]) -> None:
    approvals: dict[str, set[str]] = {}
    gate_conditions = {stage["id"]: stage.get("when", {}) for stage in order if stage["type"] == "approval"}
    for stage in order:
        ancestors = set().union(*(approvals[key] for key in stage["depends_on"]))
        conditions = stage.get("when", {})
        guarded = any(gate_conditions[key].items() <= conditions.items() for key in ancestors)
        if _GATED_CAPABILITIES.intersection(stage["required_capabilities"]) and not guarded:
            issues.append(f"{where}: stage {stage['id']!r} needs an upstream approval gate applicable to its branch")
        approvals[stage["id"]] = ancestors
        if stage["type"] == "approval":
            approvals[stage["id"]].add(stage["id"])


def _validate_workflow(value, location: str, issues: list[str], agents: AgentCatalog, namespace=None) -> dict | None:
    start = len(issues)
    required = {"id", "version", "title", "purpose", "selection", "stages", "terminal_states", "max_rework_attempts"}
    if not check_keys(value, required, set(), location, issues):
        return None
    identifier = value["id"]
    if (not _label(_ID, identifier) or (namespace is not None and not identifier.startswith(namespace + "-"))
            or Path(location).stem != identifier):
        issues.append(f"{location}: invalid ID, namespace, or definition filename")
    if not _label(_VERSION, value["version"]) or not nonempty(value["title"]) or not nonempty(value["purpose"]):
        issues.append(f"{location}: invalid version, title, or purpose")
    if not _bounded(value["max_rework_attempts"], 0, 5):
        issues.append(f"{location}: max_rework_attempts must be between 0 and 5")
    _list_issues(value, "terminal_states", location, issues, choices=TERMINAL_STATES, empty=False)
    if isinstance(value["terminal_states"], list) and "COMPLETED" not in value["terminal_states"]:
        issues.append(f"{location}: COMPLETED must be a supported terminal state")
    selection = value["selection"]
    if check_keys(selection, {"triggers", "tasks", "agents"}, set(), f"{location} selection", issues):
        _list_issues(selection, "triggers", location, issues, empty=False)
        _list_issues(selection, "tasks", location, issues, pattern=_ID)
        _list_issues(selection, "agents", location, issues, choices=agents.agents.keys())
    if not isinstance(value["stages"], list) or not 1 <= len(value["stages"]) <= 100:
        issues.append(f"{location}: expected 1–100 stages")
    else:
        for index, stage in enumerate(value["stages"]):
            _validate_stage(stage, f"{location} stage {index + 1}", issues, agents)
        if len(issues) == start:
            try:
                order = _graph_order(value["stages"])
            except ValueError as error:
                issues.append(f"{location}: {error}")
            else:
                _check_prerequisites(order, location, issues)
    return value if len(issues) == start else None


def _validate_command(row, where: str, issues: list[str], workflows: dict, agents: AgentCatalog) -> bool:
    start = len(issues)
    fields = {"id", "description", "action", "input_schema", "output_schema", "required_capabilities", "workflow", "agents",
              "required_evidence", "approval_requirements", "side_effect", "error_behavior", "examples"}
    if not check_keys(row, fields, {"planning_conditions"}, where, issues):
        return False
    if not _label(_ID, row["id"]) or not row["id"].startswith("eoc-") or not nonempty(row["description"]):
        issues.append(f"{where}: invalid command ID or description")
    if not isinstance(row["action"], str) or row["action"] not in _ACTIONS:
        issues.append(f"{where}: unsupported command action")
    if not isinstance(row["side_effect"], str) or row["side_effect"] not in _EFFECTS:
        issues.append(f"{where}: unsupported side effect")
    workflow = row["workflow"]
    if workflow is not None and (not isinstance(workflow, str) or workflow not in workflows):
        issues.append(f"{where}: unknown workflow")
    if row["action"] == "run" and workflow is None:
        issues.append(f"{where}: run command requires a workflow")
    conditions = row.get("planning_conditions")
    if "planning_conditions" in row and (
        row["action"] not in ("plan", "run") or not isinstance(conditions, dict) or not conditions
        or not conditions.keys() <= CONDITIONS or any(type(value) is not bool for value in conditions.values())
    ):
        issues.append(f"{where}: invalid planning conditions")
    for key in ("input_schema", "output_schema"):
        if not _shape(row[key]):
            issues.append(f"{where}: invalid {key}")
    _list_issues(row, "required_capabilities", where, issues, choices=set(CAPABILITIES) - _PROHIBITED_CAPABILITIES)
    _list_issues(row, "agents", where, issues, choices=agents.agents.keys())
    for key in ("required_evidence", "approval_requirements", "error_behavior", "examples"):
        _list_issues(row, key, where, issues, empty=key == "approval_requirements")
    return len(issues) == start


def _manifest(root: Path, path: str, key: str, issues: list[str], *, extension: bool = False) -> dict:
    try:
        data = _read(root, path)
    except (OSError, ValueError, RecursionError) as error:
        issues.append(f"{path}: {error}")
        return {}
    keys = {"schema_version", key, "namespace"} if extension else {"schema_version", key}
    if not check_keys(data, keys, set(), path, issues):
        return {}
    if type(data["schema_version"]) is not int or data["schema_version"] != 1 or not isinstance(data[key], list) or not data[key]:
        issues.append(f"{path}: expected schema_version 1 and a nonempty {key} list")
        return {}
    if extension and (not _label(_ID, data["namespace"]) or data["namespace"] == "eoc"):
        issues.append(f"{path}: invalid extension namespace")
        return {}
    return data


def _load_definitions(root: Path, manifest: dict, workflows: dict, issues: list[str], agents: AgentCatalog, *, canonical: bool) -> None:
    for path in manifest.get("workflows", []):
        if not valid_path(path) or Path(path).suffix != ".yaml" or (canonical and not path.startswith("workflows/")):
            issues.append("workflow definition paths must be safe, relative .yaml files")
            continue
        try:
            value = _read(root, path)
        except (OSError, ValueError, RecursionError) as error:
            issues.append(f"{path}: {error}")
            continue
        workflow = _validate_workflow(value, path, issues, agents, manifest.get("namespace"))
        if workflow is None:
            continue
        if workflow["id"] in workflows:
            issues.append(f"{path}: duplicate workflow ID {workflow['id']!r}")
        else:
            workflows[workflow["id"]] = workflow


def load_workflow_catalog(root: Path, *, project=None, extension_config=None, agent_config=None, skill_config=None) -> WorkflowCatalog:
    """Load canonical metadata and an explicitly selected, namespaced extension."""
    root = Path(root).resolve()
    agents = load_agent_registry(root, project=project, extension_config=agent_config, skill_config=skill_config)
    issues: list[str] = []
    workflows: dict[str, dict] = {}
    commands: dict[str, dict] = {}
    _load_definitions(root, _manifest(root, WORKFLOW_REGISTRY, "workflows", issues), workflows, issues, agents, canonical=True)
    if extension_config is not None:
        if project is None:
            raise WorkflowCatalogError(["workflow extensions require an explicitly authorized project"])
        project_root = Path(project).resolve()
        config = _manifest(project_root, str(extension_config), "workflows", issues, extension=True)
        _load_definitions(project_root, config, workflows, issues, agents, canonical=False)
    for index, row in enumerate(_manifest(root, COMMAND_REGISTRY, "commands", issues).get("commands", [])):
        where = f"{COMMAND_REGISTRY} command {index + 1}"
        if not _validate_command(row, where, issues, workflows, agents):
            continue
        if row["id"] in commands:
            issues.append(f"{where}: duplicate command ID {row['id']!r}")
        else:
            commands[row["id"]] = row
    if issues:
        raise WorkflowCatalogError(issues)
    return WorkflowCatalog(commands, workflows, agents)


def _normalized(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", value.casefold()))


def _phrase(text: str, candidate: str) -> bool:
    return f" {_normalized(candidate)} " in f" {text} "


def _text_tuple(values, field: str) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple)) or not all(nonempty(value) for value in values):
        raise ValueError(f"expected {field} to contain nonempty text values")
    return tuple(dict.fromkeys(values))


def _routing_request(task: dict, query: str) -> AgentRequest:
    target = task.get("target", {})
    if isinstance(target, str):
        target = {}
    if not isinstance(target, dict):
        raise ValueError("expected a target object or a technical target identifier")  # noqa: TRY004
    version = task.get("version", target.get("version", "20.0"))
    if version != "20.0" and "edition" not in task and "edition" not in target:
        raise ValueError("Target incompatible with legacy workflow defaults. Specify the edition explicitly.")
    edition = task.get("edition", target.get("edition", "community"))
    if not valid_series(version) or not isinstance(edition, str) or edition not in EDITIONS:
        raise ValueError("workflow planning requires an exact target series and edition")
    evidence = task.get("source_evidence", task.get("evidence", ()))
    if not isinstance(evidence, (list, tuple)) or any(not isinstance(item, (str, dict)) for item in evidence):
        raise ValueError("workflow planning evidence must be a list of records or text references")
    available = task.get("available", task.get("available_capabilities", task.get("capabilities", ())))
    authorized = task.get("authorized", task.get("authorized_capabilities", ()))
    operands = task.get("operands", {})
    if not isinstance(operands, dict):
        raise ValueError("expected workflow operands to be an object")  # noqa: TRY004
    model = operands.get("model", task.get("model"))
    module = operands.get("module", task.get("module"))
    models = _text_tuple(task.get("models", [model] if model is not None else ()), "models")
    modules = _text_tuple(task.get("modules", [module] if module is not None else ()), "modules")
    return AgentRequest(
        query=query, agent=task.get("agent"), team=task.get("team"), task=task.get("task"), stage=task.get("stage"),
        version=version, edition=edition,
        files=_text_tuple(task.get("files", ()), "files"),
        changed_files=_text_tuple(task.get("changed_files", ()), "changed_files"),
        extensions=_text_tuple(task.get("extensions", ()), "extensions"),
        models=models, modules=modules, skills=_text_tuple(task.get("skills", ()), "skills"),
        errors=_text_tuple(task.get("errors", ()), "errors"), evidence=tuple(evidence),
        capabilities=_text_tuple(available, "available capabilities"),
        authorized_capabilities=_text_tuple(authorized, "authorized capabilities"),
        operation_scope=task.get("target_scope", task.get("scope", "local")),
    )


def _select_workflow(catalog: WorkflowCatalog, request: AgentRequest, route: dict, explicit: str | None) -> tuple[str, str]:
    if explicit is not None:
        if not isinstance(explicit, str) or explicit not in catalog.workflows:
            raise ValueError("unknown workflow selection")
        return explicit, "explicit workflow selection"
    query = _normalized(request.query)
    ranked: list[tuple[int, str, list[str]]] = []
    for slug, definition in catalog.workflows.items():
        signals = definition["selection"]
        phrases = [value for value in signals["triggers"] if _phrase(query, value)]
        score, reasons = 0, []
        if phrases:
            phrase = max(phrases, key=lambda value: (len(_normalized(value).split()), len(value), value))
            score += 80 + 8 * len(_normalized(phrase).split())
            reasons.append(f"matched workflow phrase: {phrase}")
        if request.task in signals["tasks"]:
            score += 19
            reasons.append(f"matching task type: {request.task}")
        if route["primary"] in signals["agents"]:
            score += 24
            reasons.append(f"Phase 5 lead role: {route['primary']}")
        if score:
            ranked.append((score, slug, reasons))
    if ranked:
        _, slug, reasons = min(ranked, key=lambda entry: (-entry[0], entry[1]))
        return slug, "; ".join(reasons)
    if "requirement-analysis" in catalog.workflows:
        return "requirement-analysis", "no focused workflow match; start with requirements before planning implementation"
    raise ValueError("no applicable workflow; choose an explicit workflow")


def _signals(task: dict, request: AgentRequest) -> tuple[dict[str, bool], dict[str, str]]:
    evidence = task.get("source_facts", {})
    if not isinstance(evidence, dict):
        raise ValueError("expected source_facts to be an object")  # noqa: TRY004
    if "complete" in evidence and type(evidence["complete"]) is not bool:
        raise ValueError("source_facts.complete must be a boolean")
    classification = task.get("gap_classification", evidence.get("gap_classification"))
    if classification is not None and (not isinstance(classification, str) or classification not in CLASSIFICATIONS):
        raise ValueError("unknown criterion gap classification")
    query = _normalized(request.query)
    config = classification in {"STANDARD", "CONFIGURATION"}
    frontend = request.task == "frontend" or any(_phrase(query, item) for item in ("xml view", "form view", "owl", "frontend"))
    accounting = "account" in request.modules or any(
        _phrase(query, item) for item in ("accounting impact", "journal entry", "reconciliation", "vendor bill", "accounting")
    )
    flags = {
        "configuration_only": config,
        "implementation_required": not config and classification not in {"DUPLICATE", "UNVERIFIED"},
        "frontend": frontend,
        "accounting": accounting,
        "source_evidence_complete": evidence.get("complete") is True,
        "scan_requested": False,
    }
    reasons = {
        "configuration_only": f"provided classification: {classification}" if classification else "no proven configuration classification",
        "implementation_required": (
            f"provided classification: {classification}" if classification else "planned proposal remains contingent on verified design"
        ),
        "frontend": "frontend task or explicit interface signal" if frontend else "no frontend impact signal",
        "accounting": "accounting module or workflow signal" if accounting else "no accounting impact signal",
        "source_evidence_complete": "explicit source coverage evidence" if flags["source_evidence_complete"] else "source sufficiency is unverified",
        "scan_requested": "no local source indexing request",
    }
    supplied = task.get("conditions", {})
    if (not isinstance(supplied, dict) or not supplied.keys() <= CONDITIONS
            or any(type(value) is not bool for value in supplied.values())):
        raise ValueError("workflow conditions must be supported boolean flags")
    for field in CONDITIONS:
        if field in task:
            if type(task[field]) is not bool or (field in supplied and supplied[field] != task[field]):
                raise ValueError(f"invalid or conflicting workflow condition: {field}")
            supplied = {**supplied, field: task[field]}
    flags.update(supplied)
    reasons.update(dict.fromkeys(supplied, "explicit planning input"))
    if flags["configuration_only"]:
        if supplied.get("implementation_required"):
            raise ValueError("configuration-only and implementation-required cannot both be true")
        flags["implementation_required"] = False
        reasons["implementation_required"] = "configuration-only scope"
    elif classification in {"DUPLICATE", "UNVERIFIED"} and supplied.get("implementation_required"):
        raise ValueError("an unverified or duplicate fit decision cannot authorize an implementation branch")
    return flags, reasons


def _planned_stage(stage: dict, flags: dict, reasons: dict, catalog: WorkflowCatalog, request: AgentRequest) -> dict:
    conditions = stage.get("when", {})
    matched = all(flags[key] == value for key, value in conditions.items())
    details = ", ".join(
        f"{key}={str(flags[key]).lower()} ({reasons[key]}; requires {str(expected).lower()})"
        for key, expected in sorted(conditions.items())
    )
    selection_reason = ("included: " if matched else "excluded: ") + (details or "required workflow stage")
    row = {**stage, "included": matched, "reason": selection_reason}
    if stage["type"] == "agent":
        agent = catalog.agents.agent(stage["agent"])
        incompatible = not agent.applies(request.version, request.edition)
        skills = [*agent.metadata["required_skills"], *stage.get("required_skills", ())]
        unavailable = [name for name in dict.fromkeys(skills)
                       if not catalog.agents.skills.skills[name].applies(request.version, request.edition)]
        if matched and (incompatible or unavailable):
            raise ValueError(f"stage {stage['id']!r} has an agent or required skill incompatible with the target")
    return row


def plan_workflow(catalog: WorkflowCatalog, task, workflow: str | None = None) -> dict:
    """Plan a topologically ordered stage graph without executing it."""
    if isinstance(task, str):
        task = {"query": task}
    if not isinstance(task, dict):
        raise ValueError("workflow planning requires a task object or query")  # noqa: TRY004
    query = task.get("query") or task.get("objective") or task.get("description")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("workflow planning requires a nonempty query or objective")
    request = _routing_request(task, query.strip())
    from .target_selection import agents_for

    catalog = replace(catalog, agents=agents_for(catalog.agents, request.version, request.edition))
    route = route_agents(catalog.agents, request)
    explicit = workflow if workflow is not None else task.get("workflow")
    selected, why = _select_workflow(catalog, request, route, explicit)
    definition = catalog.workflows[selected]
    flags, reasons = _signals(task, request)
    stages = [_planned_stage(stage, flags, reasons, catalog, request) for stage in _graph_order(definition["stages"])]
    return {
        "workflow": selected, "version": definition["version"], "title": definition["title"],
        "status": "PLANNED", "execution": "NOT RUN", "signals": flags, "signal_reasons": reasons,
        "selection": {"reason": why, "primary_agent": route["primary"], "supporting_agents": route["supporting"],
                      "agent_reasons": route["reasons"], "missing_capabilities": route["missing_capabilities"],
                      "missing_evidence": route["missing_evidence"], "clarification": route["clarification"]},
        "stages": stages, "included": [stage["id"] for stage in stages if stage["included"]],
        "excluded": [{"stage": stage["id"], "reason": stage["reason"]} for stage in stages if not stage["included"]],
        "terminal_states": list(definition["terminal_states"]), "max_rework_attempts": definition["max_rework_attempts"],
    }
