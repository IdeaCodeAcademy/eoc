"""Operator-created MCP configuration, service authorization and metadata-only receipts."""

import hashlib
import os
import stat
from pathlib import Path

from .agent_capabilities import load_capability_policy, resolve_capabilities
from .change_detection import project_identity
from .mcp_contract import CAPS, PROFILES, Host, MCPFault, encoded
from .memory_schema import REVISION
from .platform_support import BINARY, NOFOLLOW, NONBLOCK, open_read, private
from .rules import EDITIONS, read_json, safe_path, valid_series
from .workflow_store import utc_now

SCOPE = {
    "minimal": ("eoc_project_status", "eoc_knowledge_search", "eoc_discover", "eoc_context_build"),
    "developer": ("eoc_project_", "eoc_knowledge_", "eoc_discover", "eoc_context_", "eoc_rules_", "eoc_source_",
                  "eoc_gap_", "eoc_impact_", "eoc_skills_", "eoc_agents_", "eoc_workflow_", "eoc_quality_",
                  "eoc_memory_search", "eoc_memory_show"),
    "business_analyst": ("eoc_project_status", "eoc_knowledge_", "eoc_discover", "eoc_gap_", "eoc_agents_select",
                         "eoc_skills_select", "eoc_context_build", "eoc_ticket_read"),
    "qa": ("eoc_project_status", "eoc_quality_", "eoc_test_", "eoc_memory_", "eoc_workflow_report",
           "eoc_rules_", "eoc_context_build"),
    "administration": ("eoc_connector_", "eoc_project_status", "eoc_project_capabilities"),
}
DEFAULTS = {"knowledge_read", "connector_read"}
MIGRATION_GRANTS = {"knowledge_read", "source_read", "source_discovery"}
MIGRATION_PROFILES = {"developer", "qa", "custom"}
SETTINGS = {"profile", "read_only", "transport", "custom_tools", "capabilities", "version", "edition", "revision",
            "source_config", "agent", "capability_policy", "organization_memory", "audit", "timeout", "limit",
            "max_bytes", "version_tools", "migration_config"}


def _check(condition):
    if not condition:
        raise MCPFault("VALIDATION_FAILED", "Invalid or unsafe MCP host settings.")


def _private(path, *, directory=False):
    info = path.lstat()
    _check(private(path, info, 0o022 if directory else 0o077))
    _check(stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1)


def _settings(project):
    folder = project / ".eoc"
    path = folder / "mcp.json"
    if folder.exists() or folder.is_symlink():
        _private(folder, directory=True)
    if not path.exists() and not path.is_symlink():
        return {}
    _private(path)
    with os.fdopen(open_read(path), "rb") as stream:
        data = stream.read(65537)
    _check(len(data) <= 65536)
    record = read_json(data.decode("utf-8"))
    _check(isinstance(record, dict) and set(record) == {"schema_version", "mcp"}
           and type(record["schema_version"]) is int and record["schema_version"] == 1)
    cfg = record["mcp"]
    _check(isinstance(cfg, dict) and not cfg.keys() - {"enabled", "server", "connectors"})
    if cfg.get("enabled") is not True:
        raise MCPFault("PERMISSION_DENIED", "The local MCP policy is disabled.")
    return cfg


def _names(names):
    _check(isinstance(names, list) and all(isinstance(item, str) and item for item in names))
    _check(len(set(names)) == len(names))
    return set(names)


