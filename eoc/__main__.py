"""Offline CLI for Everything Odoo Code."""

import argparse
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

from .distribution import resource_root
from .rules import CatalogError, load_catalog
from .selection import Criteria, select


def parser() -> argparse.ArgumentParser:
    from .agent_cli import add_agent_parsers
    from .checkpoint import add_checkpoint_parser
    from .context import add_context_parser
    from .developer_cli import register
    from .hooks_cli import add_hooks_parsers
    from .knowledge_cli import add_knowledge_parser
    from .mcp_cli import add_mcp_parser
    from .memory_cli import add_memory_parser
    from .quality_cli import add_quality_parser
    from .runner_cli import add_runner_parsers
    from .skill_cli import add_skill_parser
    from .source_cli import add_source_parsers
    from .workflow_cli import add_workflow_parsers

    command = argparse.ArgumentParser(prog="eoc", description=__doc__, epilog=(
        "Also available as python -m eoc. Use --json, --quiet or --verbose. "
        "Try eoc init --dry-run, eoc setup codex --help or eoc doctor --offline."))
    command.add_argument("--root", type=Path, default=resource_root(),
                         help="catalog checkout (defaults to this CLI's checkout)")
    groups = command.add_subparsers(dest="group", required=True)
    rules = groups.add_parser("rules", help="inspect and select offline coding rules")
    actions = rules.add_subparsers(dest="action", required=True)
    for name, help_text in (
        ("list", "list all registered rules"),
        ("search", "search rule metadata and content"),
        ("summary", "count rules by category and evidence"),
        ("select", "select applicable rule references"),
        ("export", "export complete rule documents as JSON"),
        ("validate", "check metadata, edition coverage, references and conflicts"),
    ):
        action = actions.add_parser(name, help=help_text)
        formats = ("json",) if name == "export" else ("text", "json")
        action.add_argument("--format", choices=formats, default=formats[0])
        if name == "search":
            action.add_argument("query", help="case-insensitive substring")
        if name != "validate":
            action.add_argument("--project", type=Path)
            action.add_argument("--version")
            action.add_argument("--edition")
        if name == "select":
            for layer in ("organization", "project"):
                for decision in ("require", "exclude"):
                    action.add_argument(f"--{layer}-{decision}", action="append", default=[])
            for option in ("task", "path", "extension", "category", "severity", "id"):
                action.add_argument(f"--{option}", action="append", default=[])
    add_knowledge_parser(groups)
    add_context_parser(groups)
    add_source_parsers(groups)
    add_skill_parser(groups)
    add_agent_parsers(groups)
    add_workflow_parsers(groups)
    add_hooks_parsers(groups)
    add_quality_parser(groups)
    add_runner_parsers(groups)
    add_memory_parser(groups)
    add_checkpoint_parser(groups)
    add_mcp_parser(groups)
    register(groups)
    return command


def emit(data: object, *, format: str, action: str) -> None:
    if format == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
        return
    if action == "validate":
        print(f"Validated {data['total']} rules with no errors.")
        return
    if action == "summary":
        print(f"Total rules: {data['total']}")
        for key in ("by_category", "by_evidence", "by_authority", "by_status"):
            print(f"{key.removeprefix('by_').capitalize()}:")
            for label, count in data[key].items():
                print(f"  {label}: {count}")
        return

    records = data["selected"] if action == "select" else data
    if not records:
        print("No matching rules.")
    for rule in records:
        reasons = f" | {', '.join(rule['reasons'])}" if action == "select" else ""
        print(f"{rule['id']} | {rule['path']} | {rule['title']} | {rule['evidence']}{reasons}")
    if action == "select":
        for scope in data["exceptions"]:
            state = "applied" if scope["applied"] else "recorded"
            print(
                f"Exception {state}: {scope['prefer']} over {scope['waive']} "
                f"({', '.join(scope['versions'])}; {', '.join(scope['editions'])}); "
                f"{scope['rationale']} (approved by {scope['approved_by']})"
            )


