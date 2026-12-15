"""Offline agent profiles, project extensions and deterministic routing."""

import re
from dataclasses import dataclass
from pathlib import Path

from .knowledge import load_knowledge
from .rules import (
    EDITIONS,
    CatalogError,
    check_keys,
    covers,
    load_catalog,
    nonempty,
    valid_editions,
    valid_path,
    valid_series,
    valid_versions,
)
from .skills import (
    EXTENSION,
    FINGERPRINT,
    IDENTIFIER,
    MYANMAR_TEXT,
    PROFILES,
    TAG,
    SkillCatalog,
    _file,
    _match,
    _name,
    _normalize,
    _phrase,
    _public_reference,
    _read_json_file,
    _read_text,
    _terms,
    _values,
    _verify_bytes,
    load_skill_registry,
)

PREFIX = "agents"
AGENT_REGISTRY = "agents/registry.yaml"
AGENT_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?")
STAGE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
PREFERENCES = {"economical", "balanced", "advanced"}
REQUIRED_FIELDS = {
    "id", "name", "version", "team", "role", "description", "supported_versions",
    "supported_editions", "responsibilities", "triggers", "negative_triggers", "aliases",
    "tasks", "stages", "extensions", "models", "modules", "required_skills", "optional_skills",
    "rules", "knowledge", "evidence", "required_capabilities", "capabilities",
    "allowed_operations", "restricted_operations", "input_schema", "output_schema", "handoff_targets",
    "stop_conditions", "verification", "context_profile", "fingerprint",
}
OPTIONAL_FIELDS = {"model_preference"}


class AgentError(CatalogError):
    """One or more invalid agent declarations or references."""


@dataclass(frozen=True)
class Agent:
    metadata: dict
    path: str
    root: Path
    trust: str = "canonical"

    @property
    def id(self) -> str:
        return self.metadata["id"]

    @property
    def name(self) -> str:
        return self.metadata["name"]

    def record(self) -> dict:
        return {**self.metadata, "path": self.path, "trust": self.trust}

    def applies(self, version: str | None, edition: str | None) -> bool:
        return covers(self.metadata["supported_versions"], version) and (
            edition is None or edition in self.metadata["supported_editions"]
        )


@dataclass(frozen=True)
class AgentCatalog:
    agents: dict[str, Agent]
    skills: SkillCatalog

    def agent(self, agent_id: str) -> Agent:
        if agent_id not in self.agents:
            raise ValueError(f"unknown agent ID: {agent_id}")
        return self.agents[agent_id]

    def load_body(self, agent_id: str, *, references: bool = True) -> str:
        from .target_selection import scoped_body

        agent = self.agent(agent_id)
        try:
            data, text = _read_text(_file(agent.root, agent.path, text_resource=True))
            _verify_bytes(data, agent.metadata["fingerprint"])
            if not any(
                line.strip() and not line.lstrip().startswith(("#", "<!--"))
                for line in text.splitlines()
            ):
                raise ValueError("AGENT.md requires an actionable instruction body")
            return scoped_body(agent.metadata, text.strip() + "\n", references=references)
        except (ValueError, OSError) as error:
            raise AgentError([f"{agent.path}: {error}"]) from error


def _read_json(root: Path, path: str):
    try:
        return _read_json_file(root, path)
    except CatalogError as error:
        raise AgentError(error.issues) from error


def _schema_valid(shape) -> bool:
    if not isinstance(shape, dict) or shape.get("type") != "object":
        return False
    properties = shape.get("properties")
    if not isinstance(properties, dict) or not properties:
        return False
    if not all(nonempty(name) and isinstance(item, dict) for name, item in properties.items()):
        return False
    required = shape.get("required")
    return _values(required, empty=False) and set(required) <= set(properties)


