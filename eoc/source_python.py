"""Read Python declarations without executing source or serializing expressions."""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import PurePosixPath

from .source_parse_types import (
    asset_reference,
    declared_path,
    diagnostic,
    domain_descriptor,
    entity,
    identifier,
    public_label,
)

PARSER = "python-ast"
MANIFEST = "manifest-ast"
UNRESOLVED = object()
MODEL_BASES = {"Model": "regular", "AbstractModel": "abstract", "TransientModel": "transient"}
FIELD_OPTIONS = {
    "related", "compute", "inverse", "search", "required", "readonly", "store",
    "default", "domain", "tracking", "company_dependent", "groups", "check_company",
}
ASSET_DIRECTIVES = {"append", "prepend", "before", "after", "include", "remove", "replace"}
METADATA_FIELDS = {
    "name": ("display_name", 200), "version": ("version", 80), "category": ("category", 150),
    "summary": ("summary", 240), "description": ("description", 512), "license": ("license", 80),
}


def _parse(data: bytes, code: str) -> tuple[ast.Module | None, list[dict]]:
    try:
        return ast.parse(data), []
    except (SyntaxError, ValueError, RecursionError) as exc:
        version = f"{sys.version_info.major}.{sys.version_info.minor}"
        message = f"Python {version} could not parse this file. Check syntax or the source Python version."
        return None, [diagnostic(code, message, getattr(exc, "lineno", None))]


def _scalar(node: ast.AST | None) -> object:
    return node.value if isinstance(node, ast.Constant) else UNRESOLVED


def _literal_text(node: ast.AST | None) -> str | None:
    result = _scalar(node)
    return result if isinstance(result, str) else None


def _sequence(node: ast.AST | None) -> list[ast.AST] | None:
    return node.elts if isinstance(node, (ast.List, ast.Tuple)) else None


def _dict(node: ast.AST | None) -> dict[str, ast.AST]:
    if not isinstance(node, ast.Dict):
        return {}
    return {
        key: value
        for key_node, value in zip(node.keys, node.values)
        if (key := _literal_text(key_node)) is not None
    }


def _shape(node: ast.AST | None) -> dict:
    if isinstance(node, ast.Constant):
        return {"kind": "literal", "type": type(node.value).__name__}
    return {"kind": "unresolved", "expression": type(node).__name__}


def _entry(kind: str, name: str, location: ast.AST, parser: str = PARSER, **values: object) -> dict:
    start = location.lineno
    return entity(kind, name, start, location.end_lineno or start, parser, **values)


def _nodes_or_scalar(node: ast.AST | None) -> list[ast.AST]:
    captured = _sequence(node)
    return captured if captured is not None else [node] if node is not None else []


def _names(node: ast.AST | None) -> list[str]:
    return [name for part in _nodes_or_scalar(node) if (name := identifier(_scalar(part)))]


def _valid_paths(node: ast.AST) -> list[str]:
    return [name for part in _sequence(node) or [] if (name := declared_path(_scalar(part)))]


def _manifest_assets(node: ast.AST) -> tuple[dict, list[tuple[str, str, str, ast.AST]], bool]:
    bundles: dict = {}
    rows = []
    bad = not isinstance(node, ast.Dict)
    if isinstance(node, ast.Dict) and len(_dict(node)) != len(node.keys):
        bad = True
    for bundle, values in _dict(node).items():
        if not identifier(bundle):
            bad = True
            continue
        items = _sequence(values)
        if items is None:
            bad = True
            bundles[bundle] = []
            continue
        assets = []
        for item in items:
            path = asset_reference(_scalar(item))
            if path:
                assets.append(path)
                rows.append((bundle, path, "append", item))
                continue
            directive = _sequence(item) or []
            command = _literal_text(directive[0]) if directive else None
            if command not in ASSET_DIRECTIVES or len(directive) not in {2, 3}:
                bad = True
                continue
            expected = 3 if command in {"before", "after", "replace"} else 2
            arguments = [asset_reference(_scalar(arg)) for arg in directive[1:]]
            if len(directive) != expected or not all(arguments):
                bad = True
                continue
            assets.append([command, *arguments])
            rows.append((bundle, arguments[-1], command, item))
        bundles[bundle] = assets
    return bundles, rows, bad


