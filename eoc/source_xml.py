"""Parse XML and security CSV into static declarations with source locations."""

from __future__ import annotations

import ast
import csv
import io
import re
from dataclasses import dataclass, field
from xml.parsers import expat

from .source_parse_types import (
    SECRET_MARKER,
    asset_reference,
    diagnostic,
    domain_descriptor,
    entity,
    external_id,
    identifier,
    public_label,
)

XML = "xml-expat"
CSV = "security-csv"
OPERATIONS = {"r": "read", "u": "write", "c": "create", "d": "unlink"}
COMPANY_DOMAIN_VARIABLES = {"company_id", "company_ids"}
VIEW_TYPES = {"form", "list", "tree", "search", "kanban", "calendar", "pivot", "graph", "gantt", "activity", "cohort"}
LOCATORS = re.compile(r"""(['"])(.*?)\1""", re.DOTALL)
NAMED_SELECTOR = re.compile(r"@(?:name|id)\s*=\s*$")
class UnsafeXML(ValueError):
    pass


@dataclass
class Node:
    tag: str
    attrs: dict[str, str]
    start: int
    end: int = 0
    children: list[Node] = field(default_factory=list)
    text: list[str] = field(default_factory=list)
    text_length: int = 0

    def walk(self):
        pending = [self]
        while pending:
            node = pending.pop()
            yield node
            pending.extend(reversed(node.children))

    def scalar(self) -> str:
        return "".join(self.text).strip()


def _read_xml(data: bytes) -> tuple[list[Node], list[dict]]:
    parser = expat.ParserCreate("utf-8")
    roots: list[Node] = []
    stack: list[Node] = []

    def start(tag: str, attrs: dict[str, str]) -> None:
        if len(stack) >= 256:
            raise UnsafeXML
        node = Node(tag, attrs, parser.CurrentLineNumber)
        (stack[-1].children if stack else roots).append(node)
        stack.append(node)

    def end(tag: str) -> None:
        node = stack.pop()
        node.end = parser.CurrentLineNumber

    def text(chunk: str) -> None:
        if stack and stack[-1].tag == "field":
            node = stack[-1]
            remaining = 2048 - node.text_length
            if remaining > 0:
                fragment = chunk[:remaining]
                node.text.append(fragment)
                node.text_length += len(fragment)

    def block(*_args: object) -> None:
        raise UnsafeXML

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = block
    parser.ExternalEntityRefHandler = block
    parser.EntityDeclHandler = block
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        if b"\x00" in data:
            raise UnsafeXML
        data.decode("utf-8-sig")
        parser.Parse(data, True)
    except (UnsafeXML, UnicodeError):
        return [], [diagnostic(
            "xml_unsafe", "XML must be UTF-8 without DTDs, entities, or excessive nesting.",
            parser.CurrentLineNumber,
        )]
    except expat.ExpatError:
        return [], [diagnostic("xml_syntax", "XML is malformed or uses an unsupported encoding.", parser.ErrorLineNumber)]
    return roots, []


def _row(kind: str, name: str, node: Node, **data: object) -> dict:
    return entity(kind, name, node.start, node.end, XML, **data)


def _fields(node: Node) -> dict[str, Node]:
    return {
        name: child for child in node.children
        if child.tag == "field" and (name := identifier(child.attrs.get("name")))
    }


def _plain(fields: dict[str, Node], name: str) -> str | None:
    child = fields.get(name)
    return child.scalar() if child and not child.attrs.get("eval") and not child.children else None


def _expression(text: str | None) -> ast.AST | None:
    if not text or len(text) > 2048:
        return None
    try:
        return ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return None


def _expression_refs(text: str | None, module: str) -> list[str]:
    tree = _expression(text)
    if tree is None:
        return []
    return sorted({
        ref
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "ref"
        and len(node.args) == 1 and not node.keywords and isinstance(node.args[0], ast.Constant)
        and (ref := external_id(node.args[0].value, module))
    })


def _links(node: Node | None, module: str) -> list[str]:
    if not node:
        return []
    if ref := external_id(node.attrs.get("ref"), module):
        return [ref]
    return _expression_refs(node.attrs.get("eval"), module)


def _ref(node: Node | None, module: str) -> str | None:
    links = _links(node, module)
    if len(links) == 1:
        return links[0]
    return None


def _group_names(raw: str | None, module: str) -> list[str]:
    values = []
    for item in (raw or "").split(","):
        item = item.strip()
        denied = item.startswith("!")
        group = external_id(item.removeprefix("!"), module)
        if group:
            values.append(("!" if denied else "") + group)
    return sorted(set(values))


