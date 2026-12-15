"""CLI and portable evidence assembly for dynamic source discovery."""

import argparse
import json
import re
from pathlib import Path

from .knowledge import load_knowledge
from .knowledge_index import search
from .rules import EDITIONS, read_json
from .source_project import Project, load_project

SOURCE_KINDS = ("module", "model", "field", "method", "decorator", "view", "xmlid",
                "action", "menu", "group", "rule", "access", "component", "template", "test")
SECRETS = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,}|sk-(?:proj-)?[A-Za-z0-9_-]{20,})\b|"
    r"\b(?:password|secret|api[_ -]?key|access[_ -]?token)\s*[:=]\s*[\"']?[^\s\"'`<>]{8,}|"
    r"[A-Z0-9_.+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|"
    r"(?<![:\w])/(?:Users|home|private|var|tmp|mnt|etc|Volumes)/[^\s'\">`]+",
    re.IGNORECASE,
)


def _positive(value: str) -> int:
    amount = int(value)
    if not 1 <= amount <= 500:
        raise argparse.ArgumentTypeError("limit must be between 1 and 500")
    return amount


def _depth(value: str) -> int:
    amount = int(value)
    if not 0 <= amount <= 10:
        raise argparse.ArgumentTypeError("depth must be between 0 and 10")
    return amount


def _options(action, *, formats=("text", "json"), lookup=False):
    action.add_argument("--project", type=Path, help="authorized project root; defaults to the EOC checkout")
    action.add_argument("--config", help="configuration file inside the authorized project")
    action.add_argument("--version", help="exact target series")
    action.add_argument("--edition", choices=EDITIONS)
    action.add_argument("--format", choices=formats, default=formats[0])
    if lookup:
        for name in ("source", "module", "model"):
            action.add_argument(f"--{name}")
        action.add_argument("--limit", type=_positive, default=40)
        action.add_argument("--verified-only", action="store_true", help="filter heuristic and stale source evidence")


def add_source_parsers(groups) -> None:
    source = groups.add_parser("source", help="inspect authorized Odoo source without execution")
    commands = source.add_subparsers(dest="action", required=True)
    for name in ("detect", "scan", "status", "rebuild", "modules", "models", "model", "field", "method",
                 "overrides", "views", "security", "dependencies", "impact", "graph", "search"):
        action = commands.add_parser(name)
        lookup = name not in {"detect", "scan", "status", "rebuild"}
        _options(action, formats=("text", "json", "mermaid") if name == "graph" else ("text", "json"), lookup=lookup)
        if name in {"field", "method", "overrides", "model", "views", "security"}:
            action.add_argument("target_model")
        if name in {"field", "method", "overrides"}:
            action.add_argument("symbol")
        if name == "dependencies":
            action.add_argument("target_module")
        if name in {"graph", "impact"}:
            action.add_argument("target")
        if name in {"graph", "impact", "dependencies"}:
            action.add_argument("--depth", type=_depth, default=2)
        if name == "graph":
            action.add_argument("--direction", choices=("both", "forward", "reverse"), default="both")
        if name == "search":
            action.add_argument("query")
        if name == "scan":
            mode = action.add_mutually_exclusive_group()
            mode.add_argument("--incremental", action="store_true", help="reuse unchanged file fingerprints (default)")
            mode.add_argument("--rebuild", action="store_true", help="reparse all declared source files")
    discover = groups.add_parser("discover", help="rank indexed implementations and compatible knowledge")
    _options(discover, lookup=True)
    discover.add_argument("query")
    gap = groups.add_parser("gap", help="evaluate a structured requirement using criterion evidence")
    _options(gap, lookup=True)
    gap.add_argument("--input", type=Path, required=True, help="JSON or JSON-compatible YAML inside the project")


def read_requirements(project: Project, filename: Path):
    path = filename if filename.is_absolute() else project.root / filename
    try:
        if not path.resolve().is_relative_to(project.root) or path.resolve() != path.absolute() or not path.is_file():
            raise ValueError("gap input must be a regular file inside the project without symlinks")
        with path.open("rb") as file:
            content = file.read(512 * 1024 + 1)
        if len(content) > 512 * 1024:
            raise ValueError("gap input exceeds 512 KiB")
        return read_json(content.decode("utf-8-sig"))
    except (OSError, UnicodeError, RecursionError) as error:
        raise ValueError("gap input could not be read as JSON-compatible YAML") from error


def _portable(value):
    if isinstance(value, str):
        return SECRETS.sub("[redacted]", value)
    if isinstance(value, list):
        return [_portable(item) for item in value]
    if isinstance(value, tuple):
        return [_portable(item) for item in value]
    if isinstance(value, dict):
        return {_portable(key): _portable(item) for key, item in value.items()}
    return value