def run(args: argparse.Namespace):
    catalog = load_catalog(args.root)
    if args.action == "validate":
        return {"status": "PASS", "total": len(catalog.rules)}
    if args.version and args.action != "select":
        from dataclasses import replace

        from .target_selection import rules_for

        catalog = rules_for(catalog, args.version, args.edition, revision=getattr(args, "community_revision", None))
        catalog = replace(catalog, rules=tuple(rule for rule in catalog.rules if rule.applies(args.version, args.edition)))
    if args.action == "summary":
        return catalog.summary()
    if args.action == "select":
        def overrides(layer):
            return tuple({"id": key, "action": decision} for decision in ("require", "exclude")
                         for key in getattr(args, f"{layer}_{decision}"))

        criteria = Criteria(
            organization=overrides("organization"), project=overrides("project"),
            community_revision=getattr(args, "community_revision", None),
            version=args.version, edition=args.edition, tasks=tuple(args.task),
            paths=tuple(args.path), extensions=tuple(args.extension), categories=tuple(args.category),
            severities=tuple(args.severity), ids=tuple(args.id),
        )
        return select(catalog, criteria)
    if args.action == "export":
        return [rule.record(body=True) for rule in catalog.rules]
    if args.action == "search":
        query = args.query.strip().casefold()
        if not query:
            raise ValueError("search query must not be empty")
        return [
            rule.record() for rule in catalog.rules
            if query in rule.path.casefold()
            or query in rule.body.casefold()
            or query in json.dumps(rule.metadata, ensure_ascii=False).casefold()
        ]
    return [rule.record() for rule in catalog.rules]


def main(argv: list[str] | None = None) -> int:
    from .developer_cli import forward

    argv = list(sys.argv[1:] if argv is None else argv)
    forwarded = forward(argv)
    if forwarded is not None:
        return forwarded
    quiet = "--quiet" in argv and argv[:2] != ["mcp", "serve"]
    with redirect_stdout(io.StringIO() if quiet else sys.stdout):
        return _execute(argv)


def _execute(argv):
    from .developer_cli import MANAGEMENT, bind, manage

    if argv[:1] == ["scan"]:
        argv[:1] = ["source", "scan"]
    if argv[:1] == ["--version"]:
        argv[0] = "version"
    command = parser()
    args = command.parse_args([v for v in argv if v not in {"--json", "--quiet", "--verbose"}])
    args.verbose = "--verbose" in argv
    if "--json" in argv and hasattr(args, "format"):
        args.format = "json"
    try:
        if args.group in MANAGEMENT:
            return manage(args)
        bind(args, argv)
        if args.group == "mcp":
            from .mcp_cli import run_mcp

            return run_mcp(args)
        if args.group == "memory":
            from .memory_cli import run_memory_command

            return run_memory_command(args)
        if args.group == "checkpoint":
            from .checkpoint import run_checkpoint_command

            return run_checkpoint_command(args)
        if args.group in {"source", "discover", "gap"}:
            from .source_cli import run_source

            return run_source(args)
        if args.group == "knowledge":
            from .knowledge_cli import run_knowledge

            return run_knowledge(args)
        if args.group == "context":
            from .context import run_context

            return run_context(args)
        if args.group == "skills":
            from .skill_cli import run_skills

            return run_skills(args)
        if args.group in {"agents", "handoff", "task"}:
            from .agent_cli import run_agents, run_handoff, run_task

            handler = {"agents": run_agents, "handoff": run_handoff, "task": run_task}[args.group]
            return handler(args)
        if args.group in {"commands", "workflows"}:
            from .workflow_cli import run_workflow_cli

            return run_workflow_cli(args)
        if args.group == "hooks":
            from .hooks_cli import run_hooks_cli

            return run_hooks_cli(args)
        if args.group == "quality":
            from .quality_cli import run_quality_command

            return run_quality_command(args)
        if args.group == "runner":
            from .runner_cli import run_runner_cli

            return run_runner_cli(args)
        data = run(args)
    except CatalogError as error:
        if getattr(args, "format", None) == "json":
            print(json.dumps({"status": "FAIL", "errors": error.issues}, indent=2), file=sys.stderr)
        else:
            for issue in error.issues:
                print(f"error: {issue}", file=sys.stderr)
        return 1
    except (ValueError, RuntimeError, OSError, KeyError, TypeError) as error:
        if args.group in MANAGEMENT or "--json" in argv:
            from .mcp_contract import redact

            message = redact(str(error)) if isinstance(error, ValueError) else "Check the selected local project and permissions."
            print(json.dumps({"status": "FAIL", "message": message}), file=sys.stderr)
            return 2
        command.error(str(error))
    emit(data, format=args.format, action=args.action)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
