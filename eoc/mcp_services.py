"""Read-only local tools for the Phase 9 dispatcher. No SDK or command execution."""

import json

from .mcp_contract import MCPFault, Tool
from .target_selection import agents_for, knowledge_for, rules_for, skills_for

TASKS = ("backend", "frontend", "performance", "migration", "review", "integration", "documentation", "discovery")
QUERY = {"type": "string", "minLength": 1, "maxLength": 512}
IDENTIFIER = {"type": "string", "minLength": 1, "maxLength": 128, "pattern": "^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$"}
TASK = {"type": "string", "enum": list(TASKS)}
PAGING = {"limit": {"type": "integer", "minimum": 1, "maximum": 100},
          "offset": {"type": "integer", "minimum": 0, "maximum": 10000}}
KNOWLEDGE = "knowledge_read"
SOURCE = "source_read"
DISCOVER = "source_discovery"
MEMORY = "memory_read"


def _tool(description, capability=KNOWLEDGE, *, paged=False, required=(), **properties):
    if paged:
        properties.update(PAGING)
    return Tool(description, capability, {"type": "object", "properties": properties,
                                        "additionalProperties": False, "required": list(required)}, paged)


def tools() -> dict[str, Tool]:
    """Every tool is bound to a trusted host, never to a client-supplied target."""
    by_id = {"id": IDENTIFIER, "required": ("id",)}
    query = {"query": QUERY, "required": ("query",)}
    role = {**query, "task": TASK}
    model = {"model": IDENTIFIER, "required": ("model",)}
    method = {**model, "method": IDENTIFIER, "required": ("model", "method")}
    flag = {"type": "boolean"}
    return {
        "eoc_project_status": _tool("Show the active project identity and configured Odoo target."),
        "eoc_project_capabilities": _tool("List effective host grants and read-only boundaries."),
        "eoc_project_detect": _tool("Detect project source metadata without scanning or running Odoo.", SOURCE),
        "eoc_rules_list": _tool("List compatible engineering rules.", paged=True),
        "eoc_rules_search": _tool("Match literal text in scoped engineering rules.", paged=True, **query),
        "eoc_rules_select": _tool("Select scoped engineering rules for a task and optional query.",
                                  paged=True, task=TASK, query=QUERY),
        "eoc_rules_show": _tool("Read one applicable engineering rule by ID.", **by_id),
        "eoc_knowledge_search": _tool("Rank compatible knowledge by keywords or symbols.", paged=True, **query),
        "eoc_knowledge_show": _tool("Read a knowledge document and its evidence status.", **by_id),
        "eoc_knowledge_related": _tool("List incoming and outgoing knowledge links.", **by_id),
        "eoc_knowledge_coverage": _tool("List catalog coverage by topic.", paged=True),
        "eoc_source_status": _tool("Check the private Phase 3 index and target compatibility.", SOURCE),
        "eoc_source_modules": _tool("List indexed modules, without claiming installation.", SOURCE, paged=True),
        "eoc_source_model": _tool("Locate model declarations and extensions.", SOURCE, paged=True, **model),
        "eoc_source_field": _tool("Locate a field declaration by model and field.", SOURCE, paged=True,
                                  model=IDENTIFIER, field=IDENTIFIER, required=("model", "field")),
        "eoc_source_method": _tool("Locate method declarations by model and method.", SOURCE, paged=True, **method),
        "eoc_source_overrides": _tool("Trace potential method overrides and super calls.", SOURCE, paged=True, **method),
        "eoc_source_views": _tool("Find views for one model.", SOURCE, paged=True, **model),
        "eoc_source_dependencies": _tool("Trace direct and missing module dependencies.", SOURCE, paged=True,
                                         module=IDENTIFIER, required=("module",)),
        "eoc_discover": _tool("Find feature candidates in knowledge and authorized static source.",
                              paged=True, **query),
        "eoc_gap_analyze": _tool("Compare up to five proposed criteria with indexed evidence. Human review required.",
                                 DISCOVER, criteria={"type": "array", "items": QUERY,
                                                     "minItems": 1, "maxItems": 5}, **query),
        "eoc_impact_analyze": _tool("Estimate static impact for an exact graph identifier in query.",
                                    DISCOVER, paged=True, **query),
        "eoc_skills_list": _tool("List compatible Odoo procedures.", paged=True),
        "eoc_skills_select": _tool("Select procedures and dependencies for a task.", **role),
        "eoc_skills_show": _tool("Read a procedure by registered name or ID.", **by_id),
        "eoc_agents_list": _tool("List compatible Odoo roles.", paged=True),
        "eoc_agents_select": _tool("Recommend an Odoo role without invoking a model.", **role),
        "eoc_agents_plan": _tool("Plan role handoffs without executing a workflow.", **role),
        "eoc_agents_show": _tool("Read one role definition.", **by_id),
        "eoc_context_build": _tool("Build a bounded context with optional source, skills and approved memory.",
                                   budget={"type": "integer", "minimum": 1, "maximum": 24000},
                                   include_source=flag, include_skills=flag, include_memory=flag, **role),
        "eoc_workflow_list": _tool("List canonical workflow definitions.", paged=True),
        "eoc_workflow_show": _tool("Read a workflow definition by ID.", **by_id),
        "eoc_workflow_plan": _tool("Plan an EOC workflow with no state change.", workflow=IDENTIFIER, **query),
        "eoc_workflow_status": _tool("Read a workflow run's state after checking bindings.", "workflow_read", **by_id),
        "eoc_workflow_report": _tool("Read verified workflow stage and artifact metadata by run ID.",
                                     "workflow_read", **by_id),
        "eoc_quality_status": _tool("Read the latest stored quality summary.", "quality_read"),
        "eoc_quality_report": _tool("Read stored quality findings by report fingerprint.", "quality_read",
                                    paged=True, **by_id),
        "eoc_quality_explain": _tool("Explain one registered quality gate.", "quality_read", **by_id),
        "eoc_memory_search": _tool("Search current approved lessons within the authorized scope.",
                                   MEMORY, paged=True, **query),
        "eoc_memory_show": _tool("Read one eligible memory by ID.", MEMORY, **by_id),
        "eoc_memory_candidates": _tool("List review-only draft metadata without approving it.",
                                       "memory_review", paged=True),
        "eoc_test_status": _tool("Read local runner status by request ID, without executing tests.",
                                 "test_read", **by_id),
        "eoc_test_results": _tool("Read local runner test counts with verified scope.", "test_read", **by_id),
    }