def parse_manifest(data: bytes, module: str) -> tuple[list[dict], list[dict]]:
    tree, diagnostics = _parse(data, "manifest_syntax")
    if tree is None:
        return [], diagnostics
    candidates = [
        statement.value
        for statement in tree.body
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Dict)
    ]
    if not candidates:
        location = tree.body[0].lineno if tree.body else 1
        return [], [diagnostic("manifest_unresolved", "No static manifest dictionary was found.", location)]
    if len(candidates) > 1:
        return [], [diagnostic("manifest_ambiguous", "Multiple manifest dictionaries were found.", candidates[1].lineno)]
    declaration = candidates[0]
    values = _dict(declaration)
    content: dict = {"depends": [], "data": [], "demo": [], "assets": {}, "unresolved": {}}
    unresolved = content["unresolved"]
    supplemental_rows = []
    for key, value in values.items():
        scalar = _scalar(value)
        if key in METADATA_FIELDS:
            output, limit = METADATA_FIELDS[key]
            label = public_label(scalar, limit)
            if label is not None:
                content[output] = label
            else:
                unresolved[key] = _shape(value)
        elif key in {"depends", "data", "demo"}:
            if key == "depends":
                content[key] = _names(value) if _sequence(value) is not None else []
            else:
                content[key] = _valid_paths(value)
            items = _sequence(value)
            if items is None or len(content[key]) != len(items):
                unresolved[key] = _shape(value)
        elif key in {"installable", "application", "auto_install"}:
            if type(scalar) is bool:
                content[key] = scalar
            elif key == "auto_install" and _sequence(value) is not None:
                content[key] = _names(value)
                if len(content[key]) != len(_sequence(value)):
                    unresolved[key] = _shape(value)
            else:
                unresolved[key] = _shape(value)
        elif key == "external_dependencies":
            content[key] = {}
            if not isinstance(value, ast.Dict):
                unresolved[key] = _shape(value)
            for environment, deps in _dict(value).items():
                if environment in {"python", "bin"} and _sequence(deps) is not None:
                    content[key][environment] = [
                        name for item in _sequence(deps)
                        if (name := _external_dependency(_literal_text(item)))
                    ]
                    if len(content[key][environment]) == len(_sequence(deps)):
                        continue
                unresolved[key] = _shape(value)
        elif key == "assets":
            content[key], specs, partial = _manifest_assets(value)
            supplemental_rows.extend(
                _entry("asset", asset, item, MANIFEST, bundle=bundle, asset_path=asset, directive=directive)
                for bundle, asset, directive, item in specs
            )
            if partial:
                unresolved[key] = _shape(value)
    if any(_literal_text(key) is None for key in declaration.keys):
        unresolved["dictionary_keys"] = {"kind": "unresolved"}
    if any(
        not (
            isinstance(statement, ast.Expr)
            and (statement.value is declaration or isinstance(_scalar(statement.value), str))
        )
        for statement in tree.body
    ):
        unresolved["module_body"] = {"kind": "unresolved"}
    if unresolved:
        diagnostics.append(diagnostic(
            "manifest_partial", "Some manifest values could not be safely resolved.", declaration.lineno,
        ))
    return [_entry("module", module, declaration, MANIFEST, **content), *supplemental_rows], diagnostics


def _external_dependency(value: str | None) -> str | None:
    if value is None or len(value) > 120:
        return None
    if all(char.isascii() and (char.isalnum() or char in "_.-[]<>=!~,* ") for char in value):
        return value
    return None