def _domain(data: str | None, *, unified: bool = False) -> dict | None:
    if not data:
        return None
    tree = _expression(data)
    result = domain_descriptor(tree, additional_operators={"access", "any!", "not any!"} if unified else ())
    if tree is not None:
        variables = sorted({
            node.id for node in ast.walk(tree)
            if isinstance(node, ast.Name) and node.id in COMPANY_DOMAIN_VARIABLES
        })
        if variables:
            result["company_variables"] = variables
    return result


def _xpath(expression: str) -> str | None:
    if len(expression) > 500 or SECRET_MARKER.search(expression):
        return None

    def keep_locator(match: re.Match[str]) -> str:
        prefix = expression[:match.start()]
        return match.group() if NAMED_SELECTOR.search(prefix) and identifier(match[2]) else "'<literal>'"

    return LOCATORS.sub(keep_locator, expression)


def _model_fields(fields: dict[str, Node], module: str, name: str = "model") -> dict:
    model = identifier(_plain(fields, name))
    model_link = fields.get("model_id")
    model_ref = _ref(model_link, module)
    if model is None:
        model = identifier(_plain(fields, "model_id")) if not model_ref else None
    return {"model": model, "model_ref": model_ref, "model_hint": _model_hint(model_ref)}


def _model_hint(model_ref: str | None) -> str | None:
    suffix = model_ref.rsplit(".", 1)[-1] if model_ref else ""
    return identifier(suffix.removeprefix("model_").replace("_", ".")) if suffix.startswith("model_") else None


def _flag(value: str | None) -> bool | None:
    if value is None:
        return None
    lookup = {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False}
    return lookup.get(value.strip().casefold())


def _permissions(fields: dict[str, Node]) -> dict:
    values = {}
    for name in OPERATIONS.values():
        field_node = fields.get("perm_" + name)
        if field_node:
            values[name] = _flag(field_node.attrs.get("eval") or field_node.scalar())
    return values


def _operation_permissions(operation: str | None) -> dict:
    # Odoo's selection contains the nonempty ordered subsets of 'crud'.
    if not operation or operation != "".join(code for code in "crud" if code in operation):
        return {}
    return {name: code in operation for code, name in OPERATIONS.items()}


def _unresolved_refs(node: Node, module: str, model: str) -> list[str]:
    # Keep the symbolic reference only if it matches the XML identifier grammar.
    unresolved = set()
    keys = {"inherit_id", "model_id", "parent_id", "action_id", "group_id"}
    for child in node.children:
        if (child.tag == "field" and child.attrs.get("name") in keys and "eval" in child.attrs
                and not _links(child, module)):
            unresolved.add(child.attrs["name"])
    if model == "ir.ui.view" and node.attrs.get("inherit_id") and not external_id(node.attrs["inherit_id"], module):
        unresolved.add("inherit_id")
    return sorted(unresolved)


def _view_metadata(node: Node, fields: dict[str, Node], module: str) -> dict:
    arch = fields.get("arch") or node
    descendants = list(arch.walk())[1:]
    names = sorted({
        name for child in descendants
        if child.tag == "field" and (name := identifier(child.attrs.get("name")))
    })
    buttons = []
    groups = set(_group_names(node.attrs.get("groups"), module))
    for field_name in ("group_ids", "groups_id", "groups"):
        groups.update(_links(fields.get(field_name), module))
    xpaths = []
    for child in descendants:
        groups.update(_group_names(child.attrs.get("groups"), module))
        if child.tag == "button":
            button_type = identifier(child.attrs.get("type"))
            raw_name = child.attrs.get("name", "")
            location = {"line_start": child.start, "line_end": child.end}
            if button_type == "object" and (name := identifier(raw_name)):
                buttons.append({"name": name, "type": button_type, **location})
            elif button_type == "action":
                raw_ref = raw_name[2:-2] if raw_name.startswith("%(") and raw_name.endswith(")d") else raw_name
                ref = external_id(raw_ref, module)
                if ref and not raw_ref.isdecimal():
                    buttons.append({"name": ref, "type": button_type, "ref": ref, **location})
        if child.tag == "xpath" and child.attrs.get("expr"):
            xpaths.append({
                "expr": _xpath(child.attrs["expr"]), "position": identifier(child.attrs.get("position")),
                "line_start": child.start, "line_end": child.end,
            })
    view_type = _plain(fields, "type")
    if view_type not in VIEW_TYPES:
        view_type = next((child.tag for child in arch.children if child.tag in VIEW_TYPES), None)
    return {
        "view_type": view_type, "parent": _ref(fields.get("inherit_id"), module),
        "fields": names, "buttons": buttons, "groups": sorted(groups), "xpaths": xpaths,
        "settings": sorted({
            key for child in descendants if child.tag == "setting" and (key := identifier(child.attrs.get("id")))
        }),
        "configuration": _plain(fields, "model") == "res.config.settings",
    }