def _status_data(project):
    from .source_index import status

    result = status(project)
    state = result.get("state")
    stale_reasons = result.get("stale_reasons", [])
    return {
        "index_state": state,
        "index_queryable": state != "MISSING" and not result.get("scope_changed")
        and "authorized source scope changed" not in stale_reasons,
        "target": project.report["target"],
        "missing_sources": project.report["missing"],
        "source_conflicts": project.report["conflicts"],
        "stale_reasons": stale_reasons,
        "runtime": "not-run",
    }


def _knowledge_hits(catalog_root: Path, project: Project, query: str, *, verified_only=False) -> list[dict]:
    try:
        hits = search(
            load_knowledge(catalog_root), query, version=project.version, edition=project.edition,
            limit=5, verified_only=verified_only,
        )
    except (OSError, ValueError):
        return []
    return [{key: item[key] for key in ("id", "title", "path", "score", "verification_status", "freshness", "models")
             if key in item} for item in hits]


def _verified(row: dict, verification_only: bool, state: str) -> bool:
    if not verification_only:
        return True
    evidence = row.get("evidence", {})
    return (
        state == "CURRENT" and evidence.get("confidence") not in {"heuristic", "unresolved"}
        and bool(evidence.get("revision") or evidence.get("fingerprint"))
    )


def analysis_rows(project: Project, args, state: str) -> list[dict]:
    from .source_index import entities

    if state == "MISSING":
        return []
    filters = {"source": getattr(args, "source", None), "module": getattr(args, "module", None),
               "model": getattr(args, "model", None)}
    return [row for row in entities(project, **filters)
            if _verified(row, getattr(args, "verified_only", False), state)]


def _discovery(project: Project, catalog: Path, query: str, args, scope: dict,
               *, rows: list[dict] | None = None, expand: bool = True) -> dict:
    from .source_analysis import discover, graph
    from .source_index import search_entities

    hits = _knowledge_hits(catalog, project, query, verified_only=getattr(args, "verified_only", False))
    if rows is None:
        rows = analysis_rows(project, args, scope["index_state"]) if scope["index_queryable"] else []
    data = discover(rows, query, knowledge=hits, limit=args.limit)
    data.pop("query", None)
    models = {row.get("model") for row in rows if row.get("kind") == "model"}
    anchors = list(dict.fromkeys(model for hit in hits for model in hit.get("models", []) if model in models))
    data["model_anchors"] = anchors[:3]
    if expand and scope["index_queryable"]:
        indexed = search_entities(project, query, model=args.model, module=args.module, source=args.source, limit=min(args.limit, 8))
        data["indexed_matches"] = [
            {key: row.get(key) for key in ("name", "kind", "model", "evidence", "score")}
            for row in indexed if _verified(row, args.verified_only, scope["index_state"])
        ]
        if anchors:
            neighborhood = graph(rows, anchors[0], depth=1, direction="both")
            data["related_entities"] = neighborhood.get("edges", [])[:12]
    return {**data, "source_scope": scope}


def _lookup(project: Project, args, scope: dict):
    from .source_analysis import dependencies, graph, impact, security, trace_model
    from .source_index import entities, search_entities

    state = scope["index_state"]
    if not scope["index_queryable"]:
        raise ValueError("no index matches this project's source scope; run source scan first")
    name = args.action
    if name in {"modules", "models", "field", "method", "views", "search"}:
        options = {"source": args.source, "module": args.module,
                   "model": getattr(args, "target_model", None) or args.model,
                   "limit": args.limit}
        if name == "search":
            found = search_entities(project, args.query, **options)
        else:
            kinds = {"modules": "module", "models": "model", "field": "field",
                     "method": "method", "views": "view"}
            found = entities(project, kinds=(kinds[name],), name=getattr(args, "symbol", None), **options)
        return {"results": [record for record in found if _verified(record, args.verified_only, state)],
                "source_scope": scope}
    rows = analysis_rows(project, args, state)
    if name == "model":
        result = trace_model(rows, args.target_model)
    elif name == "overrides":
        result = trace_model(rows, args.target_model, args.symbol)
    elif name == "dependencies":
        result = dependencies(rows, args.target_module, depth=args.depth)
    elif name == "impact":
        result = impact(rows, args.target, depth=args.depth)
    elif name == "security":
        result = security(rows, args.target_model)
    else:
        result = graph(rows, args.target, depth=args.depth, direction=args.direction)
    return {**result, "source_scope": scope}


