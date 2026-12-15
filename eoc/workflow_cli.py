"""Commands for local requirements, workflow state, and stage handoffs."""

import json
from pathlib import Path

from .agent_cli import read_portable_file
from .workflow_adapters import codex_preflight
from .workflow_catalog import load_workflow_catalog, plan_workflow
from .workflow_engine import (
    amend_workflow,
    control_workflow,
    decide_approval,
    export_stage_package,
    import_stage_result,
    normalize_task,
    resume_workflow,
    start_workflow,
    workflow_mode,
    workflow_report,
)
from .workflow_store import WorkflowStore, redact

EXIT = {"WAITING_APPROVAL": 10, "WAITING_INPUT": 10, "PAUSED": 10, "RETRY_PENDING": 10, "RUNNING": 10,
        "CHANGES_REQUESTED": 10, "BLOCKED": 11, "FAILED": 12, "REJECTED": 13, "CANCELLED": 13}


def _project(parser):
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="existing authorized project root")
    parser.add_argument("--workflow-config", help="project-relative workflow extension registration")
    parser.add_argument("--agent-config", help="project-relative agent extension registration")
    parser.add_argument("--skill-config", help="project-relative skill extension registration")
    parser.add_argument("--format", choices=("json", "markdown", "text"), default="json")


def _inputs(parser):
    parser.add_argument("--input", type=Path, help="portable task JSON or JSON-compatible YAML")
    parser.add_argument("--agent", help="explicit Phase 5 routing role")
    parser.add_argument("--budget", type=int)
    parser.add_argument("--profile", choices=("minimal", "balanced", "comprehensive"))
    parser.add_argument("--source-config", "--config", dest="source_config", help="explicit project-relative Phase 3 config")
    parser.add_argument("--explain", action="store_true")


def _execution(parser):
    parser.add_argument("--mode", default="supervised")
    parser.add_argument("--dry-run", action="store_true", help="simulate a task explicitly marked synthetic")
    parser.add_argument("--adapter", choices=("local", "manual", "codex", "synthetic"))
    parser.add_argument("--available", action="append", default=[])
    parser.add_argument("--authorize", action="append", default=[])
    parser.add_argument("--scope", choices=("local", "disposable", "production"), default="local")
    parser.add_argument("--capability-policy", help="project-relative restrictive capability policy")
    parser.add_argument("--idempotency-key")
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--quality-profile", help="required quality profile for a scoped stage")
    parser.add_argument("--quality-module", help="addon checked by the workflow quality profile")
    parser.add_argument("--quality-stage", help="stage protected by required quality checks")
    parser.add_argument("--quality-rework-target", help="implementation stage eligible for bounded rework")
    parser.add_argument("--quality-organization-config", help="project-relative organization profile extension")
    parser.add_argument("--quality-project-config", help="project-relative project profile extension")