def _classify_record(node: Node, xml_id: str, module: str) -> dict:
    record_model = identifier(node.attrs.get("model")) or ""
    fields = _fields(node)
    refs = sorted({reference for child in node.children for reference in _links(child, module)})
    base = {"xml_id": xml_id, "record_model": record_model, "xml_refs": refs,
            "unresolved_refs": _unresolved_refs(node, module, record_model)}
    if record_model == "ir.ui.view":
        return _row("view", xml_id, node, **base, **_model_fields(fields, module), **_view_metadata(node, fields, module))
    if record_model in {"ir.rule", "ir.model.access", "ir.access"}:
        unified = record_model == "ir.access"
        domain_node = fields.get("domain_force") or fields.get("domain")
        domain = _domain((domain_node.attrs.get("eval") or domain_node.scalar()) if domain_node else None,
                         unified=unified)
        groups = sorted(set(_links(fields.get("group_id"), module) + _links(fields.get("groups"), module)))
        operation = _plain(fields, "operation")
        permissions = _operation_permissions(operation) if unified or operation else _permissions(fields)
        unresolved = set(base["unresolved_refs"])
        if unified and not permissions:
            unresolved.add("operation")
        if unified and fields.get("group_id") and not groups:
            group_node = fields["group_id"]
            if group_node.attrs.get("ref") or group_node.scalar() or group_node.attrs.get("eval") not in {None, "False"}:
                unresolved.add("group_id")
            elif group_node.attrs.get("eval") == "False":
                unresolved.discard("group_id")
        base["unresolved_refs"] = sorted(unresolved)
        rule = record_model == "ir.rule"
        return _row(
            "rule" if rule else "access", xml_id, node, **base, **_model_fields(fields, module),
            declaration_name=public_label(_plain(fields, "name"), 200),
            group=groups[0] if len(groups) == 1 else None, groups=groups,
            operation=operation if permissions else None,
            operations=[name for name in permissions if permissions[name]],
            permissions=permissions, domain=domain,
            restriction=None if "group_id" in unresolved else not groups and (unified or bool(domain)),
        )
    if record_model == "res.groups":
        return _row("group", xml_id, node, **base, implied_groups=_links(fields.get("implied_ids"), module))
    if record_model == "ir.asset":
        return _row(
            "asset", xml_id, node, **base, bundle=identifier(_plain(fields, "bundle")),
            asset_path=asset_reference(_plain(fields, "path")), target=asset_reference(_plain(fields, "target")),
            directive=identifier(_plain(fields, "directive")),
        )
    if record_model == "ir.ui.menu":
        return _row(
            "menu", xml_id, node, **base, action=_ref(fields.get("action"), module),
            parent=_ref(fields.get("parent_id"), module), groups=_links(fields.get("group_ids"), module),
        )
    if record_model.startswith("ir.actions.") or record_model == "ir.cron":
        report = _plain(fields, "report_name")
        return _row(
            "action", xml_id, node, **base, action_type=record_model,
            **_model_fields(fields, module, "res_model" if record_model == "ir.actions.act_window" else "model"),
            view=_ref(fields.get("view_id"), module), template=identifier(report), tag=identifier(_plain(fields, "tag")),
        )
    return _row("xmlid", xml_id, node, **base, model=record_model)


def parse_xml(data: bytes, module: str) -> tuple[list[dict], list[dict]]:
    roots, diagnostics = _read_xml(data)
    rows = []
    for root in roots:
        for node in root.walk():
            xml_id = external_id(node.attrs.get("id"), module)
            if node.tag == "record" and xml_id:
                rows.append(_classify_record(node, xml_id, module))
            elif node.tag == "menuitem" and xml_id:
                rows.append(_row(
                    "menu", xml_id, node, xml_id=xml_id,
                    parent=external_id(node.attrs.get("parent"), module),
                    action=external_id(node.attrs.get("action"), module),
                    groups=_group_names(node.attrs.get("groups"), module),
                ))
            elif node.tag == "template" and xml_id:
                rows.append(_row(
                    "template", xml_id, node, xml_id=xml_id,
                    parent=external_id(node.attrs.get("inherit_id"), module),
                    xpaths=_view_metadata(node, {}, module)["xpaths"],
                ))
            elif (template := identifier(node.attrs.get("t-name"))) or (template := identifier(node.attrs.get("t-inherit"))):
                rows.append(_row(
                    "template", template, node,
                    parent=identifier(node.attrs.get("t-inherit")),
                ))
            elif node.tag in {"act_window", "report"} and xml_id:
                rows.append(_row(
                    "action", xml_id, node, xml_id=xml_id, action_type=node.tag,
                    model=identifier(node.attrs.get("res_model") or node.attrs.get("model")),
                    template=identifier(node.attrs.get("report_name") or node.attrs.get("name")),
                ))
            elif xml_id and node.tag in {"function", "delete"}:
                rows.append(_row("xmlid", xml_id, node, xml_id=xml_id, model=identifier(node.attrs.get("model"))))
    return rows, diagnostics