def _pick(record, *fields):
    return {key: record[key] for key in fields if key in record}


def _page(host, args, items, **metadata):
    limit = min(host.limit, args.get("limit", 10))
    start = args.get("offset", 0)
    end = start + limit
    return {**metadata, "items": items[start:end], "total": len(items), "offset": start,
            "next_offset": end if end < len(items) and end <= 10000 else None}


def _target(host):
    return {"version": host.version, "edition": host.edition}


def _require(host, *capabilities):
    if not set(capabilities).issubset(host.capabilities):
        raise MCPFault("PERMISSION_DENIED", "The active host has not granted this capability.")


def _missing():
    raise MCPFault("MISSING_EVIDENCE", "No accessible matching record. Verify the identifier and scope.")


def _stale():
    raise MCPFault("STALE_EVIDENCE", "Recheck the target revision and refresh the scoped evidence locally.")


def _rules(host, name, args):
    from .rules import MANDATORY, load_catalog
    from .selection import Criteria, select

    catalog = rules_for(load_catalog(host.root), host.version, host.edition, revision=host.community_revision)
    rules = [rule for rule in catalog.rules if rule.applies(host.version, host.edition)]
    if name == "show":
        for rule in rules:
            if rule.id == args["id"]:
                return rule.record(body=True)
        _missing()
    query = args.get("query", "").strip().casefold()
    if query:
        rules = [rule for rule in rules if query in json.dumps(rule.record(body=True), ensure_ascii=False).casefold()]
    records = [rule.record() for rule in rules]
    if name == "select":
        criteria = Criteria(**_target(host), community_revision=host.community_revision,
                            tasks=(args.get("task", "backend"),))
        selection = select(catalog, criteria)
        selected = selection["selected"]
        if query:
            found = {rule.id for rule in rules}
            selected = [row for row in selected if row["id"] in found or row["enforcement"] in MANDATORY]
        records = selected
    fields = ("id", "title", "category", "path", "enforcement", "severity", "evidence", "reasons")
    return _page(host, args, [_pick(row, *fields) for row in records])