def add_workflow_parsers(groups):
    commands = groups.add_parser("commands", help="canonical EOC command catalog and aliases")
    catalog = commands.add_subparsers(dest="action", required=True)
    for action in ("list", "validate", "show", "guide", "invoke"):
        parser = catalog.add_parser(action)
        _project(parser)
        if action in {"show", "guide", "invoke"}:
            parser.add_argument("name")
        if action == "guide":
            parser.add_argument("--host", choices=("chatgpt", "codex"), default="chatgpt")
        if action == "invoke":
            parser.add_argument("query", nargs="?")
            parser.add_argument("--run-id")
            parser.add_argument("--workflow")
            parser.add_argument("--stage")
            parser.add_argument("--reason", default="")
            parser.add_argument("--actor", default="operator")
            parser.add_argument("--expires-at")
            _inputs(parser)
            _execution(parser)
    workflows = groups.add_parser("workflows", help="local persistent workflow orchestration")
    actions = workflows.add_subparsers(dest="action", required=True)
    for action in ("list", "validate", "show", "plan", "run", "status", "stages", "approve", "reject", "request-changes",
                   "expire", "revoke", "supersede", "resume", "pause", "cancel", "retry", "history", "artifacts", "report",
                   "export", "export-stage", "import-stage", "quality-evidence", "codex-preflight"):
        parser = actions.add_parser(action)
        _project(parser)
        if action == "show":
            parser.add_argument("name")
        if action in {"plan", "run"}:
            parser.add_argument("query" if action == "plan" else "name", nargs="?")
            parser.add_argument("--workflow", help="explicit workflow ID")
            _inputs(parser)
        if action == "run":
            _execution(parser)
            parser.add_argument("--actor", default="operator")
        if action in {"status", "stages", "approve", "reject", "request-changes", "expire", "revoke", "supersede", "resume",
                      "pause", "cancel", "retry", "history", "artifacts", "report", "export", "export-stage", "import-stage"}:
            parser.add_argument("run_id")
        if action in {"approve", "reject", "request-changes", "expire", "revoke", "supersede", "pause", "cancel", "retry", "resume", "import-stage"}:
            parser.add_argument("--actor", default="operator")
        if action in {"approve", "reject", "request-changes", "expire", "revoke", "supersede", "export-stage", "import-stage", "retry", "history", "artifacts"}:
            parser.add_argument("--stage", required=action in {"approve", "reject", "request-changes", "expire", "revoke", "supersede", "export-stage", "import-stage"})
        if action in {"approve", "reject", "request-changes", "expire", "revoke", "supersede", "pause", "cancel", "retry"}:
            parser.add_argument("--reason", default="")
        if action == "approve":
            parser.add_argument("--expires-at", help="ISO 8601 UTC expiry")
            parser.add_argument("--artifact-sha256", help="exact design artifact SHA-256 for this approval")
        if action == "resume":
            _inputs(parser)
            parser.add_argument("--steps", type=int, default=100)
        if action == "import-stage":
            parser.add_argument("--input", type=Path, required=True)
        if action == "quality-evidence":
            parser.add_argument("run_id")
            parser.add_argument("--stage", required=True)
            parser.add_argument("--request", required=True)
            parser.add_argument("--actor", default="operator")
        if action == "export":
            parser.add_argument("--include-content", action="store_true", help="include redacted structured local artifacts")


def _load(args):
    return load_workflow_catalog(args.root, project=args.project, extension_config=args.workflow_config,
                                 agent_config=args.agent_config, skill_config=args.skill_config)


def _task(args, *, expected=None):
    value = read_portable_file(args.input) if args.input else dict(expected or {})
    for key, target in getattr(args, "project_target", {}).items():
        if value.setdefault(key, target) != target:
            raise ValueError("Workflow target conflicts with the initialized project.")
    if getattr(args, "query", None):
        if args.input:
            raise ValueError("provide either a query or a task input file")
        value["objective"] = args.query
    if args.agent:
        value["agent"] = args.agent
    # Extension links and absolute-root source authorization are operator flags, not ticket facts.
    for key in ("workflow_config", "agent_config", "skill_config"):
        selected = getattr(args, key)
        if selected is None and expected:
            selected = expected.get(key)
        value.pop(key, None)
        if selected:
            value[key] = selected
    return normalize_task(value, source_config=args.source_config or (expected or {}).get("source_config"),
                          budget=args.budget, profile=args.profile)


def _emit(data, format):
    packed = json.dumps(redact(data), ensure_ascii=False, sort_keys=True, indent=2)
    if format == "markdown":
        # Four-backtick fences preserve embedded context without leaving the data boundary.
        width = 4
        while "`" * width in packed:
            width += 1
        fence = "`" * width
        print(f"# EOC local workflow\n\n{fence}json\n{packed}\n{fence}")
    elif format == "text" and isinstance(data, dict) and ("state" in data or "status" in data):
        print(f"{data.get('state') or data.get('status')} | {data.get('run_id') or data.get('workflow', 'EOC')}")
        for name, entry in data.get("stages", {}).items() if isinstance(data.get("stages"), dict) else ():
            print(f"  {name}: {entry['state']}")
    else:
        print(packed)


