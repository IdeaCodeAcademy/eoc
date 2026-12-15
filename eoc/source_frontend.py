"""Conservative lexical detection of common Odoo JavaScript declarations."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .source_parse_types import diagnostic, entity, external_id, identifier

PARSER = "javascript-heuristic"
TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<comment>//[^\n]*|/\*[\s\S]*?(?:\*/|\Z))|"
    r"""(?P<string>"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*')|"""
    r"(?P<template>\x60(?:\\[\s\S]|[^\x60\\])*\x60)|"
    r"(?P<name>[A-Za-z_$][A-Za-z0-9_$]*)|(?P<punct>[^\s])"
)
IMPORT_PATH = re.compile(r"(?:@?[A-Za-z0-9_-]+|\.{1,2})(?:/[A-Za-z0-9_./-]+)*\Z")
REGEX_LITERAL = re.compile(r"/(?:\\[^\n]|\[(?:\\[^\n]|[^\]\n\\])*\]|[^/\n\\\[])+/[A-Za-z]*")
EXPRESSION_PREFIX = {"(", "[", "{", "=", ",", ":", "?", "!", ";", ">", "return", "throw", "case"}
OPEN = {"{": "}", "[": "]", "(": ")"}


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    end_line: int


def _tokens(text: str) -> list[Token]:
    tokens = []
    line = 1
    position = 0
    while position < len(text):
        match = TOKEN.match(text, position)
        if match is None:
            break
        kind = match.lastgroup
        value = match.group()
        position = match.end()
        if kind == "punct" and value == "/" and (
            not tokens or tokens[-1].kind in {"name", "punct"} and tokens[-1].value in EXPRESSION_PREFIX
        ):
            regular_expression = REGEX_LITERAL.match(text, match.start())
            if regular_expression:
                position = regular_expression.end()
                tokens.append(Token("regex", "", line, line))
                continue
        end_line = line + value.count("\n")
        if kind not in {"space", "comment"}:
            if kind == "string":
                value = value[1:-1]
            elif kind == "template":
                value = ""
            tokens.append(Token(kind, value, line, end_line))
        line = end_line
    return tokens


def _at(tokens: list[Token], index: int) -> str | None:
    return tokens[index].value if 0 <= index < len(tokens) and tokens[index].kind in {"name", "punct"} else None


def _string(tokens: list[Token], index: int) -> str | None:
    return tokens[index].value if 0 <= index < len(tokens) and tokens[index].kind == "string" else None


def _balance(tokens: list[Token]) -> dict[int, int]:
    pairs = {}
    stack = []
    for index in range(len(tokens)):
        token = _at(tokens, index)
        if token in OPEN:
            stack.append((index, OPEN[token]))
        elif token in OPEN.values():
            if stack and stack[-1][1] == token:
                start, _ = stack.pop()
                pairs[start] = index
            else:
                stack.clear()
    return pairs


def _import_literal(value: str | None) -> str | None:
    if value and len(value) <= 280 and IMPORT_PATH.fullmatch(value):
        return value
    return None


def _imports(tokens: list[Token]) -> tuple[list[str], dict[str, str]]:
    paths = set()
    names = {}
    for index in range(len(tokens)):
        statement = _at(tokens, index)
        if statement not in {"import", "export"}:
            continue
        if statement == "export" and _at(tokens, index + 1) not in {"*", "{"}:
            continue
        if _at(tokens, index + 1) in {".", "("}:
            if (statement == "import" and _at(tokens, index + 1) == "("
                    and (path := _import_literal(_string(tokens, index + 2)))):
                paths.add(path)
            continue
        if statement == "import" and (path := _import_literal(_string(tokens, index + 1))):
            paths.add(path)
            continue
        boundary = min(len(tokens), index + 150)
        for position in range(index + 1, boundary):
            item = _at(tokens, position)
            if item in {";", "import", "export", "="}:
                break
            if item == "from":
                path = _import_literal(_string(tokens, position + 1))
                if not path:
                    break
                paths.add(path)
                if statement == "import":
                    _import_names(tokens, index + 1, position, path, names)
                break
    return sorted(paths), names


def _import_names(tokens: list[Token], start: int, end: int, path: str, names: dict[str, str]) -> None:
    known = {
        "@odoo/owl": {"Component": "component", "xml": "xml"},
        "@web/core/registry": {"registry": "registry"},
        "@web/core/utils/patch": {"patch": "patch"},
    }.get(path, {})
    for position in range(start, end):
        imported = _at(tokens, position)
        if imported not in known:
            continue
        local = _at(tokens, position + 2) if _at(tokens, position + 1) == "as" else imported
        if local:
            names[local] = known[imported]


def _qualified(tokens: list[Token], index: int) -> tuple[str | None, int]:
    initial = identifier(_at(tokens, index))
    if not initial:
        return None, index
    parts = [initial]
    cursor = index + 1
    while _at(tokens, cursor) == "." and (name := identifier(_at(tokens, cursor + 1))):
        parts.append(name)
        cursor += 2
    return ".".join(parts), cursor