def load_host(root, project, *, profile=None, timeout=None, limit=None, transport=None):
    """Do not consult desktop client settings or import any discovered server."""
    project = Path(project).resolve(strict=True)
    root = Path(root).resolve(strict=True)
    _check(project.is_dir() and root.is_dir())
    config = _settings(project)
    opts = config.get("server", {})
    _check(isinstance(opts, dict) and not opts.keys() - SETTINGS and opts.get("read_only", True) is True)
    chosen = profile or opts.get("profile", "minimal")
    _check(chosen in PROFILES)
    if "profile" in opts and chosen != opts["profile"]:
        raise MCPFault("PERMISSION_DENIED", "The project pins another tool profile.")
    timeout = opts.get("timeout", 15) if timeout is None else timeout
    limit = opts.get("limit", 25) if limit is None else limit
    maximum = opts.get("max_bytes", 98304)
    _check(type(timeout) in (float, int) and 0.05 <= timeout <= 120)
    _check(type(limit) is int and 1 <= limit <= 100 and type(maximum) is int and 2048 <= maximum <= 524288)
    _check(type(opts.get("timeout", 120)) in (float, int) and 0.05 <= opts.get("timeout", 120) <= 120)
    _check(type(opts.get("limit", 100)) is int and 1 <= opts.get("limit", 100) <= 100)
    for key in ("audit", "organization_memory", "version_tools"):
        _check(type(opts.get(key, False)) is bool)
    version, edition = opts.get("version", "20.0"), opts.get("edition", "community")
    revision = opts.get("revision")
    _check(valid_series(version) and edition in EDITIONS)
    _check(revision is None or isinstance(revision, str) and REVISION.fullmatch(revision))
    for key in ("source_config", "capability_policy", "migration_config"):
        if key in opts:
            _check(isinstance(opts[key], str) and safe_path(project, opts[key]).is_file())
    grants = _names(opts.get("capabilities", sorted(DEFAULTS)))
    _check(grants <= CAPS)
    source_config = opts.get("source_config")
    if (project / ".eoc/installation.json").exists():
        from .project_setup import project_policy

        settings = project_policy(project)
        _check(not source_config or source_config == settings["config"])
        source_config = settings["config"]
        for key in ("version", "edition"):
            _check(key not in opts or opts[key] == settings[key])
        version, edition = settings["version"], settings["edition"]
        if settings["memory"] == "off":
            grants -= {"memory_read", "memory_review"}
    agent = opts.get("agent")
    authority = load_capability_policy(project, opts.get("capability_policy"))
    if agent is not None:
        from .agents import load_agent_registry

        _check(isinstance(agent, str))
        from .target_selection import agents_for

        role = agents_for(load_agent_registry(root), version, edition).agent(agent)
        _check(role.applies(version, edition))
    else:
        role = {"capabilities": dict.fromkeys(CAPS, True), "allowed_operations": tuple(CAPS)}
    local = grants & {"knowledge_read", "source_read", "source_discovery"}
    matrix = resolve_capabilities(role, available=local, authorized=local, **authority)
    grants -= {key for key in local if matrix[key]["effective"] != "ALLOWED"}
    if "source_read" not in grants:
        grants.discard("source_discovery")
    if "knowledge_read" not in grants:
        grants.clear()
    if "memory_read" not in grants:
        grants.discard("memory_review")
    if chosen not in {"developer", "qa", "custom"}:
        grants -= {"memory_read", "memory_review"}
    custom = _names(opts.get("custom_tools", []))
    _check(bool(custom) == (chosen == "custom"))
    selected = transport or opts.get("transport", "stdio")
    _check(selected in ("stdio", "streamable-http") and opts.get("transport", selected) in ("stdio", "streamable-http"))
    if opts.get("transport", selected) != selected:
        raise MCPFault("PERMISSION_DENIED", "The project pins another transport.")
    connectors = {}
    if "connectors" in config:
        from .mcp_client import validate_connectors

        connectors = validate_connectors(config["connectors"])
    known = "version" in opts or (project / ".eoc/installation.json").exists()
    if "source_read" in grants and not known:
        from .source_project import _read_config, load_project

        observed = load_project(project, config=source_config)
        declared, _ = _read_config(project, source_config)
        known = bool(declared.get("version") or any(s.version for s in observed.sources))
        if observed.report["conflicts"]:
            _check(opts.get("version_tools", False))
            known = False
        version = observed.version
        edition = opts.get("edition", observed.edition)
        if agent:
            scoped = agents_for(load_agent_registry(root), version, edition).agent(agent)
            _check(scoped.applies(version, edition))
    migration_config, migration_digest = None, None
    if "migration_config" in opts and chosen in MIGRATION_PROFILES and MIGRATION_GRANTS <= grants:
        from .migration_snapshot import digest, read_config

        migration_config = opts["migration_config"]
        migration_digest = digest(read_config(project, migration_config))
    return Host(root, project, chosen, version, edition, source_config, revision, agent,
                frozenset(grants), min(timeout, opts.get("timeout", 120)), min(limit, opts.get("limit", 100)),
                connectors, opts.get("organization_memory", False), tuple(sorted(custom)), maximum,
                opts.get("audit", False), selected, opts.get("version_tools", False), target_known=known,
                migration_config=migration_config, migration_digest=migration_digest)


def permitted(host, name, tool):
    if tool.capability not in host.capabilities:
        return False
    if name.startswith(("eoc_compare_", "eoc_migration_")):
        return bool(host.migration_config and host.migration_digest and host.profile in MIGRATION_PROFILES
                    and MIGRATION_GRANTS <= host.capabilities and (host.profile != "custom" or name in host.custom_tools))
    if host.profile == "custom":
        return name in host.custom_tools
    if host.version_tools and name.startswith(("eoc_version", "eoc_compatibility_")):
        return host.profile in {"developer", "qa", "business_analyst"} and (
            name != "eoc_compatibility_check" or "source_discovery" in host.capabilities)
    return any(name.startswith(key) if key.endswith("_") else name == key for key in SCOPE[host.profile])


def audit(host, name, code, size):
    """Never log arguments, response content, environment values, paths or exception text."""
    if not host.audit:
        return
    folder = host.project / ".eoc"
    folder.mkdir(mode=0o700, exist_ok=True)
    _private(folder, directory=True)
    path = folder / "mcp-audit.jsonl"
    event = {"at": utc_now(), "project": project_identity(host.project), "profile": host.profile,
             "tool": name, "outcome": code, "output_bytes": size}
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | NOFOLLOW | NONBLOCK | BINARY, 0o600)
    try:
        info = os.fstat(fd)
        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and private(path, info))
        data = encoded({**event, "sha256": hashlib.sha256(encoded(event)).hexdigest()}) + b"\n"
        _check(os.write(fd, data) == len(data))
    finally:
        os.close(fd)