def _command_task(args, conditions=None):
    task = _task(args)
    if conditions:
        if not isinstance(task.get("conditions", {}), dict):
            raise ValueError("workflow conditions must be an object")
        task["conditions"] = {**task.get("conditions", {}), **conditions}
    return task


def _run(args, catalog, store, workflow=None, command=None, conditions=None):
    task = _command_task(args, conditions)
    mode = workflow_mode("dry-run" if args.dry_run else args.mode)
    permissions = {"scope": args.scope, "available": args.available, "authorized": args.authorize,
                   "policy": args.capability_policy, "adapter": args.adapter}
    if any((args.quality_profile, args.quality_module, args.quality_stage, args.quality_rework_target,
            args.quality_organization_config, args.quality_project_config)):
        if not all((args.quality_profile, args.quality_module, args.quality_stage)):
            raise ValueError("provide --quality-profile, --quality-module, and --quality-stage together")
        permissions["quality"] = {
            "profile": args.quality_profile.upper(), "module": args.quality_module, "stage": args.quality_stage,
            "rework_target": args.quality_rework_target,
            "organization_config": args.quality_organization_config, "project_config": args.quality_project_config,
        }
    run, fresh = start_workflow(catalog, store, task, workflow=workflow, command=command, mode=mode,
                                permissions=permissions, actor=args.actor, idempotency_key=args.idempotency_key)
    if fresh and mode != "PLAN":
        run = resume_workflow(args.root, store, catalog, run["id"], actor=args.actor, steps=args.steps)
    return {**workflow_report(store, run["id"]), "duplicate_request": not fresh,
            **({"plan": run["plan"]} if args.explain or mode == "PLAN" else {})}


def _run_command(args):
    from .agent_capabilities import CAPABILITIES

    catalog = _load(args)
    if args.action == "validate":
        return {"status": "PASS", "commands": len(catalog.commands)}, False
    if args.action == "list":
        return [{"id": name, "description": row["description"], "action": row["action"]}
                for name, row in catalog.commands.items()], False
    if args.name not in catalog.commands:
        raise ValueError("unknown EOC command")
    command = catalog.commands[args.name]
    if args.action == "show":
        return command, False
    if args.action == "guide":
        return {
            "command": args.name, "surface": args.host, "purpose": command["description"],
            "usage": f"python -m eoc commands invoke {args.name} --project PROJECT",
            "input_schema": command["input_schema"], "output_schema": command["output_schema"],
            "approval_requirements": command["approval_requirements"],
            "instructions": (
                "Use supplied EOC context, required evidence and capability results. Preserve the project's engineering rules. "
                "An agent may propose outputs for review and must leave approvals to the local operator. "
                "Report actual, proposed and simulated work separately."
            ),
            "required_evidence": command["required_evidence"], "examples": command["examples"],
            "native_registration": "NOT RUN",
        }, False
    action = command["action"]
    selected = args.workflow or command["workflow"]
    conditions = command.get("planning_conditions")
    if action == "plan":
        return plan_workflow(catalog, _command_task(args, conditions), selected), False
    store = WorkflowStore(args.project)
    if action == "run":
        if (set(args.available) | set(args.authorize)) - set(CAPABILITIES):
            raise ValueError("unknown capability in operator flags")
        return _run(args, catalog, store, selected, args.name, conditions), True
    if not args.run_id:
        raise ValueError("this command requires --run-id")
    args.action = action
    return _for_run(args, store), action in {"approve", "reject", "resume", "cancel"}


