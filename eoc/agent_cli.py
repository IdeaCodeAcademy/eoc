"""Offline role, handoff and task-status entry points."""

import json
from collections import Counter
from pathlib import Path

from .agent_capabilities import SCOPES, load_capability_policy
from .rules import EDITIONS, load_catalog, read_json


def _catalog_options(parser, *, project=True):
    if project:
        parser.add_argument("--project", type=Path, help="explicit authorized project root")
    parser.add_argument("--agent-config", help="agent extension manifest relative to --project")
    if project:
        parser.add_argument("--skill-config", help="skill extension manifest relative to --project")


def _operation_options(parser):
    parser.add_argument("--available", action="append", default=[], metavar="CAPABILITY")
    parser.add_argument("--authorize", action="append", default=[], metavar="CAPABILITY")
    parser.add_argument("--scope", choices=SCOPES, default=None)
    parser.add_argument("--capability-policy", help="restrictive capability policy relative to --project")


def _comparison_options(parser):
    parser.add_argument("--project-id", help="observed project identity")
    parser.add_argument("--expected-revision", help="observed source revision")
    parser.add_argument("--tree-fingerprint", help="observed working tree fingerprint")


def add_context_agent_options(parser):
    _catalog_options(parser, project=False)
    _operation_options(parser)
    _comparison_options(parser)
    parser.add_argument("--agent", help="explicit EOC agent ID, or auto for deterministic routing")
    parser.add_argument("--team", help="restrict agent routing to this team")
    parser.add_argument("--stage", help="task stage used by the agent router")
    parser.add_argument("--handoff", help="portable handoff data relative to the project")
    parser.add_argument("--objective", help="explicit objective to include in agent-aware context")
    parser.add_argument("--criterion", action="append", default=[], metavar="ID=DESCRIPTION")


def add_agent_parsers(groups):
    actors = groups.add_parser("agents", help="validate, route and plan offline Odoo roles")
    commands = actors.add_subparsers(dest="action", required=True)
    for action in ("list", "validate", "show", "search", "select", "capabilities", "skills", "plan", "coverage",
                   "export", "codex"):
        parser = commands.add_parser(action)
        _catalog_options(parser)
        formats = ("json",) if action == "export" else ("toml",) if action == "codex" else ("text", "json")
        parser.add_argument("--format", choices=formats, default=formats[0])
        if action in {"show", "capabilities", "skills", "codex"}:
            parser.add_argument("name")
        if action in {"search", "select", "plan"}:
            parser.add_argument("query", nargs="?" if action == "select" else None, default="")
        if action != "validate":
            parser.add_argument("--team")
            parser.add_argument("--version", default="20.0" if action in {"select", "plan"} else None)
            parser.add_argument("--edition", choices=EDITIONS, default="community" if action in {"select", "plan"} else None)
        if action in {"select", "plan"}:
            parser.add_argument("--agent")
            parser.add_argument("--task")
            parser.add_argument("--stage")
            parser.add_argument("--explain", action="store_true")
            parser.add_argument("--include-source", action="store_true")
            parser.add_argument("--config", help="explicit Phase 3 source config relative to --project")
            for option in ("file", "changed-file", "module", "model", "error", "skill"):
                parser.add_argument(f"--{option}", action="append", default=[])
        if action in {"select", "capabilities", "plan"}:
            _operation_options(parser)
        if action == "capabilities":
            parser.add_argument("--operation", help="validate a proposed operation without performing it")
        if action == "plan":
            parser.add_argument("--input", type=Path, help="authorized task facts for draft handoffs")

    handoff = groups.add_parser("handoff", help="create and inspect untrusted portable handoff data")
    operations = handoff.add_subparsers(dest="action", required=True)
    for action in ("create", "validate", "show"):
        parser = operations.add_parser(action)
        _catalog_options(parser)
        _comparison_options(parser)
        parser.add_argument("--format", choices=("json", "markdown"), default="markdown" if action == "show" else "json")
        if action == "create":
            parser.add_argument("--from", dest="sender", required=True)
            parser.add_argument("--to", dest="recipient", required=True)
            parser.add_argument("--input", type=Path, required=True)
        else:
            parser.add_argument("input", type=Path)
    task = groups.add_parser("task", help="validate an offline task transition")
    transition = task.add_subparsers(dest="action", required=True).add_parser("transition")
    transition.add_argument("previous")
    transition.add_argument("next")
    transition.add_argument("--input", type=Path)
    transition.add_argument("--format", choices=("json",), default="json")