def _check_capabilities(row: dict, where: str, issues: list[str]) -> None:
    from .agent_capabilities import CAPABILITIES, PHASE_DENIED, declared_state

    known = set(CAPABILITIES)
    mapping = row["capabilities"]
    if not isinstance(mapping, dict) or not set(mapping) <= known:
        issues.append(f"{where}: capabilities must map known operation names to declarations")
        return
    declarations = {}
    for name, state in mapping.items():
        # UNAVAILABLE describes a host, not an agent declaration.
        if not (type(state) is bool or isinstance(state, str) and state.lower() in {"allowed", "conditional", "denied"}):
            issues.append(f"{where}: invalid declared state for {name}")
            continue
        declarations[name] = declared_state(state)

    for field in ("required_capabilities", "allowed_operations", "restricted_operations"):
        if not _values(row[field]) or not set(row[field]) <= known:
            issues.append(f"{where}: {field} must be a list of known capability names")
    if not all(_values(row[field]) for field in ("required_capabilities", "allowed_operations", "restricted_operations")):
        return

    active = {name for name, state in declarations.items() if state != "DENIED"}
    if set(row["allowed_operations"]) - active:
        issues.append(f"{where}: allowed_operations contradict declared capabilities")
    if set(row["required_capabilities"]) - active:
        issues.append(f"{where}: required_capabilities cannot be declared DENIED")
    if set(row["required_capabilities"]) - set(row["allowed_operations"]):
        issues.append(f"{where}: required_capabilities must appear in allowed_operations")
    if set(row["allowed_operations"]) & set(row["restricted_operations"]):
        issues.append(f"{where}: operations cannot be both allowed and restricted")
    if any(declarations.get(name, "DENIED") == "ALLOWED" for name in row["restricted_operations"]):
        issues.append(f"{where}: restricted_operations cannot be declared ALLOWED")
    risky = {"workspace_edit", "test_execution", "database_read", "database_write", "git_write",
             "external_communication", "deployment"}
    if any(declarations.get(name, "DENIED") == "ALLOWED" for name in risky):
        issues.append(f"{where}: privileged operations must be conditional or denied")
    if PHASE_DENIED & active:
        issues.append(f"{where}: capabilities prohibited in Phase 5 must be denied")


def _check_metadata(row, where: str, issues: list[str], namespace: str | None) -> bool:
    start = len(issues)
    if not check_keys(row, REQUIRED_FIELDS, OPTIONAL_FIELDS, where, issues):
        return False
    agent_id = row["id"]
    expected_prefix = f"{namespace}-" if namespace else "odoo-"
    if not _name(agent_id) or not agent_id.startswith(expected_prefix):
        issues.append(f"{where}: invalid agent ID for this namespace")
    if not nonempty(row["name"]) or not nonempty(row["description"]):
        issues.append(f"{where}: name and description must be nonempty strings")
    if not _match(AGENT_VERSION, row["version"]):
        issues.append(f"{where}: invalid agent revision")
    if not _match(TAG, row["team"]) or not _match(TAG, row["role"]):
        issues.append(f"{where}: invalid team or role")
    if not valid_versions(row["supported_versions"]) or not valid_editions(row["supported_editions"]):
        issues.append(f"{where}: invalid supported Odoo versions or editions")
    if not isinstance(row["context_profile"], str) or row["context_profile"] not in PROFILES:
        issues.append(f"{where}: invalid context profile")
    if "model_preference" in row and (
        not isinstance(row["model_preference"], str) or row["model_preference"] not in PREFERENCES
    ):
        issues.append(f"{where}: invalid model preference")
    if not _match(FINGERPRINT, row["fingerprint"]):
        issues.append(f"{where}: expected SHA-256 fingerprint for AGENT.md")

    patterns = {
        "responsibilities": None, "triggers": None, "negative_triggers": None,
        "stages": STAGE, "tasks": TAG, "extensions": EXTENSION, "models": IDENTIFIER,
        "modules": IDENTIFIER, "required_skills": None, "optional_skills": None, "rules": None,
        "knowledge": None, "handoff_targets": None, "stop_conditions": None, "verification": None,
    }
    required_nonempty = {"responsibilities", "triggers", "stop_conditions", "verification"}
    for key, pattern in patterns.items():
        if not _values(row[key], pattern, empty=key not in required_nonempty):
            issues.append(f"{where}: invalid {key} list")
    if _values(row["required_skills"]) and _values(row["optional_skills"]) and set(row["required_skills"]) & set(row["optional_skills"]):
        issues.append(f"{where}: required and optional skills must be distinct")
    aliases = row["aliases"]
    if not isinstance(aliases, dict) or not set(aliases) <= {"en", "my"} or not all(_values(v) for v in aliases.values()):
        issues.append(f"{where}: aliases must map en/my to string lists")
    for item in row["evidence"] if isinstance(row["evidence"], list) else [None]:
        if isinstance(item, str) and _public_reference(item):
            continue
        if (isinstance(item, dict) and set(item) == {"kind", "reference"}
                and _match(TAG, item["kind"]) and _public_reference(item["reference"])):
            continue
        issues.append(f"{where}: invalid or nonportable evidence reference")
        break
    for key in ("input_schema", "output_schema"):
        if not _schema_valid(row[key]):
            issues.append(f"{where}: {key} needs an object schema and declared required properties")
    _check_capabilities(row, where, issues)
    return len(issues) == start


