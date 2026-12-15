"""Local comparison and migration assessment CLI."""

import json
import os
from pathlib import Path

ACTIONS = {
    "init": "create a new reviewable migration.yaml in the JSON subset of YAML",
    "validate": "validate both endpoints and report missing coverage without creating indexes",
    "snapshot": "inspect or create private, immutable declaration snapshots",
    "inventory": "list observed modules, identities and precedence",
    "dependencies": "inspect dependencies, cycles, reverse impact and Mermaid graph",
    "analyze": "produce a deterministic static assessment with evidence",
    "replacements": "review module and feature candidates without retiring addons",
    "risks": "explain risk factors separately from confidence",
    "estimate": "calculate a conditional effort range with declared assumptions",
    "plan": "prepare ordered review packages and regression checks",
    "paths": "compare proposed paths without upgrading a database",
    "report": "render a local management or technical report",
}


def _arguments(sub):
    sub.add_argument("--project", type=Path, default=Path.cwd(), help="isolated project root")
    sub.add_argument("--config", help="relative migration config (default migration.yaml)")
    sub.add_argument("--from", dest="source_version", help="source series, e.g. 16.0")
    sub.add_argument("--to", dest="target_version", help="target series, e.g. 20.0")
    for flag, side in (("from", "source"), ("to", "target")):
        sub.add_argument(f"--{flag}-edition", dest=side + "_edition", choices=("community", "enterprise"))
    sub.add_argument("--output", help="new project-relative output file (default stdout)")


def register(groups):
    compare = groups.add_parser("compare", help="compare local snapshots or pinned offline Community samples")
    compare.add_argument("kind", nargs="?", choices=("module", "model", "field", "method", "xml", "security", "frontend"))
    compare.add_argument("symbol", nargs="?", help="module, model or declaration name")
    compare.add_argument("member", nargs="?", help="field or method on the named model")
    compare.add_argument("--module", help="restrict declarations to one addon")
    _arguments(compare)
    migration = groups.add_parser("migration", help="assess a migration without touching databases or upstream files")
    actions = migration.add_subparsers(dest="action", required=True)
    for action, help_text in ACTIONS.items():
        sub = actions.add_parser(action, help=help_text, description=help_text)
        _arguments(sub)
        if action == "snapshot":
            sub.add_argument("operation", choices=("create", "status", "refresh", "export", "compare"))
            sub.add_argument("--side", choices=("source", "target"), required=True)
            sub.add_argument("--id", help="saved snapshot ID")
            sub.add_argument("--other-id", help="second saved snapshot ID for comparison")
        if action in {"analyze", "report"}:
            sub.add_argument("--include-memory", action="store_true", help="include approved project lesson IDs only")
        if action == "report":
            sub.add_argument("--audience", choices=("technical", "management"), default="technical")
            sub.add_argument("--format", choices=("html", "json", "csv", "markdown"), default="json")


def _configuration(root, args):
    from .migration_snapshot import (
        DEFAULT_CONFIG,
        SIDES,
        read_config,
        require,
        validate,
    )

    filename = args.config or DEFAULT_CONFIG
    init = getattr(args, "action", None) == "init"
    if not init and (args.config or (root / filename).exists() or (root / filename).is_symlink()):
        config = read_config(root, filename)
        for side in SIDES:
            for key in ("version", "edition"):
                arg = getattr(args, side + "_" + key)
                require(not arg or arg == config[side][key], f"Conflicting {side} {key}. Review the migration config.")
        return config
    require(init or (args.source_version and args.target_version), "Specify both --from and --to or a migration config.")
    config = {"name": "migration-review", "behavior": {"read_only": True, "include_tests": True, "include_oca": True}}
    for side, default in zip(SIDES, ("16.0", "20.0"), strict=True):
        endpoint = {"version": getattr(args, side + "_version") or default,
                    "edition": getattr(args, side + "_edition") or "community"}
        if init:
            endpoint["core_path"] = side + "/odoo"
            if endpoint["edition"] == "enterprise":
                endpoint["enterprise_path"] = side + "/enterprise"
        else:
            endpoint["reference"] = True
        config[side] = endpoint
    if init:
        config["custom_addons"] = ["custom-addons"]
    return validate(root, config)


