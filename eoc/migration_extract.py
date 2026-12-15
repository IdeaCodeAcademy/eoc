"""Enrich indexed declarations without importing addons or storing expression text."""

import ast
import csv
import hashlib
import io
import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

from .source_frontend import _at, _imports, _qualified, _string, _tokens
from .source_parse_types import SECRET_MARKER, external_id, identifier
from .source_python import _assignment, _method_walk, _scalar, _sequence
from .source_xml import _fields, _plain, _read_xml

MODULE = ("depends", "external_dependencies", "version", "installable", "auto_install", "application",
          "license", "data", "demo", "assets")
MODEL = ("model_type", "inheritance", "inherits", "delegates", "_auto", "_rec_name")
FIELD = ("field_type", "comodel", "inverse_name", "related", "compute", "store", "required", "readonly",
         "default", "domain", "tracking", "company_dependent", "check_company", "groups", "inverse", "search",
         "dynamic_keywords")
METHOD = ("signature", "decorators", "dependencies", "constrained_fields", "context_dependencies", "super_calls",
          "references")
XML = ("record_model", "xml_refs", "unresolved_refs", "model_ref", "model_hint", "parent", "view_type",
       "fields", "groups", "action", "action_type", "view", "template", "tag", "settings")
SECURITY = ("group", "implied_groups", "operation", "permissions", "operations", "domain", "restriction")
FRONTEND = ("imports", "base", "template", "inline_template", "target", "category", "bundle", "asset_path",
            "directive", "action_type")
CSV_COLUMNS = {"id", "name", "model", "model_id", "model_id/id", "model_id:id", "group_id", "group_id/id",
               "group_id:id", "operation", "domain", "domain_force", "perm_read", "perm_write", "perm_create",
               "perm_unlink", "implied_ids/id", "groups/id"}
MODIFIERS = {"invisible", "column_invisible", "readonly", "required", "attrs", "states", "groups", "domain"}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def _shape(value):
    # Ignore source positions, cosmetic whitespace and new empty optional AST fields.
    if isinstance(value, ast.AST):
        return [type(value).__name__, {k: _shape(v) for k, v in ast.iter_fields(value)
                                      if v is not None and v != []}]
    if isinstance(value, list):
        return [_shape(item) for item in value]
    return repr(value)


def _fingerprint(node):
    return digest(_shape(node))


def _keys(node):
    """Keep technical keys only. Labels, expressions and arbitrary defaults are private."""
    keys = []
    for value in _sequence(node) or []:
        parts = _sequence(value)
        key = _scalar(parts[0]) if parts else _scalar(value)
        if isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", key) and not SECRET_MARKER.search(key):
            keys.append(key)
        else:
            keys.append(_fingerprint(value))
    return keys if keys else _fingerprint(node)


def _field(call):
    options = {kw.arg: kw.value for kw in call.keywords if kw.arg}
    if getattr(call.func, "attr", "") == "Selection" and call.args:
        options.setdefault("selection", call.args[0])
    result = {}
    for key in ("selection", "selection_add"):
        if key in options:
            result[key] = _keys(options[key])
    for key in ("currency_field", "oldname", "relation", "ondelete"):
        if key in options:
            result[key] = identifier(_scalar(options[key])) or _fingerprint(options[key])
    for key in ("default", "domain", "compute", "related", "inverse", "search", "tracking",
                "check_company", "company_dependent", "required", "readonly", "store", "groups"):
        if key in options:
            item = options[key]
            if key == "domain":
                result["domain_digest"] = _fingerprint(item)
            elif key == "default":
                result[key] = _scalar(item) if isinstance(_scalar(item), bool) else _fingerprint(item)
            elif not isinstance(item, ast.Constant):
                result[key + "_digest"] = _fingerprint(item)
    return result


def _method(node):
    args = node.args
    defaults = [_fingerprint(arg) for arg in args.defaults]
    kw = {k.arg: _fingerprint(v) for k, v in zip(args.kwonlyargs, args.kw_defaults, strict=True) if v is not None}
    returns = [n.value for n in _method_walk(node) if isinstance(n, (ast.Return, ast.Yield, ast.YieldFrom))]
    body = node.body
    if ast.get_docstring(node, clean=False) is not None:
        body = body[1:]
    return {
        "defaults": {"positional": defaults, "keyword": kw}, "decorator_digest": _fingerprint(node.decorator_list),
        "returns": _fingerprint(returns), "body": _fingerprint(body),
        "async": isinstance(node, ast.AsyncFunctionDef),
        "nontrivial": len(body) > 1 or any(isinstance(n, ast.Attribute) for n in _method_walk(node)),
    }


def _python(data, rows):
    wanted = {(r["kind"], r["name"], _line(r)): r["traits"] for r in rows}
    tree = ast.parse(data)
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            attributes = dict(pair for member in cls.body for pair in _assignment(member))
            traits = wanted.get(("class", cls.name, cls.lineno))
            if traits is not None:
                for key in ("_table", "_description", "_order", "_check_company_auto", "_company_id", "_parent_name",
                            "_sql_constraints", "_constraints"):
                    if key in attributes:
                        value = attributes[key]
                        literal = _scalar(value)
                        if key in {"_table", "_parent_name"} and identifier(literal) or isinstance(literal, bool):
                            traits[key] = literal
                        else:
                            traits[key] = _fingerprint(value)
            for name, val in attributes.items():
                if isinstance(val, ast.Call):
                    key = ("field", name, val.lineno)
                    if key in wanted:
                        wanted[key].update(_field(val))
                    constraint = wanted.get(("constraint", name, val.lineno))
                    if constraint is not None:
                        constraint["definition"] = _fingerprint(val)
        for member in cls.body if isinstance(cls, ast.ClassDef) else [cls]:
            if not isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for kind in ("method", "test"):
                key = (kind, member.name, member.lineno)
                if key in wanted:
                    wanted[key].update(_method(member))
    for row in rows:
        if row["kind"] == "model":
            row["traits"].update(wanted.get(("class", row.get("class_name"), _line(row)), {}))