def _registry(root: Path, path: str, namespace: str | None, issues: list[str]) -> list[Agent]:
    data = _read_json(root, path)
    if not check_keys(data, {"schema_version", "agents"}, set(), path, issues):
        return []
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        issues.append(f"{path}: schema_version must be 1")
    entries = data["agents"]
    if not _values(entries, empty=False):
        issues.append(f"{path}: agents must be a nonempty list of unique registered sidecar files")
        return []

    result = []
    for location in entries:
        if not valid_path(location) or Path(location).name != "agent.yaml" or (
            namespace is None and (len(Path(location).parts) != 3 or Path(location).parts[0] != PREFIX)
        ):
            issues.append(f"{path}: agent sidecars must use supported relative paths")
            continue
        try:
            row = _read_json(root, location)
        except AgentError as error:
            issues.extend(error.issues)
            continue
        if not _check_metadata(row, location, issues, namespace):
            continue
        sidecar = Path(location)
        if sidecar.parent.name != row["id"]:
            issues.append(f"{location}: agent ID must match its directory")
            continue
        body = sidecar.with_name("AGENT.md").as_posix()
        try:
            _file(root, body, text_resource=True)
        except (ValueError, OSError) as error:
            issues.append(f"{body}: {error}")
            continue
        result.append(Agent(row, body, root, "canonical" if namespace is None else "untrusted_extension"))
    return result


def _extensions(project: Path, config: Path) -> list[dict]:
    if config.is_absolute():
        try:
            config = config.relative_to(project)
        except ValueError as error:
            raise ValueError("agent extension configuration must remain within the authorized project") from error
    location = config.as_posix()
    data = _read_json(project, location)
    issues: list[str] = []
    if not check_keys(data, {"schema_version", "registries"}, set(), location, issues):
        raise AgentError(issues)
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        issues.append(f"{location}: schema_version must be 1")
    entries = data["registries"]
    if not isinstance(entries, list):
        issues.append(f"{location}: registries must be an array")
    else:
        namespaces, paths = set(), set()
        for index, row in enumerate(entries):
            where = f"{location}: registries[{index}]"
            if not check_keys(row, {"namespace", "scope", "path"}, set(), where, issues):
                continue
            namespace = row["namespace"]
            if not _name(namespace) or namespace in {"eoc", "odoo"} or namespace.startswith("odoo-") or namespace in namespaces:
                issues.append(f"{where}: invalid, reserved or duplicate namespace")
            else:
                namespaces.add(namespace)
            path = row["path"]
            if not valid_path(path) or path == AGENT_REGISTRY or path in paths:
                issues.append(f"{where}: invalid or duplicate extension registry path")
            else:
                paths.add(path)
            if row["scope"] not in ("organization", "project"):
                issues.append(f"{where}: invalid extension scope")
    if issues:
        raise AgentError(issues)
    return entries


def _check_links(root: Path, catalog: AgentCatalog, issues: list[str], *, verify_all: bool) -> None:
    if verify_all or any(agent.trust != "canonical" for agent in catalog.agents.values()):
        rule_ids = {rule.id for rule in load_catalog(root).rules}
        knowledge_ids = {document.id for document in load_knowledge(root).documents}
    for agent in catalog.agents.values():
        row = agent.metadata
        for skill in (*row["required_skills"], *row["optional_skills"]):
            if skill not in catalog.skills.skills:
                issues.append(f"{agent.path}: unknown skill {skill!r}")
        for target in row["handoff_targets"]:
            if target == agent.id or target not in catalog.agents:
                issues.append(f"{agent.path}: invalid handoff target {target!r}")
        if verify_all or agent.trust != "canonical":
            for field, known in (("rules", rule_ids), ("knowledge", knowledge_ids)):
                for key in row[field]:
                    if key not in known:
                        issues.append(f"{agent.path}: unknown {field} reference {key!r}")
            for item in row["evidence"]:
                if isinstance(item, dict) and item["kind"] in {"rule", "knowledge"}:
                    known = rule_ids if item["kind"] == "rule" else knowledge_ids
                    if item["reference"] not in known:
                        issues.append(f"{agent.path}: unknown {item['kind']} evidence reference")


