"""Read bounded projections of the operator's migration pair. No scanning, cache writes or report exports."""

import re
from collections import Counter

from .mcp_contract import MCPFault
from .mcp_policy import permitted
from .mcp_services import DISCOVER, IDENTIFIER, _page, _pick, _tool


def _read(description, *fields, **properties):
    return _tool(description, DISCOVER, paged=True, required=fields,
                 **dict.fromkeys(fields, IDENTIFIER), **properties)


TOOLS = {
    "eoc_compare_versions": _read("Compare the configured endpoints. Static observations only."),
    "eoc_compare_module": _read("List observed differences within one module.", "module"),
    "eoc_compare_model": _read("Compare declarations on one model.", "model"),
    "eoc_compare_field": _read("Compare a field declaration by model and field.", "model", "field"),
    "eoc_compare_method": _read("Compare a method declaration by model and method.", "model", "method"),
    "eoc_migration_inventory": _read("List visible module metadata by side. Installation remains unverified."),
    "eoc_migration_analyze": _read("Summarize migration gaps, evidence and review responsibilities."),
    "eoc_migration_dependencies": _read("Inspect module requirements and blockers for the selected scope."),
    "eoc_migration_replacements": _read("Review module and feature candidates. No retirement approval."),
    "eoc_migration_risks": _read("Inspect module risks, factors and static confidence."),
    "eoc_migration_estimate": _read("Read conditional module ranges with their assumptions."),
    "eoc_migration_plan": _read("Review proposed stages, blockers and approval gates without starting a workflow."),
    "eoc_migration_report": _read("Read report sections in memory. No file export.",
                                  view={"type": "string", "enum": ["management", "technical"]}),
}


def _pair(host):
    from .migration_snapshot import SIDES, capture, digest, read_config

    try:
        config = read_config(host.project, host.migration_config)
        if digest(config) != host.migration_digest:
            raise MCPFault("STALE_EVIDENCE")
        bound = [side for side in SIDES if config[side]["version"] == host.version
                 and config[side]["edition"] == host.edition]
        if (host.target_known or host.agent or host.revision) and not bound:
            raise MCPFault("PERMISSION_DENIED")
        snapshots = {side: capture(host.project, config, side, write=False) for side in SIDES}
        if host.revision and not any(snapshots[side].get("revision") == host.revision for side in bound):
            raise MCPFault("STALE_EVIDENCE")
    except MCPFault:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise MCPFault("STALE_EVIDENCE") from exc
    return config, snapshots["source"], snapshots["target"]


def _endpoint(snapshot):
    return {**_pick(snapshot, "version", "edition", "revision", "id"),
            "coverage": _pick(snapshot["coverage"], "mode", "complete", "enterprise", "missing")}


def _difference(row):
    result = _pick(row, "kind", "declaration", "module", "model", "name", "status", "confidence",
                   "implications", "assessment", "behavior_verified", "caller_count")
    # Return the type of change and evidence anchors, never attribute values or source snippets.
    for field in ("module", "model", "name"):
        symbol = result.get(field)
        if symbol and (len(symbol) > IDENTIFIER["maxLength"] or not re.fullmatch(IDENTIFIER["pattern"], symbol)):
            result[field] = "[REDACTED]"
    result["changed_attributes"] = sorted(row["changes"])
    for side in ("before", "after"):
        ref = row[side]
        result[side] = _pick(ref, "origin", "revision", "line_start", "fact", "fingerprint") if ref else None
    return result


def _inventory(source, target):
    return [{"side": snap["side"], "module": module, "dependencies": len(meta["depends"]),
             **_pick(meta, "origin", "installable", "ambiguous")}
            for snap in (source, target) for module, meta in sorted(snap["modules"].items())]


def _dependencies(graph):
    blocked = set(graph["blocked"])
    return [{"module": module, "blocked": module in blocked, "requires": direct[:20],
             "requires_count": len(direct), "dependants": len(graph["reverse"].get(module, []))}
            for module, direct in sorted(graph["direct"].items())]


def _report(report, view, summary):
    graph = report["dependencies"]
    if view == "technical":
        return [{"section": "dependencies", "blocked_modules": len(graph["blocked"]), "cycles": len(graph["cycles"])},
                {"section": "edition", "findings": dict(Counter(r["status"] for r in report["edition"]))},
                {"section": "data", "mappings": len(report["mappings"]), "approval_required": True},
                {"section": "regression", "proposed_checks": len(report["regression"]), "executed": False},
                {"section": "work", "packages": len(report["plan"]), "approval_required": True}]
    return [{"section": "summary", **summary},
            {"section": "recommendation", "text": report["recommendation"]},
            {"section": "decisions", "items": report["decisions"], "approval_required": True},
            {"section": "vendor", **_pick(report["vendor"], "eligibility", "edition_change")}]


def _assessment(name, args, report):
    effort = report["estimate"]
    graph = report["dependencies"]
    summary = {"counts": report["counts"], "risk_distribution": report["risk_distribution"],
               "blockers": len(graph["blocking"]),
               "effort": _pick(effort, "status", "unit", "optimistic", "expected", "pessimistic", "basis")}
    if name == "eoc_migration_analyze":
        return report["handoffs"], summary
    if name == "eoc_migration_dependencies":
        return _dependencies(graph), {"cycles": len(graph["cycles"]), "blocked": len(graph["blocked"])}
    if name == "eoc_migration_replacements":
        # Feature labels can contain private business descriptions. Preserve a stable row number.
        return [{"row": i, **_pick(r, "module", "scope", "status", "functional_fit",
                                   "retirement_allowed", "approval_required")}
                for i, r in enumerate(report["replacements"])], {"retirement_allowed": False}
    if name == "eoc_migration_risks":
        return [_pick(r, "module", "risk", "confidence", "factors", "declared_tests")
                for r in report["risks"]], {"distribution": report["risk_distribution"]}
    if name == "eoc_migration_estimate":
        return effort["modules"], {"effort": summary["effort"], "limitations": effort["limitations"]}
    if name == "eoc_migration_plan":
        return [{**_pick(r, "id", "name", "module", "status", "role", "risk", "effort", "approval_required"),
                 "dependencies": r["dependencies"][:20], "dependency_count": len(r["dependencies"]),
                 "blockers": len(r["blockers"])} for r in report["plan"]], {"execution": "NOT RUN"}
    view = args.get("view", "management")
    return _report(report, view, summary), {"view": view}


def invoke(host, name, args):
    if name not in TOOLS or not permitted(host, name, TOOLS[name]):
        raise MCPFault("PERMISSION_DENIED")
    config, source, target = _pair(host)
    scope = {"source": _endpoint(source), "target": _endpoint(target), "synthetic": config.get("synthetic", False),
             "runtime": "NOT RUN", "production": "BLOCKED"}
    if name == "eoc_migration_inventory":
        return _page(host, args, _inventory(source, target), **scope)

    from .migration import analyze_pair, comparison

    if name.startswith("eoc_compare_"):
        filters = _pick(args, "module", "model")
        for kind in ("field", "method"):
            if kind in args:
                filters.update(kind=kind, name=args[kind])
        rows = comparison(source, target, **filters)
        page = _page(host, args, rows, counts=dict(Counter(r["status"] for r in rows)),
                     status="OBSERVED" if rows else "UNVERIFIED", **scope)
        page["items"] = [_difference(row) for row in page["items"]]
        return page
    report = analyze_pair(source, target, config)
    items, metadata = _assessment(name, args, report)
    return _page(host, args, items, status=report["status"], **metadata, **scope)
