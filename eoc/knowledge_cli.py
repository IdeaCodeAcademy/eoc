"""Commands for the offline knowledge catalog and its derived search index."""

import argparse
import json
from pathlib import Path

from .knowledge import load_knowledge
from .knowledge_index import build_index, matches_filters, search
from .target_selection import knowledge_for

_VERIFICATION = ("VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED", "DEPRECATED", "NOT_APPLICABLE")
_FRESHNESS = ("CURRENT", "STALE", "UNKNOWN")


def _limit(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("limit must not be negative")
    return number


def _add_scope(action: argparse.ArgumentParser) -> None:
    action.add_argument("--project", type=Path, help="use the selected project's target and cache")
    action.add_argument("--version", help="target Odoo series, for example 20.0")
    action.add_argument("--edition", choices=("community", "enterprise"))
    action.add_argument("--source-revision", action="append", metavar="KEY=REV", default=[],
                        help="observe a source revision without changing canonical evidence")


def add_knowledge_parser(groups) -> None:
    command = groups.add_parser("knowledge", help="inspect and search the offline knowledge catalog")
    actions = command.add_subparsers(dest="action", required=True)
    for name, description in (
        ("list", "list knowledge records"), ("validate", "verify the canonical catalog"),
        ("build", "synchronize the local index"), ("search", "search terms and technical identifiers"),
        ("show", "show one canonical knowledge document"), ("related", "show direct incoming and outgoing relationships"),
        ("coverage", "show the topic coverage matrix"), ("stale", "list knowledge with changed source revisions"),
        ("export", "export knowledge including document text"),
    ):
        action = actions.add_parser(name, help=description)
        formats = ("json",) if name == "export" else ("text", "json")
        action.add_argument("--format", choices=formats, default=formats[0])
        if name in {"list", "search", "show", "stale", "export", "related", "coverage", "build"}:
            _add_scope(action)
        if name in {"list", "search", "stale", "export"}:
            for option in ("category", "module", "model"):
                action.add_argument(f"--{option}")
            action.add_argument("--verified-only", action="store_true")
            action.add_argument("--verification", type=str.upper, choices=_VERIFICATION)
            action.add_argument("--limit", type=_limit, default=10 if name == "search" else None)
        if name in {"list", "search", "export"}:
            action.add_argument("--freshness", type=str.upper, choices=_FRESHNESS)
        if name == "search":
            action.add_argument("query", help="words, a phrase, or an exact technical identifier")
        if name in {"show", "related"}:
            action.add_argument("id", help="EOC knowledge identifier")
        if name == "build":
            action.add_argument("--rebuild", action="store_true", help="reprocess all documents")
        if name in {"search", "build"}:
            action.add_argument("--fallback", action="store_true", help="use the deterministic no-FTS search path")


def _revision_overrides(catalog, values: list[str]) -> dict[str, str]:
    result = {}
    for value in values:
        key, separator, revision = value.partition("=")
        if not separator or not key or not revision or key in result:
            raise ValueError("--source-revision requires unique KEY=REV entries")
        result[key] = revision
    catalog.validate_overrides(result)
    return result


def _record(catalog, document, args, overrides: dict, *, body: bool = False) -> dict:
    return {
        **document.record(body=body),
        "verification_status": catalog.verification(document, args.version, args.edition),
        "freshness": catalog.freshness(document, overrides),
    }


def _records(catalog, args, overrides: dict) -> list[dict]:
    freshness = "STALE" if args.action == "stale" else args.freshness
    results = []
    for document in catalog.documents:
        if not document.applies(args.version, args.edition) or not matches_filters(
            document.metadata, category=args.category, module=args.module, model=args.model,
        ):
            continue
        record = _record(catalog, document, args, overrides, body=args.action == "export")
        scoped = record["verification_status"]
        if (args.verified_only and scoped != "VERIFIED") or (args.verification and scoped != args.verification):
            continue
        if freshness and record["freshness"] != freshness:
            continue
        results.append(record)
    return results[:args.limit]


def _get(catalog, args, overrides: dict):
    if args.action == "validate":
        return {"status": "PASS", "total": len(catalog.documents)}
    if args.action == "build":
        return build_index(catalog, getattr(args, 'cache_root', args.root), rebuild=args.rebuild, force_fallback=args.fallback)
    if args.action == "coverage":
        return catalog.coverage_report()
    if args.action == "related":
        return catalog.related(args.id)
    if args.action == "show":
        document = catalog.document(args.id)
        if not document.applies(args.version, args.edition):
            raise ValueError(f"{document.id} does not apply to the requested target")
        return _record(catalog, document, args, overrides, body=True)
    if args.action == "search":
        return search(
            catalog, args.query, version=args.version, edition=args.edition, category=args.category,
            module=args.module, model=args.model, verified_only=args.verified_only, verification=args.verification,
            freshness=args.freshness, limit=args.limit, overrides=overrides, force_fallback=args.fallback,
            cache_root=getattr(args, 'cache_root', args.root),
        )
    return _records(catalog, args, overrides)


def _identity(record: dict) -> str:
    return f"{record['id']} | {record['title']} | {record['verification_status']} | {record['freshness']} | {record['path']}"


def _emit(data, *, format_: str, action: str) -> None:
    if format_ == "json":
        print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
    elif action == "validate":
        print(f"Validated {data['total']} knowledge documents with no errors.")
    elif action == "build":
        print(f"{data['path']} | {data['backend']} | {data['indexed']} documents | {data['bytes']} bytes")
        print(f"Inserted {data['inserted']}, updated {data['updated']}, deleted {data['deleted']}, unchanged {data['unchanged']}.")
    elif action == "show":
        print(_identity(data))
        print(f"\n{data['body']}", end="" if data["body"].endswith("\n") else "\n")
    elif action == "coverage":
        for topic, info in sorted(data.items()):
            print(f"{topic} | {info['status']}")
            for key, value in sorted(info.items()):
                if key != "status" and value:
                    text = ", ".join(map(str, value)) if isinstance(value, list) else value
                    print(f"  {key}: {text}")
    elif action == "related":
        print(f"{data['id']} | {data['path']}")
        for direction in ("outgoing", "incoming"):
            print(f"{direction.capitalize()} ({len(data[direction])})")
            for edge in data[direction]:
                print("  " + ", ".join(f"{key}={value}" for key, value in edge.items()))
    elif not data:
        print("No matching knowledge documents.")
    else:
        for record in data:
            print(_identity(record))
            if action == "search":
                print(f"  {record['score']} | {'; '.join(record['reasons'])}")


def run_knowledge(args: argparse.Namespace) -> int:
    catalog = load_knowledge(args.root)
    revision = getattr(args, "community_revision", None)
    catalog = knowledge_for(catalog, getattr(args, "version", None), getattr(args, "edition", None), revision=revision)
    overrides = _revision_overrides(catalog, getattr(args, "source_revision", []))
    if revision and overrides.get("odoo-community", revision).casefold() != revision.casefold():
        raise ValueError("Source revision conflicts with the Community checkout.")
    _emit(_get(catalog, args, overrides), format_=args.format, action=args.action)
    return 0