def load_agent_registry(
    root: Path, *, project: Path | None = None, extension_config: str | Path | None = None,
    skill_config: str | Path | None = None, validate_bodies: bool = False,
) -> AgentCatalog:
    """Load agent and linked skill metadata without reading AGENT.md by default."""
    root = Path(root).resolve()
    issues: list[str] = []
    entries = _registry(root, AGENT_REGISTRY, None, issues)
    if extension_config is not None:
        if project is None:
            raise ValueError("agent extensions require an explicitly authorized project")
        project_root = Path(project).resolve()
        for record in _extensions(project_root, Path(extension_config)):
            entries.extend(_registry(project_root, record["path"], record["namespace"], issues))
    agents = {}
    for agent in entries:
        if agent.id in agents:
            issues.append(f"{agent.path}: duplicate agent ID {agent.id!r}")
        else:
            agents[agent.id] = agent

    skills = load_skill_registry(root, project=project, extension_config=skill_config)
    catalog = AgentCatalog(dict(sorted(agents.items())), skills)
    _check_links(root, catalog, issues, verify_all=validate_bodies)
    if validate_bodies and not issues:
        for agent_id in catalog.agents:
            try:
                catalog.load_body(agent_id)
            except AgentError as error:
                issues.extend(error.issues)
    if issues:
        raise AgentError(issues)
    return catalog


@dataclass(frozen=True)
class AgentRequest:
    query: str = ""
    agent: str | None = None
    team: str | None = None
    task: str | None = None
    stage: str | None = None
    version: str | None = None
    edition: str | None = None
    files: tuple[str, ...] = ()
    changed_files: tuple[str, ...] = ()
    extensions: tuple[str, ...] = ()
    modules: tuple[str, ...] = ()
    models: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    skills: tuple[str, ...] = ()
    evidence: tuple[str | dict, ...] = ()
    capabilities: tuple[str, ...] = ()
    authorized_capabilities: tuple[str, ...] = ()
    organization_policy: dict | None = None
    project_policy: dict | None = None
    operation_scope: str = "local"


def _request_valid(request: AgentRequest) -> None:
    from .agent_capabilities import CAPABILITIES, SCOPES

    if not isinstance(request.query, str) or any(not isinstance(item, str) for item in request.errors):
        raise ValueError("agent query and error signals must be text")
    if any(value is not None and not nonempty(value) for value in (request.agent, request.team, request.stage)):
        raise ValueError("agent, team, and stage selectors must be nonempty text")
    if request.task is not None and not isinstance(request.task, str):
        raise ValueError("agent task selector must be text")
    if request.version is not None and not valid_series(request.version):
        raise ValueError("agent target version must be an exact major.minor Odoo series")
    if request.edition is not None and request.edition not in EDITIONS:
        raise ValueError("agent target edition must be community or enterprise")
    if request.operation_scope not in SCOPES:
        raise ValueError("unknown operation scope")
    if any(not valid_path(path) for path in (*request.files, *request.changed_files)):
        raise ValueError("agent file signals must use repository-relative paths")
    for label, items, pattern in (
        ("extension", request.extensions, EXTENSION), ("module", request.modules, IDENTIFIER),
        ("model", request.models, IDENTIFIER),
    ):
        if any(not _match(pattern, item) for item in items):
            raise ValueError(f"invalid agent {label} signal")
    for capability in (*request.capabilities, *request.authorized_capabilities):
        if not isinstance(capability, str) or capability not in CAPABILITIES:
            raise ValueError("unknown agent capability signal")


def _scope(value: str | None) -> str:
    return value.casefold().replace("-", "_") if value else ""


def _source_signals(evidence: tuple) -> list:
    result = []
    for entry in evidence:
        # Bare artifact references can identify supplied requirements or rules,
        # but cannot establish that a project source declaration is current.
        if isinstance(entry, str) and entry.startswith(("artifact:", "EOC-")) and _public_reference(entry):
            result.append(entry)
        elif isinstance(entry, dict) and {
            entry[key] for key in ("freshness", "state") if isinstance(entry.get(key), str)
        } == {"CURRENT"}:
            values = {
                key: entry[key] for key in ("id", "name", "model", "module", "kind")
                if _public_reference(entry.get(key))
            }
            if values:
                result.append({**values, "state": "CURRENT"})
    return result