def _knowledge(host, name, args):
    from .knowledge import load_knowledge
    from .knowledge_index import search

    catalog = knowledge_for(load_knowledge(host.root), host.version, host.edition, revision=host.community_revision)
    if name == "search":
        hits = search(catalog, args["query"], **_target(host), community_revision=host.community_revision, limit=None)
        fields = ("id", "path", "title", "score", "reasons", "verification_status", "freshness")
        return _page(host, args, [_pick(hit, *fields) for hit in hits])
    if name == "coverage":
        return _page(host, args, [{"topic": key, **value} for key, value in catalog.coverage_report().items()])
    doc = next((doc for doc in catalog.documents if doc.id == args["id"] and
                doc.applies(host.version, host.edition)), None)
    if not doc:
        _missing()
    if name == "related":
        return catalog.related(doc.id)
    return {**doc.record(body=True), "verification_status": catalog.verification(doc, host.version, host.edition),
            "freshness": catalog.freshness(doc)}


def _roles(host, group, name, args):
    from .agent_capabilities import CAPABILITIES
    from .agent_plan import plan_roles
    from .agents import AgentRequest, load_agent_registry, route_agents
    from .skills import SkillRequest, load_skill_registry, select_skills

    agents = group == "agents"
    catalog = load_agent_registry(host.root) if agents else load_skill_registry(host.root)
    catalog = (agents_for if agents else skills_for)(catalog, host.version, host.edition, revision=host.community_revision)
    if name in {"list", "show"}:
        prefix = "supported_" if agents else ""
        entries = catalog.agents if agents else catalog.skills
        scoped = []
        for key, item in sorted(entries.items()):
            meta = item.metadata
            if (host.edition not in meta[prefix + "editions"]
                    or not {"*", host.version}.intersection(meta[prefix + "versions"])):
                continue
            if name == "show" and args["id"] in (key, meta["id"]):
                return {**item.record(), "body": catalog.load_body(key), "execution": "NOT RUN"}
            scoped.append(_pick(meta, "id", "name", "description", "team", "category"))
        if name == "show":
            _missing()
        return _page(host, args, scoped)
    options = {**_target(host), "query": args["query"], "task": args.get("task")}
    if not agents:
        return select_skills(catalog, SkillRequest(**options), limit=min(host.limit, 12))
    granted = tuple(sorted(host.capabilities.intersection(CAPABILITIES)))
    request = AgentRequest(**options, capabilities=granted, authorized_capabilities=granted)
    routing = route_agents(catalog, request)
    if name == "plan":
        return plan_roles(catalog, request, routing)
    return {**_pick(routing, "status", "primary", "supporting", "reasons", "required_skills", "optional_skills",
                    "recommended_next", "missing_capabilities", "missing_evidence", "clarification"),
            "execution": "NOT RUN"}


def _project(host, name):
    from .change_detection import project_identity

    if name == "capabilities":
        return {"profile": host.profile, "agent": host.agent, "effective": sorted(host.capabilities),
                "read_only": True, "execution": "NOT RUN"}
    if name == "status":
        return {"project_id": project_identity(host.project), "target": _target(host),
                "revision": host.revision, "runtime": "NOT RUN", "read_only": True}
    return _pick(_sources(host).report, "project", "target", "sources", "missing", "conflicts", "runtime")


def _sources(host):
    from .source_project import load_project

    _require(host, SOURCE)
    try:
        return load_project(host.project, config=host.source_config, **_target(host))
    except (OSError, ValueError) as error:
        raise MCPFault("MISSING_CONFIGURATION") from error


def _index(host, *, summary=False, optional=False):
    from .source_index import status

    project = _sources(host)
    try:
        state = status(project)
    except RuntimeError as error:
        raise MCPFault("STALE_EVIDENCE") from error
    scope = _pick(state, "state", "counts", "stale_reasons", "runtime", "scope_changed")
    scope.update(target=project.report["target"], conflicts=project.report["conflicts"])
    if host.revision:
        # The Community source is the anchor for the configured Odoo series.
        pins = [source for source in project.sources if source.type == "community"]
        scope["pin_match"] = bool(pins) and all(
            source.revision == host.revision and source.dirty is False for source in pins)
    if summary:
        return scope
    if state["state"] == "MISSING" and optional:
        return None, scope
    if state["state"] == "MISSING":
        raise MCPFault("MISSING_EVIDENCE", "Run an authorized local source scan first.")
    if state["state"] != "CURRENT" or scope["conflicts"] or scope.get("pin_match") is False:
        _stale()
    return project, scope