def _aliases(tree: ast.Module) -> dict[str, str]:
    result = {}
    for statement in tree.body:
        if isinstance(statement, ast.Import):
            for imported in statement.names:
                result[imported.asname or imported.name.split(".", 1)[0]] = (
                    imported.name if imported.asname else imported.name.split(".", 1)[0]
                )
        elif isinstance(statement, ast.ImportFrom) and statement.level == 0 and statement.module:
            for imported in statement.names:
                if imported.name != "*":
                    result[imported.asname or imported.name] = f"{statement.module}.{imported.name}"
    return result


def _dotted(node: ast.AST | None, aliases: dict[str, str] | None = None) -> str | None:
    if isinstance(node, ast.Name):
        return (aliases or {}).get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value, aliases)
        return f"{base}.{node.attr}" if base else None
    return None


def _assignment(statement: ast.stmt) -> Iterator[tuple[str, ast.AST]]:
    if isinstance(statement, ast.Assign):
        for target in statement.targets:
            if isinstance(target, ast.Name):
                yield target.id, statement.value
    elif isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name) and statement.value:
        yield statement.target.id, statement.value


def _base_kind(base_name: str) -> str | None:
    parts = base_name.rsplit(".", 1)
    if len(parts) == 2 and parts[0] in {"odoo.models", "odoo.orm.models", "odoo.orm.models_transient", "odoo.orm"}:
        return MODEL_BASES.get(parts[1])
    return None


def _field_type(call: ast.Call, aliases: dict[str, str]) -> str | None:
    name = _dotted(call.func, aliases) or ""
    prefix, _, field_type = name.rpartition(".")
    if prefix in {"odoo.fields", "odoo.orm.fields", "odoo.orm.fields_relational"} and field_type[:1].isupper():
        return field_type
    return None


def _flags(node: ast.AST) -> object:
    scalar = _scalar(node)
    return scalar if type(scalar) in {bool, int, type(None)} else _shape(node)


def _field_options(call: ast.Call, field_type: str, aliases: dict[str, str]) -> dict:
    result = {"field_type": field_type}
    by_name = {keyword.arg: keyword.value for keyword in call.keywords if keyword.arg}
    if field_type in {"Many2one", "One2many", "Many2many"}:
        first = call.args[0] if call.args else None
        comodel = by_name.get("comodel_name", first)
        if name := identifier(_scalar(comodel)):
            result["comodel"] = name
        elif comodel is not None:
            result["comodel_declaration"] = _shape(comodel)
        if field_type == "One2many":
            inverse = by_name.get("inverse_name", call.args[1] if len(call.args) > 1 else None)
            if name := identifier(_scalar(inverse)):
                result["inverse_name"] = name
    for key in sorted(FIELD_OPTIONS.intersection(by_name)):
        node = by_name[key]
        if key in {"related", "compute", "inverse", "search"}:
            result[key] = identifier(_scalar(node)) or identifier(_dotted(node, aliases)) or _shape(node)
        elif key == "groups":
            scalar = _literal_text(node)
            result[key] = [group for part in scalar.split(",") if (group := identifier(part.strip()))] if scalar else _shape(node)
        elif key == "domain":
            literal = _literal_text(node)
            if literal:
                result[key] = _literal_domain(literal)
            else:
                result[key] = domain_descriptor(node) if isinstance(node, (ast.List, ast.Tuple)) else _flags(node)
        else:
            result[key] = _flags(node)
    if any(keyword.arg is None for keyword in call.keywords):
        result["dynamic_keywords"] = True
    return result


def _literal_domain(value: str) -> dict:
    if len(value) <= 2048:
        try:
            return domain_descriptor(ast.parse(value.strip(), mode="eval").body)
        except (SyntaxError, ValueError, RecursionError):
            pass
    return {"kind": "unresolved"}