def _named_column(item: dict[str, str], *names: str) -> str | None:
    return next((item[name] for name in names if item.get(name)), None)


def parse_security_csv(data: bytes, module: str, filename: str) -> tuple[list[dict], list[dict]]:
    rows = []
    diagnostics = []
    try:
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = [column.strip() for column in next(reader, [])]
        if "id" not in header or len(header) != len(set(header)):
            return [], [diagnostic("csv_header", "Security CSV has a missing or duplicate declaration header.", 1)]
        prev = reader.line_num
        for values in reader:
            start = prev + 1
            prev = reader.line_num
            if not values:
                continue
            if len(values) != len(header):
                diagnostics.append(diagnostic("csv_columns", "Security CSV row does not match its header.", start))
                continue
            item = dict(zip(header, values))
            xml_id = external_id(item.get("id"), module)
            if not xml_id:
                diagnostics.append(diagnostic("csv_id", "Security declaration has no recognizable external ID.", start))
                continue
            if filename == "res.groups.csv":
                implied = _named_column(item, "implied_ids/id", "implied_ids:id", "implied_ids")
                rows.append(entity("group", xml_id, start, prev, CSV, xml_id=xml_id, implied_groups=_group_names(implied, module)))
                continue
            record_model = filename.removesuffix(".csv")
            unified = record_model == "ir.access"
            unresolved = []
            model_ref_column = _named_column(item, "model_id/id", "model_id:id")
            model_ref = external_id(model_ref_column, module) if _flag(model_ref_column) is not False else None
            model = identifier(_named_column(item, "model_id", "model"))
            if not unified and model and model.rsplit(".", 1)[-1].startswith("model_"):
                model_ref, model = external_id(model, module), None
            if not (model or model_ref) or model_ref_column and not model_ref:
                unresolved.append("model_id")
            group_ref = _named_column(item, "group_id/id", "group_id:id")
            if _flag(group_ref) is False:
                group_ref = None
            group_name = item.get("group_id")
            group = external_id(group_ref or (None if unified else group_name), module)
            if not group and any(value and value.strip() for value in (group_ref, group_name, item.get("group_id/.id"))):
                unresolved.append("group_id")
            operation = (item.get("operation") or "").lower() or None
            if unified or operation is not None:
                permissions = _operation_permissions(operation)
                if not permissions:
                    unresolved.append("operation")
                    diagnostics.append(diagnostic("csv_operation", "Security CSV has an unfamiliar operation declaration.", start))
            else:
                permissions = {name: _flag(item["perm_" + name]) for name in OPERATIONS.values() if "perm_" + name in item}
                if not permissions or any(value is None for value in permissions.values()):
                    unresolved.append("permissions")
            declaration_name = public_label(item.get("name"), 200)
            if unified and not declaration_name:
                unresolved.append("name")
            domain = _domain(_named_column(item, "domain", "domain_force"), unified=unified)
            kind = "rule" if filename == "ir.rule.csv" else "access"
            rows.append(entity(
                kind, xml_id, start, prev, CSV, xml_id=xml_id, model=model, model_ref=model_ref,
                record_model=record_model, declaration_name=declaration_name,
                model_hint=_model_hint(model_ref), group=group, groups=[group] if group else [],
                operation=operation if permissions else None, unresolved_refs=unresolved,
                permissions=permissions, operations=[name for name in permissions if permissions[name]],
                restriction=None if "group_id" in unresolved else not group and (unified or bool(domain)), domain=domain,
            ))
    except (csv.Error, UnicodeError):
        line = reader.line_num if "reader" in locals() else None
        diagnostics.append(diagnostic("csv_syntax", "Security CSV is malformed or uses an unsupported encoding.", line))
    return rows, diagnostics