def _entities(project, **filters):
    from .source_index import SourceIndexError, entities

    try:
        rows = entities(project, **filters)
    except SourceIndexError as error:
        raise MCPFault("STALE_EVIDENCE") from error
    if any(row["evidence"]["freshness"] != "CURRENT" for row in rows):
        _stale()
    return rows


def _source(host, name, args):
    from .source_analysis import (
        _field_record,
        _method_record,
        _record,
        dependencies,
        trace_model,
    )
    if name == "status":
        return _index(host, summary=True)
    project, scope = _index(host)
    model = args.get("model")
    if name == "dependencies":
        result = dependencies(_entities(project, kinds="module"), args["module"], depth=2)
        if not result["tree"]["resolved"]:
            _missing()
        return _page(host, args, result["direct"], source_scope=scope, module=args["module"],
                     missing=result["missing"][:host.limit], cycles=result["cycles"][:host.limit],
                     evidence=result["tree"]["evidence"][:host.limit])
    if name == "overrides":
        result = trace_model(_entities(project, model=model), model, args["method"])
        return _page(host, args, result["overrides"], model=model, method=args["method"],
                     declarations=result["methods"][:host.limit], runtime_mro="UNKNOWN", source_scope=scope)
    kind = {"modules": "module", "views": "view"}.get(name, name)
    rows = _entities(project, kinds=kind, model=model, name=args.get(kind) if kind in ("field", "method") else None)
    projection = {"field": _field_record, "method": _method_record}.get(kind, _record)
    metadata = {"source_scope": scope}
    if kind == "model":
        metadata.update(model=model, contributors=sorted({row["module"] for row in rows}), runtime_mro="UNKNOWN")
    return _page(host, args, [projection(row) for row in rows], **metadata)


def _analysis(host, name, args):
    from .knowledge import load_knowledge
    from .knowledge_index import search
    from .source_analysis import discover, gap, impact

    query = args["query"]
    project, scope = None, {"state": "NOT_AUTHORIZED", "runtime": "NOT RUN"}
    if name != "discover" or {SOURCE, DISCOVER} <= host.capabilities:
        _require(host, SOURCE, DISCOVER)
        project, scope = _index(host, optional=name == "discover")
    rows = _entities(project) if project else []
    if name == "impact_analyze":
        result = impact(rows, query)
        return _page(host, args, result["direct"] + result["indirect"], source_scope=scope,
                     **_pick(result, "found", "affected_modules", "suggested_regression_tests", "runtime_resolution"))
    _require(host, KNOWLEDGE)
    hits = search(load_knowledge(host.root), query, **_target(host),
                  community_revision=host.community_revision, limit=min(host.limit, 5))
    if name == "discover":
        data = discover(rows, query, knowledge=hits, limit=max(1, len(rows), len(hits)))
        return _page(host, args, data.pop("candidates"), source_scope=scope, **data)
    criteria = [{"id": f"C{n}", "text": text} for n, text in enumerate(args.get("criteria", [query]), start=1)]
    request = {"id": "MCP", "title": query, "criteria": criteria, **_target(host)}
    # Keep a small reference per criterion. Fetch the full source citations once by knowledge ID.
    summaries = [_pick(hit, "id", "title", "path", "verification_status", "freshness", "score") for hit in hits]
    result = gap(rows, request, knowledge=summaries, target_version=host.version, target_edition=host.edition)
    for item in result["requirements"][0]["criteria"]:
        for key in list(item):
            if isinstance(item[key], list):
                item[key] = item[key][:min(host.limit, 3)]
    return {"source_scope": scope, **result}


def _ledger_grants(host):
    bindings = {"workflow": "workflow_read", "quality": "quality_read", "runner": "test_read"}
    return frozenset(name for name, capability in bindings.items() if capability in host.capabilities)


def _check_memory_pin(host):
    # A configured source tree must corroborate a host pin before Phase 8 can
    # use its observed revision for memory freshness.
    if host.revision and host.source_config and SOURCE in host.capabilities:
        _index(host)