def _signature(method: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = method.args
    names = []
    positionals = [*args.posonlyargs, *args.args]
    first_default = len(positionals) - len(args.defaults)
    for index, arg in enumerate(positionals):
        names.append(arg.arg + ("=..." if index >= first_default else ""))
        if index + 1 == len(args.posonlyargs):
            names.append("/")
    if args.vararg:
        names.append("*" + args.vararg.arg)
    elif args.kwonlyargs:
        names.append("*")
    names.extend(arg.arg + ("=..." if default is not None else "") for arg, default in zip(args.kwonlyargs, args.kw_defaults))
    if args.kwarg:
        names.append("**" + args.kwarg.arg)
    return f"({', '.join(names)})"


def _method_walk(method: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[ast.AST]:
    pending: list[ast.AST] = list(reversed(method.body))
    while pending:
        current = pending.pop()
        yield current
        if not isinstance(current, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            pending.extend(reversed(list(ast.iter_child_nodes(current))))


def _model_reference(node: ast.Subscript) -> str | None:
    if isinstance(node.value, ast.Name) and node.value.id == "env":
        return identifier(_scalar(node.slice))
    if isinstance(node.value, ast.Attribute) and node.value.attr == "env":
        return identifier(_scalar(node.slice))
    return None


def _method_metadata(method: ast.FunctionDef | ast.AsyncFunctionDef, aliases: dict[str, str]) -> dict:
    decorators, dependencies, contexts, constrained = [], set(), set(), set()
    for raw in method.decorator_list:
        name = _dotted(raw.func if isinstance(raw, ast.Call) else raw, aliases)
        name = identifier(name)
        if not name:
            continue
        decorators.append(name)
        if isinstance(raw, ast.Call):
            field_names = {field for arg in raw.args if (field := identifier(_scalar(arg)))}
            if name in {"odoo.api.depends", "odoo.orm.decorators.depends", "odoo.api.onchange", "odoo.orm.decorators.onchange"}:
                dependencies.update(field_names)
            elif name in {"odoo.api.depends_context", "odoo.orm.decorators.depends_context"}:
                contexts.update(field_names)
            elif name in {"odoo.api.constrains", "odoo.orm.decorators.constrains"}:
                constrained.update(field_names)
    supers, calls, models, fields, method_attrs = set(), set(), set(), set(), set()
    for node in _method_walk(method):
        if isinstance(node, ast.Subscript) and (name := _model_reference(node)):
            models.add(name)
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id in {"self", "cls"}):
            fields.add(node.attr)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            calls.add(node.func.attr)
            receiver = node.func.value
            if isinstance(receiver, ast.Call) and _dotted(receiver.func) == "super":
                supers.add(node.func.attr)
            if isinstance(receiver, ast.Name) and receiver.id in {"self", "cls"}:
                method_attrs.add(node.func.attr)
    return {
        "signature": _signature(method), "decorators": decorators,
        "dependencies": sorted(dependencies), "context_dependencies": sorted(contexts),
        "constrained_fields": sorted(constrained), "super_calls": sorted(supers),
        "references": {"models": sorted(models), "calls": sorted(calls), "fields": sorted(fields - method_attrs)},
    }


def _inheritance(model: str, parents: list[str], delegates: dict[str, str]) -> str:
    if model in parents:
        return "extension"
    if parents:
        return "classical"
    if delegates:
        return "delegation"
    return "definition"


def _model_declarations(assignments: dict[str, ast.AST]) -> tuple[str | None, dict]:
    parents = _names(assignments.get("_inherit"))
    delegate_nodes = _dict(assignments.get("_inherits"))
    delegates = {
        model: field
        for model, value in delegate_nodes.items()
        if identifier(model) and (field := identifier(_scalar(value)))
    }
    model = identifier(_scalar(assignments.get("_name")))
    if "_name" not in assignments and len(parents) == 1:
        model = parents[0]
    payload: dict = {"inherits": parents, "delegates": delegates}
    if model:
        payload["inheritance"] = _inheritance(model, parents, delegates)
    unresolved = {}
    for key in {"_name", "_inherit", "_inherits"}.intersection(assignments):
        node = assignments[key]
        if (
            (key == "_name" and model is None)
            or (key == "_inherit" and len(parents) != len(_nodes_or_scalar(node)))
            or (key == "_inherits" and (not isinstance(node, ast.Dict) or len(delegates) != len(node.keys)))
        ):
            unresolved[key] = _shape(node)
    for key in ("_description", "_order", "_rec_name", "_auto"):
        if key not in assignments:
            continue
        node = assignments[key]
        scalar = _scalar(node)
        if key == "_auto" and type(scalar) is bool:
            payload[key] = scalar
        elif key in {"_description", "_order"} and (label := public_label(scalar, 200)):
            payload[key] = label
        elif key == "_rec_name" and (name := identifier(scalar)):
            payload[key] = name
        else:
            unresolved[key] = _shape(node)
    if unresolved:
        payload["unresolved"] = unresolved
    return model, payload


def _record_constraints(name: str, value: ast.AST, model: str, aliases: dict[str, str]) -> Iterator[dict]:
    if name in {"_sql_constraints", "_constraints"}:
        for item in _sequence(value) or []:
            components = _sequence(item) or []
            if components and (constraint := identifier(_scalar(components[0]))):
                yield _entry("constraint", constraint, item, model=model, constraint_type=name)
    elif isinstance(value, ast.Call):
        qualified = _dotted(value.func, aliases)
        if qualified in {
            "odoo.models.Constraint", "odoo.models.UniqueIndex", "odoo.orm.table_objects.Constraint",
            "odoo.orm.table_objects.UniqueIndex", "odoo.orm.models.Constraint",
        }:
            yield _entry("constraint", name, value, model=model, constraint_type=qualified.rsplit(".", 1)[-1])


def parse_python(path: str, data: bytes) -> tuple[list[dict], list[dict]]:
    tree, diagnostics = _parse(data, "python_syntax")
    if tree is None:
        return [], diagnostics
    aliases = _aliases(tree)
    rows = []
    test_file = "tests" in PurePosixPath(path).parts or PurePosixPath(path).name.startswith("test_")
    for statement in tree.body:
        if test_file and isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)) and statement.name.startswith("test"):
            rows.append(_entry("test", statement.name, statement, **_method_metadata(statement, aliases)))
        if not isinstance(statement, ast.ClassDef):
            continue
        bases = [name for base in statement.bases if (name := identifier(_dotted(base, aliases)))]
        assignments = dict(pair for member in statement.body for pair in _assignment(member))
        model_type = next((kind for base in bases if (kind := _base_kind(base))), None)
        is_model = bool(model_type or {"_name", "_inherit", "_inherits"}.intersection(assignments))
        model, model_values = _model_declarations(assignments) if is_model else (None, {})
        rows.append(_entry("class", statement.name, statement, model=model, bases=bases))
        if model:
            rows.append(_entry(
                "model", model, statement, model=model, class_name=statement.name, model_type=model_type, **model_values,
            ))
        elif is_model and {"_name", "_inherit", "_inherits"}.intersection(assignments):
            diagnostics.append(diagnostic("model_unresolved", "An Odoo model target could not be resolved.", statement.lineno))
        if model:
            for name, value in assignments.items():
                if isinstance(value, ast.Call) and (field_type := _field_type(value, aliases)):
                    rows.append(_entry("field", name, value, model=model, **_field_options(value, field_type, aliases)))
                rows.extend(_record_constraints(name, value, model, aliases))
        for member in statement.body:
            if not isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            metadata = _method_metadata(member, aliases)
            kind = "test" if test_file and member.name.startswith("test") else "method"
            rows.append(_entry(kind, member.name, member, model=model, class_name=statement.name, **metadata))
            for raw in member.decorator_list:
                name = identifier(_dotted(raw.func if isinstance(raw, ast.Call) else raw, aliases))
                if name:
                    rows.append(_entry("decorator", name, raw, model=model, method=member.name))
            if model and set(metadata["decorators"]).intersection({"odoo.api.constrains", "odoo.orm.decorators.constrains"}):
                rows.append(_entry("constraint", member.name, member, model=model, fields=metadata["constrained_fields"]))
    return rows, diagnostics
