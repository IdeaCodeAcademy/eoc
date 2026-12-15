"""Opt-in target inspection for local MCP hosts. No endpoint, root or grants supplied over the wire."""

from dataclasses import replace

from . import versions
from .mcp_contract import MCPFault
from .mcp_services import IDENTIFIER, SOURCE, _page, _tool
from .version_detection import detect

TARGET = {"version": {"type": "string", "pattern": "^[1-9][0-9]*[.][0-9]+$", "maxLength": 20},
          "edition": {"type": "string", "enum": ["community", "enterprise"]}}
TOOLS = {
    "eoc_version_detect": _tool("Read local declaration evidence and conflicts.", SOURCE),
    "eoc_versions_list": _tool("List EOC support tiers by Odoo series.", paged=True),
    "eoc_version_support": _tool("Inspect EOC capability limits for a static comparison.", **TARGET),
    "eoc_version_profile": _tool("Read exact static profile, references and limitations.", **TARGET),
    "eoc_version_evidence": _tool("Page through version-specific static facts.", paged=True, **TARGET),
    "eoc_compatibility_check": _tool("Check static compatibility for the active project.", SOURCE,
                                     module=IDENTIFIER, **TARGET),
    "eoc_compatibility_explain": _tool("Explain one exact evidence record.", id=IDENTIFIER, required=("id",)),
}
SCOPED = ("eoc_knowledge_", "eoc_rules_", "eoc_source_", "eoc_skills_", "eoc_agents_", "eoc_memory_",
          "eoc_context_", "eoc_discover", "eoc_gap_", "eoc_impact_", "eoc_workflow_plan", "eoc_quality_", "eoc_test_")


def extension(host, entries):
    if not (host.version_tools or set(host.custom_tools).intersection(TOOLS)):
        return entries
    for key, spec in entries.items():
        if key.startswith(SCOPED):
            schema = {**spec.schema, "properties": {**spec.schema["properties"], **TARGET}}
            entries[key] = replace(spec, schema=schema)
    entries.update(TOOLS)
    return entries


def guard(host, args):
    if host.version_tools and not host.target_known:
        raise MCPFault("MISSING_EVIDENCE")
    if args.get("version", host.version) != host.version or args.get("edition", host.edition) != host.edition:
        raise MCPFault("PERMISSION_DENIED", "Select the registered project target.")
    return {key: value for key, value in args.items() if key not in TARGET}


def observed(host):
    """Recheck the active project on technical reads, including after an in-place checkout switch."""
    if SOURCE not in host.capabilities:
        return replace(host, community_revision=host.revision)
    from .source_project import load_project

    project = load_project(host.project, version=host.version, edition=host.edition, config=host.source_config)
    revisions = {s.revision for s in project.sources if s.type == "community" and s.revision}
    if project.report["conflicts"] or len(revisions) > 1 or host.revision and revisions - {host.revision}:
        raise MCPFault("STALE_EVIDENCE")
    return replace(host, community_revision=next(iter(revisions), host.revision))


def invoke(host, name, args):
    version = args.get("version", host.version)
    edition = args.get("edition", host.edition)
    if name == "eoc_versions_list":
        return _page(host, args, [versions.profile(v) for v in versions.series()])
    if (not host.target_known and "version" not in args
            and name in {"eoc_version_support", "eoc_version_profile", "eoc_version_evidence"}):
        raise MCPFault("MISSING_EVIDENCE")
    if name == "eoc_version_support":
        return versions.profile(version, edition)
    if name == "eoc_version_profile":
        return versions.details(version, edition)
    if name == "eoc_version_evidence":
        return _page(host, args, versions.facts(version, edition), scope=versions.profile(version, edition))
    if name == "eoc_compatibility_explain":
        return versions.explain(args["id"])
    if SOURCE not in host.capabilities:
        raise MCPFault("PERMISSION_DENIED")
    if name == "eoc_version_detect":
        return detect(host.project, config=host.source_config)
    guard(host, args)
    if "source_discovery" not in host.capabilities:
        raise MCPFault("PERMISSION_DENIED")
    from .version_cli import evaluate

    data = detect(host.project, version=host.version, edition=host.edition, config=host.source_config)
    return evaluate(data, host.project, config=host.source_config, module=args.get("module"), revision=host.revision)