def _missing_evidence(agent: Agent, records: list) -> list[str]:
    observed = {entry for entry in records if isinstance(entry, str)}
    for entry in records:
        if not isinstance(entry, dict):
            continue
        observed.update(entry[key] for key in ("id", "name", "model", "module") if key in entry)
        if entry.get("kind"):
            observed.add("source:" + entry["kind"])
    missing = []
    for item in agent.metadata["evidence"]:
        needed = item if isinstance(item, str) else item["reference"]
        if needed not in observed:
            missing.append(needed)
    return list(dict.fromkeys(missing))


def _rank_agent(agent: Agent, request: AgentRequest, evidence: list) -> tuple[int, int, list[str], str | None]:
    """Score only curated role signals; return lexical strength separately."""
    from .target_selection import INTENTS

    row = agent.metadata
    query = _normalize(request.query)
    text = " ".join(part for part in (query, _normalize(" ".join(request.errors))) if part)
    if request.agent == agent.id:
        return 10000, 10000, ["explicit agent ID"], None
    for trigger in row["negative_triggers"]:
        if _phrase(text, _normalize(trigger)):
            return 0, 0, [], f"negative trigger: {trigger}"
    if _phrase(text, agent.id) or query == _normalize(agent.name):
        return 1000, 1000, ["exact agent identifier or display name"], None

    lexical = []
    if agent.trust == "canonical":
        lexical.extend((110, f"target task: {item}") for item in INTENTS.get(agent.id, ()) if _phrase(text, item))
    terms = _terms(text)
    aliases = [alias for values in row["aliases"].values() for alias in values]
    for label, values in (("alias", aliases), ("trigger", row["triggers"])):
        for value in values:
            normalized = _normalize(value)
            words = _terms(normalized)
            specificity = min(len(words), 10) * 5
            if text == normalized:
                lexical.append((140 + specificity, f"exact {label}: {value}"))
            elif _phrase(text, normalized):
                lexical.append((88 + specificity, f"matched {label}: {value}"))
            elif not MYANMAR_TEXT.search(normalized) and len(words) >= 2 and words <= terms:
                lexical.append((64 + specificity, f"matched {label} terms: {value}"))
    strength, reason = max(lexical, default=(0, ""))
    score = strength
    reasons = [reason] if reason else []

    for label in ("task", "stage"):
        requested = getattr(request, label)
        if requested and _scope(requested) in {_scope(item) for item in row[f"{label}s"]}:
            score += 18 if label == "task" else 32
            reasons.append(f"{label}: {requested}")
    extensions = set(request.extensions) | {
        Path(path).suffix.casefold() for path in (*request.files, *request.changed_files) if Path(path).suffix
    }
    for label, requested, declared, points in (
        ("file extension", extensions, row["extensions"], 16),
        ("selected skill", set(request.skills), (*row["required_skills"], *row["optional_skills"]), 16),
        ("model", set(request.models) | {model for model in row["models"] if _phrase(text, _normalize(model))}, row["models"], 13),
        ("module", set(request.modules) | {module for module in row["modules"] if _phrase(text, _normalize(module))}, row["modules"], 11),
    ):
        matched = sorted(requested & set(declared))
        if matched:
            score += points
            reasons.append(f"{label}: {', '.join(matched)}")
    if any(
        isinstance(item, dict) and (item.get("model") in row["models"] or item.get("module") in row["modules"])
        for item in evidence
    ):
        score += 7
        reasons.append("current indexed symbol matches source affinity")
    if score:
        known = set(row["required_capabilities"])
        if known and known <= set(request.capabilities) & set(request.authorized_capabilities):
            score += 3
            reasons.append("declared required tools and recorded authorization are present")
    return score, strength, reasons, None


def _skill_scope(catalog: AgentCatalog, agent: Agent, request: AgentRequest) -> tuple[list[str], list[str], list[str]]:
    required, optional, missing = [], [], []
    for field, target in (("required_skills", required), ("optional_skills", optional)):
        for name in agent.metadata[field]:
            skill = catalog.skills.skills[name]
            if skill.applies(request.version, request.edition):
                target.append(name)
            elif field == "required_skills":
                missing.append(name)
    return required, optional, missing