def _definitions(tokens: list[Token], limit: int) -> dict[int, tuple[str, str | None, int]]:
    matches = {}
    for index in range(limit):
        if _at(tokens, index) != "class":
            continue
        name = identifier(_at(tokens, index + 1))
        if not name:
            continue
        cursor = index + 2
        base = None
        if _at(tokens, cursor) == "extends":
            base, cursor = _qualified(tokens, cursor + 1)
        if _at(tokens, cursor) == "{":
            matches[index] = (name, base, cursor)
    return matches


def _inline_template(tokens: list[Token], index: int, aliases: dict[str, str]) -> bool:
    return index + 1 < len(tokens) and (
        aliases.get(_at(tokens, index)) == "xml" or _at(tokens, index) == "xml"
    ) and tokens[index + 1].kind == "template"


def _component_templates(tokens: list[Token], alias: dict[str, str]) -> dict[str, tuple[str | None, bool]]:
    templates = {}
    for index in range(len(tokens) - 4):
        if (_at(tokens, index + 1) == "." and _at(tokens, index + 2) == "template"
                and _at(tokens, index + 3) == "=" and (name := identifier(_at(tokens, index)))):
            templates[name] = (
                identifier(_string(tokens, index + 4)), _inline_template(tokens, index + 4, alias),
            )
    return templates


def _row(kind: str, name: str, start: Token, end: Token | None = None, **data: object) -> dict:
    return entity(kind, name, start.line, (end or start).end_line, PARSER, analysis="heuristic", **data)


def _registry_rows(tokens: list[Token], aliases: dict[str, str], pairs: dict[int, int]) -> list[dict]:
    registry_aliases = {"registry", *(name for name, kind in aliases.items() if kind == "registry")}
    category_aliases = {}
    rows = []
    for index in range(len(tokens)):
        word = _at(tokens, index)
        if not word:
            continue
        category = category_aliases.get(word)
        cursor = index + 1
        if word in registry_aliases:
            category = "default"
            if [_at(tokens, j) for j in range(cursor, cursor + 3)] == [".", "category", "("]:
                category = external_id(_string(tokens, cursor + 3), "")
                if not category or _at(tokens, cursor + 4) != ")":
                    continue
                if _at(tokens, index - 1) == "=" and (local := identifier(_at(tokens, index - 2))):
                    category_aliases[local] = category
                cursor += 5
        if not category or [_at(tokens, j) for j in range(cursor, cursor + 3)] != [".", "add", "("]:
            continue
        name = external_id(_string(tokens, cursor + 3), "")
        if not name:
            continue
        end = tokens[pairs.get(cursor + 2, cursor + 3)]
        target, _ = _qualified(tokens, cursor + 5) if _at(tokens, cursor + 4) == "," else (None, 0)
        rows.append(_row("registry", name, tokens[index], end, category=category, target=target))
        if category == "services":
            rows.append(_row("service", name, tokens[index], end, target=target))
        elif category == "actions":
            rows.append(_row("action", name, tokens[index], end, action_type="client-registry", target=target))
    return rows


def parse_javascript(path: str, data: bytes) -> tuple[list[dict], list[dict]]:
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeError:
        return [], [diagnostic("javascript_encoding", "JavaScript source is not UTF-8.")]
    tokens = _tokens(text)
    imports, aliases = _imports(tokens)
    pairs = _balance(tokens)
    rows = [entity("js_module", path, 1, text.count("\n") + int(not text.endswith("\n")) or 1,
                   PARSER, analysis="heuristic", imports=imports)]
    declared_templates = _component_templates(tokens, aliases)
    for index, (name, base, body) in _definitions(tokens, len(tokens)).items():
        end = pairs.get(body, body)
        template, inline = declared_templates.get(name, (None, False))
        cursor = body + 1
        while cursor < end:
            if [_at(tokens, i) for i in range(cursor, cursor + 3)] == ["static", "template", "="]:
                template = identifier(_string(tokens, cursor + 3))
                inline = _inline_template(tokens, cursor + 3, aliases)
                break
            cursor = pairs.get(cursor, cursor) + 1
        if base and (base in {"Component", "owl.Component"} or aliases.get(base) == "component" or template or inline):
            rows.append(_row("component", name, tokens[index], tokens[end], base=base, template=template, inline_template=inline))
    rows.extend(_registry_rows(tokens, aliases, pairs))
    for index in range(len(tokens)):
        name = _at(tokens, index)
        if aliases.get(name) != "patch" or _at(tokens, index + 1) != "(":
            continue
        target, _ = _qualified(tokens, index + 2)
        if target:
            end_index = pairs.get(index + 1, index + 2)
            rows.append(_row("patch", target, tokens[index], tokens[end_index], target=target))
    return rows, []