def _snapshot(root, config, args):
    from .migration import compare_report
    from .migration_snapshot import capture, load_snapshot, require, summary

    side = args.side
    op = args.operation
    require(not args.other_id or op == "compare", "Only compare accepts --other-id.")
    require(not args.id or op in {"compare", "export", "status"}, "Unexpected snapshot ID.")
    if op == "compare":
        return compare_report(load_snapshot(root, config, side, args.id),
                              load_snapshot(root, config, side, args.other_id))
    if args.id:
        saved = load_snapshot(root, config, side, args.id)
        if op == "export":
            return saved
    try:
        current = capture(root, config, side, write=op in ("create", "refresh"), refresh=op == "refresh")
    except ValueError as exc:
        if op != "status":
            raise
        return {"status": "STALE_OR_UNAVAILABLE", "reason": str(exc)}
    if op == "export":
        return current
    return {"status": "CURRENT" if not args.id or current["id"] == args.id else "STALE", **summary(current)}


def _result(root, config, args):
    from .migration import analyze, compare_report
    from .migration_snapshot import (
        DEFAULT_CONFIG,
        SIDES,
        capture,
        initialize,
        inspect_endpoint,
        require,
        summary,
    )

    if args.group == "compare":
        two = args.kind in ("field", "method")
        require(bool(args.member) == two and (not two or args.symbol), "Specify MODEL and MEMBER for a field or method.")
        left, right = (capture(root, config, side) for side in SIDES)
        return compare_report(left, right, kind=args.kind, module=args.module,
                              model=args.symbol if two else None, name=args.member if two else args.symbol)
    action = args.action
    if action == "init":
        require(not args.output, "Use --config to name the new file.")
        return initialize(root, args.config or DEFAULT_CONFIG, config)
    if action == "snapshot":
        return _snapshot(root, config, args)
    if action == "validate":
        endpoints = {side: inspect_endpoint(root, config, side) for side in SIDES}
        partial = any(not entry["coverage"]["complete"] for entry in endpoints.values())
        return {"status": "PARTIAL" if partial else "VALID", "configuration": "VALID", **endpoints}
    if action == "inventory":
        return {side: summary(capture(root, config, side)) for side in SIDES}
    data = analyze(root, config, memory=getattr(args, "include_memory", False))
    if action in ("report", "analyze"):
        return data
    keys = ["name", "status", "source", "target", "runtime", "synthetic", action]
    keys.extend({"plan": ["regression", "handoffs"], "replacements": ["edition"], "paths": ["vendor"],
                 "risks": ["risk_distribution"]}.get(action, []))
    return {k: data[k] for k in keys}


def run(args):
    from .migration_report import render, safe
    from .migration_snapshot import _relative, _sources, require
    from .platform_support import NOFOLLOW

    root = args.project.resolve(strict=True)
    require(root.is_dir(), "Expected a project directory.")
    config = _configuration(root, args)
    if args.output:
        path = _relative(root, args.output)
        for side in ("source", "target"):
            require(all(not path.is_relative_to(src.path) for src in _sources(root, config, side)[0]),
                    "Save reports outside upstream source directories.")
        require(not path.exists(), "Output already exists.")
    result = _result(root, config, args)
    if getattr(args, "action", None) == "report":
        text = render(result, args.format, args.audience)
    else:
        text = json.dumps(safe(result), sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2 if args.verbose else None)
    if args.output:
        fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL | NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
        print(json.dumps({"output": args.output, "status": result.get("status", "EXPORTED")}, sort_keys=True))
    else:
        print(text)
    return 3 if result.get("status") in {"STALE", "STALE_OR_UNAVAILABLE"} else 0