def route_agents(catalog: AgentCatalog, request: AgentRequest, *, limit: int = 4) -> dict:
    """Recommend a role for a task without opening its instructions or granting authority."""
    from .agent_capabilities import missing_required, resolve_capabilities
    from .target_selection import agents_for, guidance_gaps

    _request_valid(request)
    catalog = agents_for(catalog, request.version, request.edition)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("agent recommendation limit must be between 1 and 100")
    if request.agent is not None:
        catalog.agent(request.agent)
    evidence = _source_signals(request.evidence)
    excluded = []
    candidates = []
    scopes = {}
    for agent in catalog.agents.values():
        if not agent.applies(request.version, request.edition):
            excluded.append({"id": agent.id, "reason": "incompatible target Odoo version or edition"})
            continue
        if request.team and _scope(agent.metadata["team"]) != _scope(request.team):
            excluded.append({"id": agent.id, "reason": "outside the requested team"})
            continue
        scope = _skill_scope(catalog, agent, request)
        scopes[agent.id] = scope
        if scope[2]:
            excluded.append({"id": agent.id, "reason": "incompatible required skills: " + ", ".join(scope[2])})
            continue
        score, strength, reasons, negative = _rank_agent(agent, request, evidence)
        if negative:
            excluded.append({"id": agent.id, "reason": negative})
        elif score:
            candidates.append({"id": agent.id, "team": agent.metadata["team"],
                               "score": score, "lexical_strength": strength, "reasons": reasons})

    candidates.sort(key=lambda item: (-item["score"], -item["lexical_strength"], item["id"]))
    clarification = None
    primary = None
    if request.agent:
        if candidates and candidates[0]["id"] == request.agent:
            primary = request.agent
        else:
            clarification = "The explicitly requested role is incompatible with the selected target, team, or required skills."
    elif not candidates:
        clarification = "What outcome is needed: analyze, discover, design, implement, review, test, document, or prepare a release?"
    elif len(candidates) > 1 and (
        candidates[0]["score"] == candidates[1]["score"] or
        (candidates[0]["lexical_strength"] == 0 and candidates[0]["score"] < 60)
    ):
        shortlist = ", ".join(item["id"] for item in candidates[:min(limit, 3)])
        clarification = f"Which responsibility should lead: {shortlist}? Provide the expected artifact or current task stage."
    elif candidates[0]["lexical_strength"] == 0 and candidates[0]["score"] < 32:
        clarification = "Provide the role's expected output or a specific Odoo model, workflow, or failure."
    else:
        primary = candidates[0]["id"]

    supporting, next_agents, required, optional, reasons, missing_caps, missing, matrix = [], [], [], [], [], [], [], {}
    if primary:
        agent = catalog.agent(primary)
        required, optional, _ = scopes[primary]
        reasons = candidates[0]["reasons"]
        if not request.agent:
            supporting = [
                item["id"] for item in candidates[1:]
                if item["lexical_strength"] >= max(90, candidates[0]["lexical_strength"] * 3 // 4)
            ][:limit - 1]
        next_agents = [
            target for target in agent.metadata["handoff_targets"]
            if catalog.agent(target).applies(request.version, request.edition)
            and not _skill_scope(catalog, catalog.agent(target), request)[2]
        ]
        matrix = resolve_capabilities(
            agent, available=request.capabilities, authorized=request.authorized_capabilities,
            organization=request.organization_policy, project=request.project_policy,
            scope=request.operation_scope,
        )
        missing_caps = missing_required(agent, matrix)
        missing = _missing_evidence(agent, evidence)
        missing.extend(guidance_gaps(agent.metadata))
        status = "GUIDE_ONLY" if missing_caps or missing else "RECOMMENDED"
    else:
        status = "BLOCKED" if request.agent else "CLARIFICATION_REQUIRED"
        if request.version and not scopes:
            missing.append(f"No applicable role for {request.version} in this scope. Verify sources manually.")

    return {
        "primary": primary, "supporting": supporting, "recommended_next": next_agents,
        "required_skills": required, "optional_skills": optional, "reasons": reasons,
        "missing_capabilities": missing_caps, "missing_evidence": missing, "capabilities": matrix,
        "clarification": clarification, "excluded": sorted(excluded, key=lambda item: (item["id"], item["reason"])),
        "candidates": candidates[:limit], "relevant_evidence": evidence, "status": status,
        "confidence_basis": "Deterministic role triggers, curated aliases, scoped target, and available indexed signals.",
        "execution": "NOT RUN",
    }