def read_portable_file(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("portable input must be a regular file")
    try:
        with path.open("rb") as asset:
            data = asset.read(256 * 1024 + 1)
        if len(data) > 256 * 1024:
            raise ValueError("portable artifact exceeds 256 KiB")
        decoded = read_json(data.decode("utf-8"))
    except (UnicodeError, RecursionError) as error:
        raise ValueError("portable input must be UTF-8 JSON-compatible YAML") from error
    if not isinstance(decoded, dict):
        raise ValueError("portable artifact must be an object")  # noqa: TRY004
    return decoded


def references(root, catalog) -> dict:
    return {"rule_ids": {rule.id for rule in load_catalog(root).rules},
            "skill_ids": {value for skill in catalog.skills.skills.values() for value in (skill.name, skill.id)}}


def _emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def _load(args):
    from .agents import load_agent_registry

    return load_agent_registry(args.root, project=args.project, extension_config=args.agent_config,
                               skill_config=args.skill_config, validate_bodies=args.action == "validate" and args.group == "agents")


def request_from_cli(args, catalog):
    from .agents import AgentRequest
    from .context import ContextRequest, get_source_context
    from .skill_context import current_source_signals

    if args.config and not args.include_source:
        raise ValueError("--config requires --include-source")
    evidence = ()
    available, authorized = set(args.available), set(args.authorize)
    available.add("knowledge_read")
    authorized.add("knowledge_read")
    policies = load_capability_policy(args.project, args.capability_policy)
    # Check role-independent restrictions before opening project source evidence.
    if args.include_source:
        from .agent_capabilities import declared_state

        if (args.scope == "production" or any(declared_state(layer.get("source_read", True)) in {"DENIED", "UNAVAILABLE"}
                                               for layer in policies.values())):
            raise ValueError("the current scope or policy prohibits reading source evidence")
        if args.agent:
            meta = catalog.agent(args.agent).metadata
            if ("source_read" not in meta["allowed_operations"]
                    or "source_read" in meta["restricted_operations"]):
                raise ValueError("the requested role is restricted from source reads")
        source = get_source_context(args.root, ContextRequest(
            args.task or "discovery", args.query, args.version, args.edition, 8000,
            include_source=True, project=args.project, config=args.config,
        ))
        evidence, _ = current_source_signals(source)
        if source["scope"]["index_state"] == "CURRENT" and not source["scope"]["source_conflicts"]:
            available.update({"source_discovery", "source_read"})
            authorized.update({"source_discovery", "source_read"})
    return AgentRequest(query=args.query, agent=args.agent, team=args.team, task=args.task, stage=args.stage,
                        version=args.version, edition=args.edition, files=tuple(args.file), changed_files=tuple(args.changed_file),
                        modules=tuple(args.module), models=tuple(args.model), errors=tuple(args.error), skills=tuple(args.skill),
                        evidence=evidence, capabilities=tuple(sorted(available)), authorized_capabilities=tuple(sorted(authorized)),
                        organization_policy=policies.get("organization"), project_policy=policies.get("project"),
                        operation_scope=args.scope or "local")


def _scoped(agent, args):
    metadata = agent.metadata
    return ((args.team is None or args.team == metadata["team"])
            and (args.edition is None or args.edition in metadata["supported_editions"])
            and (args.version is None or args.version in metadata["supported_versions"] or "*" in metadata["supported_versions"]))


def _show_route(routing, explain):
    print(f"Primary: {routing['primary'] or 'unresolved'}")
    for key in ("supporting", "recommended_next", "required_skills", "optional_skills", "missing_capabilities", "missing_evidence"):
        if routing[key]:
            print(key.replace("_", " ").capitalize() + ": " + ", ".join(map(str, routing[key])))
    if routing["clarification"]:
        print(routing["clarification"])
    if explain:
        _emit({key: routing[key] for key in ("reasons", "confidence_basis", "excluded", "candidates")})
    print("Role execution: NOT RUN")


def _role(catalog, name):
    if name not in catalog.agents:
        raise ValueError("unknown agent ID")
    return catalog.agents[name]


def run_agents(args) -> int:
    from .agent_capabilities import check_operation, resolve_capabilities
    from .agent_plan import plan_roles
    from .agents import route_agents
    from .target_selection import agents_for

    catalog = agents_for(_load(args), getattr(args, "version", None), getattr(args, "edition", None),
                         revision=getattr(args, "community_revision", None))
    action = args.action
    status = 0
    if hasattr(args, "name") and not _role(catalog, args.name).applies(args.version, args.edition):
        raise ValueError("Incompatible target agent.")
    if action in {"show", "codex"}:
        actor = _role(catalog, args.name)
        if action == "codex":
            from .codex_agent import render_codex_agent

            print(render_codex_agent(actor, catalog.load_body(actor.id)), end="")
            return 0
        body = catalog.load_body(actor.id)
        if args.format == "text":
            print(body, end="\n" if not body.endswith("\n") else "")
            return 0
        data = {**actor.record(), "body": body, "execution": "NOT RUN"}
    elif action == "skills":
        actor = _role(catalog, args.name)
        data = {"agent": actor.id, "required": actor.metadata["required_skills"], "optional": actor.metadata["optional_skills"]}
    elif action == "capabilities":
        actor = _role(catalog, args.name)
        policies = load_capability_policy(args.project, args.capability_policy)
        options = dict(available=args.available, authorized=args.authorize, scope=args.scope or "local", **policies)
        if args.operation:
            data = check_operation(actor, args.operation, **options)
            status = 4 if data["status"] == "REJECTED" else 0
        else:
            data = {"agent": actor.id, "capabilities": resolve_capabilities(actor, **options), "execution": "NOT RUN"}
    elif action in {"select", "plan"}:
        request = request_from_cli(args, catalog)
        routing = route_agents(catalog, request)
        if action == "select":
            if args.format == "text":
                _show_route(routing, args.explain)
                return 0
            data = {**routing, "execution": "NOT RUN"}
        else:
            data = plan_roles(catalog, request, routing)
            if args.input and data["handoffs"]:
                from .handoff import create_handoff

                payload = read_portable_file(args.input)
                refs = references(args.root, catalog)
                for link in data["handoffs"]:
                    if link["status"] != "PLANNED":
                        continue
                    facts = {key: payload[key] for key in ("task_id", "project_id", "source_revision",
                                                          "tree_fingerprint", "objective", "requirements",
                                                          "completion_scope") if key in payload}
                    facts["status"] = "NEW"
                    link["draft"] = create_handoff(catalog, link["from_agent"], link["to_agent"], facts, **refs)
            if args.explain:
                data["routing"] = routing
            if args.format == "text":
                print(f"{data['status']} | execution: NOT RUN")
                for step in data["stages"]:
                    print(f"{step['id']} | {step['agent']} | {step['output_artifact']}")
                if data.get("clarification"):
                    print(data["clarification"])
                return 0
    elif action == "validate":
        data = {"status": "PASS", "total": len(catalog.agents)}
        if args.format == "text":
            print(f"Validated {data['total']} registered agents with no errors.")
            return 0
    else:
        actors = sorted((actor for actor in catalog.agents.values() if _scoped(actor, args)), key=lambda actor: actor.id)
        if action == "search":
            query = args.query.strip().casefold()
            if not query:
                raise ValueError("search requires a nonempty query")
            actors = [actor for actor in actors if query in json.dumps(actor.metadata, ensure_ascii=False).casefold()]
        if action == "coverage":
            data = {"total": len(actors), "by_team": dict(Counter(actor.metadata["team"] for actor in actors)),
                    "by_edition": dict(Counter(edition for actor in actors for edition in actor.metadata["supported_editions"]))}
        elif action == "export":
            data = {"schema_version": 1, "agents": [actor.record() for actor in actors]}
        else:
            data = [{key: actor.metadata[key] for key in ("id", "name", "team", "description")} for actor in actors]
            if args.format == "text":
                for row in data:
                    print(f"{row['id']} | {row['team']} | {row['description']}")
                return 0
    _emit(data)
    return status


def run_handoff(args) -> int:
    from .handoff import create_handoff, render_handoff, validate_handoff

    catalog = _load(args)
    refs = references(args.root, catalog)
    comparison = {"project_id": args.project_id, "source_revision": args.expected_revision,
                  "tree_fingerprint": args.tree_fingerprint}
    document = read_portable_file(args.input)
    if args.action == "create":
        document = create_handoff(catalog, args.sender, args.recipient, document, **refs)
    result = validate_handoff(catalog, document, **refs, **comparison)
    if not result["valid"] or args.action == "validate":
        _emit(result)
        return 0 if result["valid"] else 1
    print(render_handoff(document, format=args.format).rstrip())
    return 0


def run_task(args) -> int:
    from .task_status import validate_transition

    payload = read_portable_file(args.input) if args.input else None
    result = validate_transition(args.previous, args.next, payload)
    _emit(result)
    return 0 if result["status"] == "PASS" else 1
