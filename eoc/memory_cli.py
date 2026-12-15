"""Local memory operations. Only explicit operator commands change trust."""

import json
from pathlib import Path

from .memory_learning import add_collect_parser, run_collect_command
from .memory_portable import (
    export_bundle,
    import_bundle,
    promote,
    read_package,
    render_bundle,
)
from .memory_schema import SCOPES, STATES, TYPES
from .memory_search import search
from .memory_store import TRANSITIONS, MemoryStore
from .rules import EDITIONS, read_json

FILTERS = ("task", "stage", "module", "model", "field", "method", "error_signature",
           "source", "gate", "rule", "path", "skill")
QUEUES = ("list", "candidates", "stale", "conflicts")


def add_memory_parser(groups):
    group = groups.add_parser("memory", help="operate the private Phase 8 memory store")
    commands = group.add_subparsers(dest="action", required=True)
    add_collect_parser(commands)
    for name in dict.fromkeys(("init", *QUEUES, "search", "show", "add", *TRANSITIONS, "validate", "stats",
                               "forget", "export", "import", "audit", "refresh", "promote", "backup",
                               "restore", "rebuild")):
        cmd = commands.add_parser(name)
        cmd.add_argument("--project", type=Path, default=Path.cwd())
        cmd.add_argument("--format", choices=("json", "markdown") if name == "export" else ("json",), default="json")
        for key in ("agent", "task-id", "session-id", "revision"):
            cmd.add_argument("--" + key)
        cmd.add_argument("--source-config")
        if name in ("add", "forget", "export", "import", "audit", *TRANSITIONS):
            cmd.add_argument("--owner-agent", help="operator managing an agent-scoped record")
        if name in (*QUEUES, "search", "export"):
            cmd.add_argument("--scope", choices=SCOPES, default="project" if name == "export" else None)
        if name in (*QUEUES, "search", "export", "import"):
            cmd.add_argument("--version")
            cmd.add_argument("--edition", choices=EDITIONS)
        if name in (*QUEUES, "search"):
            cmd.add_argument("--type", choices=TYPES)
            cmd.add_argument("--limit", type=int, default=10 if name == "search" else 100)
        if name == "search":
            cmd.add_argument("--migration-from", help="select lessons for this exact source and --version target")
        if name == "list":
            cmd.add_argument("--status", choices=STATES)
        if name == "search":
            cmd.add_argument("query", nargs="?", default="")
            cmd.add_argument("--explain", action="store_true")
            for key in FILTERS:
                cmd.add_argument("--" + key.replace("_", "-"))
        if name in ("search", "export"):
            cmd.add_argument("--id", action="append", default=[])
        if name == "audit":
            cmd.add_argument("--id")
            cmd.add_argument("--history", action="store_true")
        if name in ("add", "import", "promote", "revalidate"):
            cmd.add_argument("--input", type=Path, required=name != "revalidate")
        if name == "import":
            cmd.add_argument("--dry-run", action="store_true")
            cmd.add_argument("--allow-transfer", action="store_true")
        if name in ("restore", "backup"):
            cmd.add_argument("label")
        if name in ("restore", "forget", "promote"):
            cmd.add_argument("--confirm", action="store_true")
        if name in ("forget", "promote", "show", *TRANSITIONS):
            cmd.add_argument("identifier", nargs="?" if name == "stale" else None)
        if name in TRANSITIONS or name in ("forget", "promote", "import"):
            cmd.add_argument("--actor", required=name not in ("stale", "import"))
        if name in TRANSITIONS:
            cmd.add_argument("--reason", required=name != "stale")
        if name == "supersede":
            cmd.add_argument("--replacement", required=True)


def _input(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("expected a bounded, regular input file")
    return path.read_text(encoding="utf-8")


def _queue(store, args):
    if not 1 <= args.limit <= 10000:
        raise ValueError("invalid result limit")
    rows = store.candidates((), scope=args.scope, status=getattr(args, "status", None),
                            kinds=[args.type] if args.type else None, explain=True)
    result = []
    for row in rows:
        if ((args.version and args.version not in row["versions"])
                or (args.edition and args.edition not in row["editions"])):
            continue
        if args.action == "candidates" and row["status"] not in ("CANDIDATE", "PENDING_REVIEW"):
            continue
        if args.action == "conflicts" and row["status"] != "CONFLICTED" and not row["conflict_reasons"]:
            continue
        if args.action == "stale" and row["status"] != "STALE" and row["freshness"] == "CURRENT":
            continue
        item = {key: row[key] for key in ("id", "title", "type", "scope", "status", "freshness", "eligible",
                                          "occurrences", "reasons", "evidence")}
        if args.action == "conflicts":
            item["related"] = store.related(row["id"])
        result.append(item)
    if args.action == "candidates":
        result.sort(key=lambda row: -row["occurrences"])
    return result[:args.limit]


def _execute(store, args):
    name = args.action
    if name == "init":
        return store.initialize()
    if name in QUEUES and not getattr(args, "identifier", None):
        return _queue(store, args)
    if name == "search":
        return search(store, args.query, version=args.version, edition=args.edition, agent=args.agent, ids=args.id,
                      explain=args.explain, scope=args.scope, memory_type=args.type, limit=args.limit,
                      migration_from=args.migration_from,
                      **{key: getattr(args, key) for key in FILTERS})
    if name == "add":
        return store.add(read_json(_input(args.input)))
    if name == "show":
        return {**store.get(args.identifier), "related": store.related(args.identifier)}
    if name in TRANSITIONS:
        evidence = read_json(_input(args.input)) if name == "revalidate" and args.input else None
        return store.transition(args.identifier, name, actor=args.actor, reason=args.reason, evidence=evidence,
                                replacement=getattr(args, "replacement", None))
    if name == "forget":
        return store.forget(args.identifier, actor=args.actor, confirm=args.confirm)
    if name == "promote":
        return promote(store, args.identifier, read_json(_input(args.input)), actor=args.actor, confirm=args.confirm)
    if name == "export":
        return export_bundle(store, args.id, scope=args.scope, version=args.version, edition=args.edition)
    if name == "import":
        return import_bundle(store, read_package(_input(args.input)), actor=args.actor or "operator",
                             version=args.version, edition=args.edition, allow_transfer=args.allow_transfer,
                             dry_run=args.dry_run)
    if name == "audit":
        return store.audit(args.id, history=args.history)
    if name == "backup":
        return store.backup(args.label)
    if name == "restore":
        return store.restore(args.label, confirm=args.confirm)
    return {"stats": store.stats, "validate": store.validate, "refresh": store.refresh, "rebuild": store.rebuild}[name]()


def run_memory_command(args):
    if args.action == "collect":
        return run_collect_command(args)
    if args.agent and (args.action not in ("search", "stats", *QUEUES, "show")
                       or (args.action == "stale" and args.identifier)):
        raise ValueError("agent mode is read-only")
    store = MemoryStore(args.project, root=args.root, agent=args.agent or getattr(args, "owner_agent", None), task_id=args.task_id,
                        session_id=args.session_id, revision=args.revision, source_config=args.source_config)
    result = _execute(store, args)
    if args.format == "markdown":
        print(render_bundle(result), end="")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
