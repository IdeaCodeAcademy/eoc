"""Resolve authorization for EOC-controlled planning decisions."""

from pathlib import Path

from .rules import read_json, safe_path

CAPABILITIES = (
    "knowledge_read", "source_read", "source_discovery", "code_proposal", "workspace_edit",
    "test_generation", "test_execution", "database_read", "database_write", "git_read", "git_write",
    "external_communication", "deployment",
)
STATES = {"ALLOWED", "CONDITIONAL", "DENIED", "UNAVAILABLE"}
SCOPES = ("local", "disposable", "production")
DISPOSABLE_ONLY = {"test_execution", "database_read", "database_write"}
PHASE_DENIED = {"deployment", "external_communication"}
READ_ONLY_CONTEXT = {"knowledge_read", "code_proposal", "test_generation"}


def declared_state(value) -> str:
    if value is True:
        return "ALLOWED"
    if value is False:
        return "DENIED"
    if isinstance(value, str) and value.upper() in STATES:
        return value.upper()
    raise ValueError("capability declaration must be a boolean or a capability state")


def _as_names(values) -> set[str]:
    names = set(values)
    if not names <= set(CAPABILITIES):
        raise ValueError("unknown capability name")
    return names


def _policy(values) -> dict[str, str]:
    if values is None:
        return {}
    if not isinstance(values, dict) or not values.keys() <= set(CAPABILITIES):
        raise ValueError("policy capability keys must be recognized")
    return {name: declared_state(state) for name, state in values.items()}


def load_capability_policy(project: Path | None, config: str | None) -> dict:
    """Read explicit, project-contained restrictions with no ambient config lookup."""
    if not config:
        return {}
    if project is None:
        raise ValueError("--capability-policy requires an explicit --project")
    home = Path(project).resolve(strict=True)
    path = safe_path(home, config)
    if not path.is_file():
        raise ValueError("missing capability policy file")
    with path.open("rb") as source:
        data = source.read(32769)
    if len(data) > 32768:
        raise ValueError("capability policy exceeds the portable size limit")
    policy = read_json(data.decode("utf-8"))
    if (not isinstance(policy, dict) or type(policy.get("schema_version")) is not int
            or policy["schema_version"] != 1 or policy.keys() - {"schema_version", "organization", "project"}):
        raise ValueError("expected capability policy schema_version 1 and organization/project restrictions")
    return {layer: _policy(policy.get(layer)) for layer in ("organization", "project")}


def resolve_capabilities(agent, *, available=(), authorized=(), organization=None, project=None, scope="local") -> dict:
    """Intersect declarations, tools, explicit authorization, policy, and target."""
    meta = getattr(agent, "metadata", agent)
    availability, authorizations = _as_names(available), _as_names(authorized)
    layers = (_policy(organization), _policy(project))
    if scope not in SCOPES:
        raise ValueError("unknown operation scope")
    declared = meta["capabilities"]
    restricted = set(meta.get("restricted_operations", ()))
    allowed = set(meta.get("allowed_operations", ()))
    matrix = {}
    for name in CAPABILITIES:
        state = declared_state(declared.get(name, False))
        policy = {layer.get(name) for layer in layers}
        if name in PHASE_DENIED or (scope == "production" and name not in READ_ONLY_CONTEXT):
            effective, detail = "DENIED", "Outside Phase 5 operational scope."
        elif state == "DENIED" or name in restricted or name not in allowed or "DENIED" in policy:
            effective, detail = "DENIED", "Restricted by the role or a policy."
        elif state == "UNAVAILABLE" or "UNAVAILABLE" in policy or name not in availability:
            effective, detail = "UNAVAILABLE", "No available tool was established for the current host and task."
        elif name in DISPOSABLE_ONLY and scope != "disposable":
            effective, detail = "CONDITIONAL", "A disposable target must be identified before permission can be effective."
        elif name not in authorizations:
            effective, detail = "CONDITIONAL", "Explicit authorization for this operation is missing."
        else:
            effective, detail = "ALLOWED", "The role, host, policy, target and recorded authorization permit this operation."
        matrix[name] = {"declared": state, "available": name in availability, "authorized": name in authorizations,
                        "effective": effective, "reason": detail}
    return matrix


def missing_required(agent, matrix: dict) -> list[str]:
    meta = getattr(agent, "metadata", agent)
    return [name for name in meta["required_capabilities"] if matrix[name]["effective"] != "ALLOWED"]


def check_operation(agent, operation: str, **constraints) -> dict:
    """Reject or admit a proposed operation without dispatching an action."""
    if operation not in CAPABILITIES:
        raise ValueError("unknown requested capability")
    item = resolve_capabilities(agent, **constraints)[operation]
    return {"operation": operation, "status": "ALLOWED" if item["effective"] == "ALLOWED" else "REJECTED",
            **item, "execution": "NOT RUN"}