def _memory(host, name, args):
    from .memory_search import search
    from .memory_store import MemoryStore

    _require(host, MEMORY)
    _check_memory_pin(host)
    source = SOURCE in host.capabilities
    store = MemoryStore(host.project, root=host.root, agent=host.agent, allow_source=source,
                        source_config=host.source_config if source else None, revision=host.revision if source else None,
                        allow_organization=host.organization_memory, ledgers=_ledger_grants(host))
    if not store.exists:
        _missing()
    if name == "candidates":
        records = []
        for state in ("CANDIDATE", "PENDING_REVIEW"):
            for row in store.candidates((), explain=True, status=state, **_target(host)):
                if host.version in row["versions"] and host.edition in row["editions"]:
                    records.append(_pick(row, "id", "type", "title", "status", "scope", "freshness", "occurrences"))
        records.sort(key=lambda r: (-r["occurrences"], r["id"]))
        return _page(host, args, records, trust="UNTRUSTED_DATA")
    if name == "show":
        try:
            row = store.get(args["id"])
        except ValueError as error:
            raise MCPFault("MISSING_EVIDENCE") from error
        if host.version not in row["versions"] or host.edition not in row["editions"]:
            _missing()
        if row["freshness"] != "CURRENT" or row["status"] in {"STALE", "CONFLICTED"}:
            _stale()
        if not row["eligible"]:
            _missing()
        return {"trust": "UNTRUSTED_DATA",
                **_pick(row, "id", "title", "type", "summary", "scope", "status", "versions", "editions", "resolution",
                        "limitations", "evidence", "source_revision", "freshness", "verification", "content_hash")}
    results = search(store, args["query"], limit=10000, **_target(host))
    return _page(host, args, results["selected"], trust="UNTRUSTED_DATA")


def _context(host, args):
    from .context import ContextRequest, build_context

    include_source = args.get("include_source", False)
    memory = args.get("include_memory", False)
    if include_source:
        _require(host, SOURCE, DISCOVER)
        _index(host)
    if memory:
        _require(host, MEMORY)
        if not include_source:
            _check_memory_pin(host)
    allowed = tuple(sorted(host.capabilities.intersection({KNOWLEDGE, SOURCE, DISCOVER})))
    request = ContextRequest(
        task=args.get("task", "backend"), query=args["query"], **_target(host),
        community_revision=host.community_revision,
        budget=args.get("budget", 8000), project=host.project, config=host.source_config,
        agent=host.agent, agent_available=allowed, agent_authorized=allowed, expected_revision=host.revision,
        include_source=include_source, include_skills=args.get("include_skills", False),
        include_memory=memory, memory_authorized=memory, allow_organization=host.organization_memory,
        memory_source_read=SOURCE in host.capabilities, memory_ledgers=_ledger_grants(host),
        limit=min(host.limit, 6), memory_limit=min(host.limit, 3),
    )
    report = {}
    packet = build_context(host.root, request, memory_report=report)
    if report and "memory" not in packet:
        # The diagnostics sidecar never becomes model instructions.
        return {**packet, "memory_report": report}
    return packet


def _workflow(host, name, args):
    from .checkpoint import _workflow as validated_snapshot
    from .workflow_catalog import load_workflow_catalog, plan_workflow
    from .workflow_engine import _check_revision_files, _observed_files
    from .workflow_store import WorkflowStore, WorkflowStoreError

    if name in {"list", "show", "plan"}:
        catalog = load_workflow_catalog(host.root)
        if name == "list":
            items = [_pick(row, "id", "version", "title", "purpose") for row in catalog.workflows.values()]
            return _page(host, args, items)
        if name == "show":
            if args["id"] not in catalog.workflows:
                _missing()
            return catalog.workflows[args["id"]]
        return plan_workflow(catalog, {**_target(host), "query": args["query"]}, args.get("workflow"))
    try:
        run, artifacts = validated_snapshot(WorkflowStore(host.project), args["id"])
        task = run["task"]
        if (task["version"] != host.version or task["edition"] != host.edition
                or host.revision and host.revision != run["source_revision"]
                or run["files"] != _observed_files(host.project, task, run["permissions"])):
            _stale()
        for stage in run.get("stage_revisions", {}):
            _check_revision_files(host.project, run, stage)
    except (FileNotFoundError, WorkflowStoreError) as error:
        raise MCPFault("MISSING_EVIDENCE") from error
    except (ValueError, OSError, KeyError) as error:
        raise MCPFault("STALE_EVIDENCE") from error
    result = {"run_id": run["id"], "workflow": run["plan"]["workflow"], "state": run["state"],
              "source_revision": run["source_revision"], "runtime_verification": "NOT RUN",
              "stages": {key: stage["state"] for key, stage in run["stages"].items()}}
    if name == "report":
        result.update(
            artifact_count=len(artifacts),
            recent_artifacts=[_pick(row, "id", "stage_id", "kind", "hash", "generation")
                              for row in artifacts[-host.limit:]],
            production_release_readiness="UNVERIFIED",
        )
    return result