def run_source(args) -> int:
    from .source_analysis import gap, mermaid
    from .source_index import scan, status

    project = load_project(args.project or args.root, config=args.config, version=args.version, edition=args.edition)
    if args.group == "discover":
        scope = _status_data(project)
        if not args.query.strip():
            raise ValueError("feature query must not be empty")
        result = _discovery(project, args.root, args.query, args, scope)
    elif args.group == "gap":
        scope = _status_data(project)
        rows = analysis_rows(project, args, scope["index_state"]) if scope["index_queryable"] else []
        # A stale index cannot be promoted to a current fit judgment.
        if scope["index_state"] != "CURRENT" or scope["source_conflicts"]:
            rows = []
        result = {**gap(
            rows, read_requirements(project, args.input),
            target_version=project.version, target_edition=project.edition,
        ), "source_scope": scope}
    elif args.action == "detect":
        result = project.report
    elif args.action == "status":
        result = status(project)
    elif args.action in {"scan", "rebuild"}:
        result = scan(project, rebuild=args.action == "rebuild" or getattr(args, "rebuild", False))
    else:
        result = _lookup(project, args, _status_data(project))
    result = _portable(result)
    if args.format == "mermaid":
        print(mermaid(result))
    elif args.format == "text" and isinstance(result.get("results"), list):
        for row in result["results"]:
            evidence = row.get("evidence", {})
            print(f"{row['kind']} {row['name']} | {row.get('module') or '-'} | "
                  f"{evidence.get('source', '-')}:{evidence.get('path', '-')}:{evidence.get('line_start') or '-'}")
        print(f"Index {result['source_scope']['index_state']}; {len(result['results'])} indexed declarations; runtime not run.")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def _anchor_findings(rows: list[dict], anchors: tuple[tuple[str, str, str], ...]) -> list[dict]:
    """Prefer indexed target declarations over broad feature matches for scoped tasks."""
    declarations = {}
    for row in rows:
        if not row.get("model") or row["kind"] not in {"method", "field"}:
            continue
        key = row["kind"], row["model"], row["name"]
        declarations.setdefault(key, []).append(row)
    ordered = {}
    deferred = {}
    for key in anchors:
        candidates = declarations.get(key, [])
        if not candidates:
            continue
        row, *overrides = candidates
        ordered[row["id"]] = row
        for extension in overrides:
            deferred[extension["id"]] = extension
        if row["kind"] == "field" and row.get("compute"):
            for compute in declarations.get(("method", row["model"], row["compute"]), []):
                ordered[compute["id"]] = compute
    return [{"entity": row, "retrieval_confidence": "exact indexed symbol"}
            for row in (ordered | deferred).values()]


def source_context(catalog: Path, project: Project, query: str, *, requirements: Path | None = None,
                   anchors: tuple[tuple[str, str, str], ...] = ()) -> dict:
    """Return compact index evidence, never full source bodies, for a context packet."""
    from types import SimpleNamespace

    from .source_analysis import gap, impact, trace_model

    scope = _status_data(project)
    if not scope["index_queryable"]:
        return {"scope": scope, "findings": [], "runtime_verification": "Scan is needed before confirming local implementation."}
    args = SimpleNamespace(limit=12, source=None, module=None, model=None, verified_only=False)
    rows = analysis_rows(project, args, scope["index_state"])
    discovery = _discovery(project, catalog, query, args, scope, rows=rows, expand=False)
    findings = []
    focused = _anchor_findings(rows, anchors) if anchors and scope["index_state"] == "CURRENT" else []
    for hit in (focused or discovery.get("candidates", []))[:5]:
        row = hit.get("entity", hit)
        if not row.get("evidence"):
            continue
        evidence = {key: value for key, value in row["evidence"].items()
                    if key in {"source", "origin", "path", "line_start", "line_end", "revision", "dirty", "fingerprint", "parser"}}
        findings.append({
            "id": row.get("id"), "kind": row.get("kind"), "name": row.get("name"),
            "model": row.get("model"), "evidence": evidence,
            "fit": "UNVERIFIED", "retrieval": hit.get("retrieval_confidence"),
        })
        if anchors:
            findings[-1]["module"] = row.get("module")
    target_model = next(iter(discovery["model_anchors"]), None) or next(
        (finding["model"] for finding in findings if finding["model"]), None,
    )
    result = {"scope": scope, "findings": findings, "runtime_verification": "Confirm installed addons, access and business behavior in an authorized test environment."}
    if target_model:
        traced = trace_model(rows, target_model)
        potential = impact(rows, target_model, depth=1)
        result["inheritance"] = {"model": target_model, "contributors": traced.get("contributors", []),
                                 "runtime_mro": "UNKNOWN"}
        result["impact"] = {"model": target_model, "affected_modules": potential.get("affected_modules", [])[:10],
                            "assessment": "Potential static impact"}
    if requirements:
        assessed = gap(
            rows if scope["index_state"] == "CURRENT" and not scope["source_conflicts"] else [],
            read_requirements(project, requirements),
            target_version=project.version, target_edition=project.edition,
        )
        result["gap"] = [{
            "id": requirement.get("id"),
            "criteria": [{
                "id": criterion.get("id"), "classification": criterion.get("classification"),
                "confidence": criterion.get("confidence"),
            } for criterion in requirement.get("criteria", [])],
        } for requirement in assessed.get("requirements", [])]
    return _portable(result)