def _for_run(args, store):
    action, id_ = args.action, args.run_id
    if getattr(args, "project_target", None):
        task = store.snapshot(id_)["task"]
        if any(task.get(k) != v for k, v in args.project_target.items()):
            raise ValueError("Stored workflow belongs to a different project target.")
    if action in {"status", "report"}:
        return workflow_report(store, id_)
    if action == "stages":
        run = store.snapshot(id_)
        return {"run_id": id_, "state": run["state"], "definitions": run["plan"]["stages"], "stages": run["stages"]}
    if action == "history":
        return {"run_id": id_, "events": store.history(id_, args.stage), "attempts": store.attempts(id_, args.stage),
                "approvals": store.approvals(id_, args.stage)}
    if action == "artifacts":
        return {"run_id": id_, "artifacts": [{key: value for key, value in row.items() if key != "content"}
                                               for row in store.artifacts(id_, args.stage)]}
    if action == "export":
        report = workflow_report(store, id_)
        report.update(history=store.history(id_), approvals=store.approvals(id_), attempts=store.attempts(id_))
        if args.include_content:
            report["artifacts"] = store.artifacts(id_)
        return report
    if action == "export-stage":
        return export_stage_package(store, id_, args.stage)
    if action == "quality-evidence":
        from .phase7_workflow import bind_runner_evidence

        artifact = bind_runner_evidence(store, id_, args.stage, args.request, actor=args.actor)
        return {"status": "PASS", "run_id": id_, "stage_id": args.stage, "artifact": artifact}
    if action == "import-stage":
        import_stage_result(store, id_, args.stage, read_portable_file(args.input), actor=args.actor)
    if action in {"approve", "reject", "request-changes", "expire", "revoke", "supersede"}:
        if not args.stage:
            raise ValueError("provide --stage for the approval decision")
        decide_approval(store, id_, args.stage, action, actor=args.actor, reason=args.reason,
                        expires_at=getattr(args, "expires_at", None), artifact_sha256=getattr(args, "artifact_sha256", None))
    if action in {"pause", "cancel", "retry"}:
        control_workflow(store, id_, action, actor=args.actor, reason=args.reason, stage=getattr(args, "stage", None))
    if action == "resume":
        current = store.snapshot(id_)
        for key in ("workflow_config", "agent_config", "skill_config"):
            if getattr(args, key) is None:
                setattr(args, key, current["task"].get(key))
        catalog = _load(args)
        if any((args.input, args.budget is not None, args.profile, args.source_config, args.agent)):
            amend_workflow(store, catalog, id_, _task(args, expected=current["task"]), actor=args.actor)
        resume_workflow(args.root, store, catalog, id_, actor=args.actor, steps=args.steps)
    return workflow_report(store, id_)


def run_workflow_cli(args):
    if args.group == "commands":
        data, result_exit = _run_command(args)
    elif args.action == "codex-preflight":
        data, result_exit = codex_preflight(), False
    elif args.action in {"list", "show", "validate", "plan", "run"}:
        catalog = _load(args)
        result_exit = False
        if args.action == "list":
            data = [{"id": name, "version": row["version"], "purpose": row["purpose"]} for name, row in catalog.workflows.items()]
        elif args.action == "show":
            if args.name not in catalog.workflows:
                raise ValueError("unknown workflow definition")
            data = catalog.workflows[args.name]
        elif args.action == "validate":
            data = {"status": "PASS", "workflows": len(catalog.workflows)}
        elif args.action == "plan":
            data = plan_workflow(catalog, _task(args), args.workflow)
        else:
            from .agent_capabilities import CAPABILITIES

            if (set(args.available) | set(args.authorize)) - set(CAPABILITIES):
                raise ValueError("unknown capability in operator flags")
            data = _run(args, catalog, WorkflowStore(args.project), args.workflow or args.name)
            result_exit = True
    else:
        data = _for_run(args, WorkflowStore(args.project))
        result_exit = args.action in {"approve", "reject", "request-changes", "expire", "revoke", "supersede", "resume", "pause", "cancel", "retry", "import-stage"}
    _emit(data, args.format)
    return EXIT.get(data.get("state"), 0) if result_exit else 0