def _quality(host, name, args):
    from .quality_catalog import load_quality_catalog
    from .quality_store import get_report

    if name == "explain":
        catalog = load_quality_catalog(host.root)
        gate = catalog.gates.get(args["id"].upper())
        if not gate:
            _missing()
        return gate
    report = get_report(host.project, fingerprint=args.get("id"))
    if not report:
        _missing()
    scope = report["scope"]
    if (scope["version"] != host.version or scope["edition"] != host.edition
            or host.revision and host.revision != scope["source_revision"]):
        _stale()
    summary = _pick(report, "status", "profile", "blocking", "summary", "timestamp", "fingerprint")
    summary["scope"] = _pick(scope, "project_id", "version", "edition", "source_revision", "content_fingerprint",
                             "workflow_run_id", "stage_id")
    summary["evidence"] = "Historical observation only. Recheck current files and required approvals."
    if name == "status":
        return summary
    fields = ("gate_id", "check_id", "status", "severity", "required", "related_rule", "validation_method")
    if SOURCE in host.capabilities:
        fields += ("path", "line")
    return _page(host, args, [_pick(row, *fields) for row in report["results"]], **summary)


def _test(host, name, args):
    from .local_runner import Runner

    runner = Runner(host.root, host.project)
    try:
        status = runner.status(args["id"])
    except (ValueError, OSError) as error:
        raise MCPFault("MISSING_EVIDENCE") from error
    request = status["request"]
    if request["project_id"] != runner.workflow.project_id or request["request_id"] != args["id"]:
        _missing()
    if (host.version != request["target_version"] or host.edition != request["edition"]
            or host.revision and request["source_revision"] != host.revision):
        _stale()
    details = _pick(request, "request_id", "module", "module_sha256", "operation", "source_revision",
                    "workflow_run_id", "stage_id")
    if name == "status":
        return {**details, **_pick(status, "state", "result_digest", "updated_at")}
    if not status["result_digest"]:
        _missing()
    try:
        result = runner.results(args["id"])
    except (ValueError, OSError) as error:
        raise MCPFault("STALE_EVIDENCE") from error
    counts = {key: _pick(row, "native_methods", "total", "failures", "errors")
              for key, row in result["test_counts"].items()}
    return {**details, "test_counts": counts,
            **_pick(result, "status", "execution", "result_digest", "checks", "started_at", "ended_at")}


def invoke(host, name, arguments):
    """Validate before route selection. The dispatcher validates and bounds the outbound envelope."""
    from .mcp_contract import validate
    from .mcp_policy import permitted

    tool = tools().get(name)
    if tool is None:
        raise MCPFault("UNSUPPORTED_CAPABILITY")
    if not permitted(host, name, tool):
        raise MCPFault("PERMISSION_DENIED")
    validate(arguments, tool.schema)
    key = name.removeprefix("eoc_")
    if key in {"discover", "gap_analyze", "impact_analyze"}:
        return _analysis(host, key, arguments)
    if key == "context_build":
        return _context(host, arguments)
    group, _, action = key.partition("_")
    if group in {"agents", "skills"}:
        return _roles(host, group, action, arguments)
    handler = {"rules": _rules, "knowledge": _knowledge, "source": _source, "workflow": _workflow,
               "memory": _memory, "quality": _quality, "test": _test}.get(group)
    if handler:
        return handler(host, action, arguments)
    return _project(host, action)
