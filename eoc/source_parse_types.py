"""Shared, bounded metadata helpers for static source parsers."""

from __future__ import annotations

import ast
import re

IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:[.][A-Za-z_][A-Za-z0-9_]*)*\Z")
EXTERNAL_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\Z")
SECRET_MARKER = re.compile(
    r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:password|passwd|api[_ -]?key|secret|token|credential)\s*[:=]|"
    r"\b(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-)[A-Za-z0-9_-]{12,}|"
    r"[A-Za-z]+://[^\s/]+:[^\s/@]+@)"
)
DECLARED_PATH = re.compile(r"[A-Za-z0-9_.*?{}\[\]/-]+\Z")
DOMAIN_OPERATORS = {
    "=", "!=", "<", "<=", ">", ">=", "in", "not in", "=like", "like", "not like",
    "=ilike", "ilike", "not ilike", "child_of", "parent_of", "any", "not any",
}


def identifier(value: object) -> str | None:
    if isinstance(value, str) and len(value) <= 200 and IDENTIFIER.fullmatch(value):
        return value
    return None


def external_id(value: object, module: str) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if len(value) > 200 or not EXTERNAL_ID.fullmatch(value):
        return None
    if "." in value:
        return value
    return f"{module}.{value}" if module else value


def declared_path(value: object) -> str | None:
    if (
        isinstance(value, str)
        and len(value) <= 500
        and DECLARED_PATH.fullmatch(value)
        and not value.startswith("/")
        and ".." not in value.split("/")
    ):
        return value
    return None


def asset_reference(value: object) -> str | None:
    if isinstance(value, str) and value.startswith("/"):
        addon, separator, tail = value[1:].partition("/")
        if separator and identifier(addon) and tail.startswith("static/"):
            return declared_path(value[1:])
        return None
    return declared_path(value)


def public_label(value: object, limit: int) -> str | None:
    """Keep declared display metadata. Suppress suspicious values and control characters."""
    if not isinstance(value, str) or SECRET_MARKER.search(value):
        return None
    normalized = " ".join(value.split())
    if not normalized.isprintable():
        return None
    return normalized[:limit]


def entity(kind: str, name: str, start: int, end: int, parser: str, **payload: object) -> dict:
    return {
        "kind": kind, "name": name, "line_start": start, "line_end": end, "parser": parser,
        **{key: value for key, value in payload.items() if value is not None},
    }


def diagnostic(code: str, message: str, line: int | None = None) -> dict:
    data = {"code": code, "message": message}
    if line is not None and line > 0:
        data["line_start"] = line
    return data


def domain_descriptor(tree: ast.AST | None, *, additional_operators=()) -> dict:
    """Describe declared domain fields and operators without preserving operand values."""
    if not isinstance(tree, (ast.List, ast.Tuple)):
        return {"kind": "unresolved"}
    clauses = []
    for item in tree.elts:
        if isinstance(item, ast.Constant) and isinstance(item.value, str) and item.value in {"&", "|", "!"}:
            clauses.append(item.value)
            continue
        if isinstance(item, (ast.List, ast.Tuple)) and len(item.elts) == 3:
            left, operator, _value = item.elts
            if (
                isinstance(left, ast.Constant) and (name := identifier(left.value))
                and isinstance(operator, ast.Constant) and isinstance(operator.value, str)
                and (operator.value in DOMAIN_OPERATORS or operator.value in additional_operators)
            ):
                clauses.append({"field": name, "operator": operator.value})
                continue
        clauses.append({"kind": "unresolved"})
    return {"kind": "declaration", "clauses": clauses}
