"""Command line entry points for Phase 7 hook and platform adapters."""

import json
import os
import sys
from dataclasses import asdict
from pathlib import Path


def _project(command):
    command.add_argument("--project", type=Path, default=Path.cwd())
    command.add_argument("--format", choices=("text", "json"), default="text")


def _scope(command):
    command.add_argument("--version")
    command.add_argument("--edition", choices=("community", "enterprise"))
    command.add_argument("--revision")


def add_hooks_parsers(groups):
    group = groups.add_parser("hooks", help="inspect and dispatch project validation hooks")
    actions = group.add_subparsers(dest="action", required=True)
    for name in ("list", "validate", "show", "run", "history", "install", "uninstall", "codex-config", "codex-event"):
        action = actions.add_parser(name)
        _project(action)
        if name in {"list", "validate", "show", "run"}:
            action.add_argument("--organization-hooks")
            action.add_argument("--project-hooks")
        if name == "show":
            action.add_argument("hook_id")
        if name in {"run", "codex-event"}:
            action.add_argument("event")
        if name in {"run", "codex-config", "codex-event"}:
            _scope(action)
        if name == "run":
            action.add_argument("--file", action="append")
            action.add_argument("--staged", action="store_true")
            action.add_argument("--profile", default="FAST")
            action.add_argument("--source-config")
            action.add_argument("--organization-config")
            action.add_argument("--project-config")
        if name in {"install", "uninstall"}:
            action.add_argument("--scope", choices=("project",), default="project")


def _handler_records(registry):
    return [asdict(hook) for hook in registry.hooks.values()]


def _cache_context(project, root, event, catalog, *, profile, explicit_config):
    from .change_detection import ChangeSet
    from .quality import _authority
    from .quality_scope import prepare_scope
    from .workflow_store import digest

    if (profile != "FAST" or explicit_config or catalog.profiles[profile]["tools"] or event.mode == "codex"
            or not any(path.endswith(".py") for row in event.files for path in (row.path, row.old_path or ""))
            or any(os.path.lexists(project / name) for name in ("eoc.discovery.yaml", "eoc.local.yaml"))):
        return ""
    changes = ChangeSet(event.project_id, event.files, "git-index" if event.staged else "hook",
                        digest([asdict(row) for row in event.files]))
    try:
        scope = prepare_scope(project, changes=changes, staged=event.staged, version=event.version,
                              edition=event.edition, revision=event.revision)
        return digest([scope.fingerprint, _authority(root), catalog.gates, catalog.profiles[profile]])
    except (OSError, ValueError):
        return ""


def _dispatch(args, *, native=None):
    from .change_detection import detect_changes
    from .hooks import dispatch, load_registry, make_event
    from .quality import quality_hook_handlers
    from .quality_catalog import BUILTINS, load_quality_catalog

    project = args.project.resolve(strict=True)
    registry = load_registry(args.root, project=project, organization=getattr(args, "organization_hooks", None),
                             extension=getattr(args, "project_hooks", None))
    profile = getattr(args, "profile", "FAST").upper()
    source_config = getattr(args, "source_config", None)
    organization_config = getattr(args, "organization_config", None)
    project_config = getattr(args, "project_config", None)
    catalog = load_quality_catalog(args.root, project=project, organization_config=organization_config,
                                   project_config=project_config)
    if profile not in catalog.profiles:
        raise ValueError(f"unknown quality profile: {profile}")
    profile_base = profile
    while profile_base not in BUILTINS:
        profile_base = catalog.profiles[profile_base]["extends"]
    staged = getattr(args, "staged", False)
    changes = None
    if not native and not getattr(args, "file", None):
        changes = detect_changes(project, staged=staged)
    event = make_event(project, native[0] if native else args.event, files=getattr(args, "file", None),
                       changes=changes, actor="codex-hook" if native else "operator", mode="codex" if native else "local",
                       version=args.version, edition=args.edition, revision=args.revision,
                       event_id=native[1] if native else None, staged=staged)
    handlers = quality_hook_handlers(project, catalog_root=args.root, profile=profile, source_config=source_config,
                                     organization_config=organization_config, project_config=project_config)
    context = _cache_context(project, args.root, event, catalog, profile=profile,
                             explicit_config=(source_config or organization_config or project_config))
    return dispatch(project, registry, event, handlers, profile=profile, profile_base=profile_base,
                    context_fingerprint=context)


def run_hooks_cli(args):
    action = args.action
    if action in {"install", "uninstall"}:
        from .git_hooks import manage_hooks
        result = manage_hooks(args.project, args.root, install=action == "install")
    elif action == "codex-config":
        from .codex_hooks import config
        result = config(args.root, args.project, version=args.version, edition=args.edition, revision=args.revision)
        args.format = "json"
    elif action == "codex-event":
        from .codex_hooks import parse_input
        try:
            _dispatch(args, native=parse_input(args.project, args.event, sys.stdin.buffer.read(65537)))
        except (OSError, ValueError, RuntimeError) as error:
            print(f"EOC advisory hook: {error}", file=sys.stderr)
        # Native Stop and lifecycle callbacks never grant authority or gate hosted turns.
        return 0
    elif action == "history":
        from .hooks import history
        result = {"events": history(args.project)}
    elif action == "run":
        result = _dispatch(args)
    else:
        from .hooks import load_registry
        records = _handler_records(load_registry(args.root, project=args.project,
                                                 organization=args.organization_hooks, extension=args.project_hooks))
        if action == "show":
            found = [record for record in records if record.get("id") == args.hook_id]
            if not found:
                raise ValueError("unknown hook ID")
            result = found[0]
        elif action == "validate":
            result = {"status": "PASS", "hooks": len(records)}
        else:
            result = {"hooks": records}

    if args.format == "json" or action in {"show", "history", "run"}:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, default=list))
    elif isinstance(result.get("hooks"), list):
        for hook in result["hooks"]:
            print(f"{hook['id']} | {hook.get('name', hook.get('description', ''))}")
    else:
        print(f"{result.get('status', 'PASS')} | {result.get('hooks', '')}")
    return {"FAIL": 1, "BLOCKED": 3, "NOT_RUN": 3}.get(result.get("status"), 0)