def _xml(data, rows):
    roots, issues = _read_xml(data)
    if issues:
        raise ValueError("Indexed XML cannot be re-read for comparison.")
    module = rows[0]["module"]
    wanted = {(r["name"], _line(r)): r["traits"] for r in rows}
    for root in roots:
        for node in root.walk():
            name = (external_id(node.attrs.get("id"), module) or node.attrs.get("t-name")
                    or node.attrs.get("t-inherit"))
            traits = wanted.get((name, node.start))
            if traits is None:
                continue
            fields = _fields(node)
            mode = _plain(fields, "view_mode") or node.attrs.get("view_mode")
            if mode and re.fullmatch(r"[a-z_, ]{1,200}", mode):
                traits["view_mode"] = mode
            nodes = list(node.walk())
            traits["definition"] = digest([
                (n.tag, {k: v for k, v in n.attrs.items() if n is not node or k != "id"}, n.scalar(), len(n.children))
                for n in nodes
            ])
            if node.tag == "template" or "t-name" in node.attrs or "t-inherit" in node.attrs:
                # Phase 3 keeps only field text. Capture QWeb text edits as an opaque, conservative span hash.
                traits["template_span"] = hashlib.sha256(b"\n".join(data.splitlines()[node.start-1:node.end])).hexdigest()
            modifiers = defaultdict(list)
            for n in nodes:
                for key in MODIFIERS.intersection(n.attrs):
                    modifiers[key].append((identifier(n.attrs.get("name")), digest(n.attrs[key])))
            if modifiers:
                traits["modifiers"] = {k: [list(pair) for pair in v] for k, v in sorted(modifiers.items())}
            domain = fields.get("domain_force") or fields.get("domain")
            if domain is not None:
                traits["domain_digest"] = digest([domain.attrs.get("eval"), domain.scalar()])


def _csv(data, rows):
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig")))
    headers = next(reader)
    columns = [k if k in CSV_COLUMNS else digest(k) for k in headers]
    wanted = {_line(r): r["traits"] for r in rows}
    start = reader.line_num + 1
    for cells in reader:
        if start in wanted:
            traits = wanted[start]
            traits["columns"] = columns
            for header, value in zip(headers, cells):
                if header in {"domain", "domain_force"}:
                    traits["domain_digest"] = digest(value)
        start = reader.line_num + 1


def _javascript(data, rows):
    tokens = _tokens(data.decode("utf-8-sig"))
    aliases = _imports(tokens)[1]
    patches = {}
    for i, tok in enumerate(tokens):
        if aliases.get(_at(tokens, i)) == "patch" and _at(tokens, i + 1) == "(":
            name, end = _qualified(tokens, i + 2)
            if name and _at(tokens, end) == ",":
                patches[(name, tok.line)] = "named" if _string(tokens, end + 1) is not None else "extension-candidate"
    for row in rows:
        if row["kind"] == "js_module":
            row["traits"]["content"] = hashlib.sha256(data).hexdigest()
            row["traits"]["test"] = "tests" in PurePosixPath(row["path"]).parts or ".test." in row["path"]
        if row["kind"] == "patch":
            row["traits"]["patch_style"] = patches.get((row["name"], _line(row)), "unresolved")


def _line(row):
    return row.get("line_start", row.get("evidence", {}).get("line_start"))


def _base(row):
    kind = row["kind"]
    keys = {"module": MODULE, "model": MODEL, "field": FIELD, "method": METHOD, "test": METHOD,
            "constraint": ("fields", "constraint_type")}.get(kind, (*XML, *SECURITY, *FRONTEND))
    traits = {k: row[k] for k in keys if k in row}
    if kind == "module":
        traits["origin"] = row.get("evidence", {}).get("origin")
        for key in ("version", "license"):
            if key in traits and not re.fullmatch(r"[a-zA-Z0-9_.,+ -]{1,80}", str(traits[key])):
                traits[key] = digest(traits[key])
    if kind in {"view", "template"}:
        for key in ("buttons", "xpaths"):
            traits[key] = [{k: v for k, v in item.items() if k not in {"line_start", "line_end"}}
                           for item in row.get(key, [])]
    if kind in {"rule", "group", "access"}:
        traits["declaration_file"] = row["path"].rsplit("/", 1)[-1]
    if row.get("unresolved"):
        traits["dynamic"] = sorted(row["unresolved"])
    return traits


def enrich(rows, read_file):
    """Add bounded traits to Phase 3 entities using only the authorized reader for each indexed file."""
    grouped = defaultdict(list)
    result = []
    for row in rows:
        item = {**row, "traits": _base(row)}
        result.append(item)
        grouped[row["source"], row["path"]].append(item)
    for (source, path), group in grouped.items():
        ext = PurePosixPath(path).suffix.lower()
        reader = {".py": _python, ".xml": _xml, ".csv": _csv}.get(ext)
        if any(r["kind"] == "js_module" for r in group):
            reader = _javascript
        if not reader or any(r["kind"] == "module" for r in group):
            continue
        data = read_file(source, path)
        if any(f and f != hashlib.sha256(data).hexdigest()
               for f in {r.get("evidence", {}).get("fingerprint") for r in group}):
            raise ValueError("Source bytes changed after indexing. Refresh this snapshot.")
        try:
            reader(data, group)
        except (SyntaxError, ValueError, RecursionError, csv.Error, StopIteration) as exc:
            raise ValueError("Indexed declaration could not be enriched. Review source coverage.") from exc
    return result
