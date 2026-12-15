"""Static Odoo relationships and feature analysis over authorized entity rows."""

import hashlib
import re
from collections import defaultdict, deque
from dataclasses import dataclass, field

from .input_validation import require_shape
from .rules import valid_path, valid_series
from .selection import path_matches

LIMITATIONS = (
    "Static declarations and potential relationships only. The runtime registry, installed modules, "
    "effective permissions, composed views, and method resolution order are unknown."
)
LOOKUP_KINDS = {
    "module", "model", "field", "method", "view", "action", "menu", "group", "rule",
    "access", "xmlid", "template", "test", "asset", "component", "service", "registry", "patch",
}
XML_KINDS = {"xmlid", "view", "action", "menu", "group", "rule", "access", "template"}
EVIDENCE_KEYS = (
    "project", "source", "origin", "module", "path", "line_start", "line_end", "revision",
    "dirty", "fingerprint", "parser", "confidence", "freshness", "stale",
)
SAFE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:/-]*")
DEPTH_LIMIT = 12


def _names(value) -> list[str]:
    if isinstance(value, str):
        return [value] if SAFE_NAME.fullmatch(value) else []
    if isinstance(value, (list, tuple)):
        return [name for name in value if isinstance(name, str) and SAFE_NAME.fullmatch(name)]
    return []


def _name(value) -> str:
    return next(iter(_names(value)), "")


def _origin(row: dict) -> str:
    evidence = row.get("evidence", {})
    return _name(evidence.get("origin") or row.get("origin") or evidence.get("source") or row.get("source"))


def _evidence(row: dict) -> dict:
    supplied = row.get("evidence") or {}
    result = {}
    for key in EVIDENCE_KEYS:
        value = supplied.get(key, row.get(key))
        if key == "path":
            if valid_path(value):
                result[key] = value
        elif key in {"line_start", "line_end"}:
            if type(value) is int and value > 0:
                result[key] = value
        elif key in {"dirty", "stale"}:
            if isinstance(value, bool):
                result[key] = value
        elif _name(value):
            result[key] = value
    name = _name(row.get("name"))
    if name:
        result["symbol"] = name
    return result


def _record(row: dict) -> dict:
    result = {"kind": row.get("kind", ""), "name": _name(row.get("name")), "evidence": _evidence(row)}
    for key in ("module", "model", "xml_id", "inheritance", "comodel", "class", "class_name", "origin", "source"):
        value = _name(row.get(key))
        if value:
            result[key] = value
    return result


def _sort_key(row: dict) -> tuple:
    evidence = _evidence(row)
    return (
        str(row.get("kind", "")), _name(row.get("model")), _name(row.get("name")),
        evidence.get("source", ""), evidence.get("module", ""), evidence.get("path", ""),
        evidence.get("line_start", 0),
    )


def _member(model: str, symbol: str) -> str:
    return symbol if symbol.startswith(f"{model}.") else f"{model}.{symbol}"


def _xml_id(value: str, module: str) -> str:
    return value if "." in value or not module else f"{module}.{value}"


def _target(kind: str, name: str) -> str:
    return f"{kind}:{name}"


def _entity_key(row: dict) -> str:
    kind = row.get("kind")
    module = _name(row.get("module"))
    model = _name(row.get("model"))
    name = _name(row.get("name"))
    if kind == "model":
        name = model or name
    elif kind in {"field", "method"}:
        if not model or not name:
            return ""
        name = _member(model, name)
    elif kind in XML_KINDS:
        external = _name(row.get("xml_id")) or name
        name = _xml_id(external, module) if external else ""
    elif kind == "asset":
        name = _name(row.get("bundle")) or name
    elif kind in {"test", "component", "service", "registry", "patch"} and module:
        name = _member(module, name) if name else ""
    return _target(kind, name) if kind in LOOKUP_KINDS and name else ""


def _method_record(row: dict) -> dict:
    return {
        **_record(row),
        "decorators": _names(row.get("decorators")),
        "dependencies": _names(row.get("dependencies")),
        "super_calls": _names(row.get("super_calls")),
        "referenced_models": _names((row.get("references") or {}).get("models")),
    }


def _field_record(row: dict) -> dict:
    result = _record(row)
    for key in ("field_type", "related", "compute", "inverse", "search"):
        value = _name(row.get(key))
        if value:
            result[key] = value
    for key in ("required", "readonly", "store", "company_dependent"):
        if isinstance(row.get(key), bool):
            result[key] = row[key]
    return result


def _coalesce_evidence(items: list[dict]) -> list[dict]:
    unique = {tuple(sorted(item.items())): item for item in items if item}
    return [unique[key] for key in sorted(unique, key=repr)]


def _ancestors(transitions: dict[str, set[str]], start: str) -> set[str]:
    seen = {start}
    pending = deque(sorted(transitions.get(start, ())))
    while pending:
        node = pending.popleft()
        if node not in seen:
            seen.add(node)
            pending.extend(sorted(transitions.get(node, ())))
    seen.remove(start)
    return seen


@dataclass
class SourceGraph:
    nodes: dict[str, dict] = field(default_factory=dict)
    edges: dict[tuple[str, str, str, str], list[dict]] = field(default_factory=dict)
    diagnostics: list[dict] = field(default_factory=list)

    def node(self, key: str, row: dict | None = None, *, label: str | None = None) -> None:
        if not key:
            return
        kind, _, name = key.partition(":")
        node = self.nodes.setdefault(key, {
            "id": key, "kind": kind, "name": label or name, "resolved": False, "evidence": [],
        })
        if row is not None:
            node["resolved"] = True
            node["evidence"].append(_evidence(row))

    def link(self, source: str, target: str, kind: str, row: dict, status: str = "declared") -> None:
        if not source or not target:
            return
        self.node(source)
        self.node(target)
        self.edges.setdefault((source, target, kind, status), []).append(_evidence(row))

    def diagnostic(self, key: str, row: dict, detail: str) -> None:
        self.diagnostics.append({"entity": key, "evidence": _evidence(row), "detail": detail})

    def resolve(self, value: str) -> list[str]:
        if value in self.nodes:
            return [value]
        if ":" in value:
            return []
        matches = [
            key for key, item in self.nodes.items()
            if item["name"] == value and item["kind"] != "method_declaration"
        ]
        return sorted(matches)

    def walk(self, value: str, depth: int, direction: str) -> dict:
        roots = self.resolve(value)
        neighbors = defaultdict(list)
        for edge in self.edges:
            source, target, _, _ = edge
            if direction in {"forward", "both"}:
                neighbors[source].append((target, edge))
            if direction in {"reverse", "both"}:
                neighbors[target].append((source, edge))

        queue = deque(roots)
        distances = dict.fromkeys(roots, 0)
        traversed = set()
        while queue:
            node = queue.popleft()
            if distances[node] >= depth:
                continue
            for neighbor, edge in sorted(neighbors.get(node, ())):
                traversed.add(edge)
                if neighbor not in distances:
                    distances[neighbor] = distances[node] + 1
                    queue.append(neighbor)

        nodes = []
        for key in sorted(distances, key=lambda key: (distances[key], key)):
            node = self.nodes[key]
            nodes.append({**node, "depth": distances[key], "evidence": _coalesce_evidence(node["evidence"])})
        edges = [
            {"source": source, "target": target, "type": kind,
             "status": status if self.nodes[target]["resolved"] else "unresolved",
             "evidence": _coalesce_evidence(self.edges[source, target, kind, status])}
            for source, target, kind, status in sorted(traversed)
        ]
        return {
            "target": value, "targets": roots, "depth": depth, "direction": direction,
            "found": any(self.nodes[key]["resolved"] for key in roots), "ambiguous_target": len(roots) > 1,
            "nodes": nodes, "edges": edges,
            "unresolved": [edge for edge in edges if edge["status"] == "unresolved"] + [
                item for item in self.diagnostics if item["entity"] in distances
            ],
            "runtime_resolution": "UNKNOWN", "limitations": [LIMITATIONS],
        }


def _model_links(graph: SourceGraph, key: str, row: dict, module: str, lineage: dict) -> None:
    model = key.partition(":")[2]
    mode = str(row.get("inheritance", "")).casefold()
    parents = _names(row.get("inherits"))
    extends = mode in {"extension", "extend"} or (model in parents and mode != "classical")
    if module:
        graph.link(_target("module", module), key, "MODULE_EXTENDS_MODEL" if extends else "MODULE_DEFINES_MODEL", row)
    for parent in parents:
        if parent != model:
            lineage[model].add(parent)
            graph.link(key, _target("model", parent), "MODEL_INHERITS_MODEL", row)
    delegates = row.get("delegates") or {}
    for parent in sorted(delegates if isinstance(delegates, dict) else _names(delegates)):
        if _name(parent) and parent != model:
            graph.link(key, _target("model", parent), "MODEL_DELEGATES_TO_MODEL", row)


def _xml_links(graph: SourceGraph, key: str, row: dict, module: str, model: str) -> None:
    kind = row["kind"]
    ext_id = _name(row.get("xml_id") or row.get("name"))
    if kind != "xmlid" and ext_id:
        alias = _target("xmlid", _xml_id(ext_id, module))
        graph.node(alias, row)
        graph.link(alias, key, "XML_ID_IDENTIFIES_ENTITY", row)
    parent = _name(row.get("parent"))
    if parent and kind in {"view", "menu", "template"}:
        graph.link(key, _target(kind, _xml_id(parent, module)), f"{kind.upper()}_INHERITS_{kind.upper()}", row)
    if kind == "view":
        if model:
            graph.link(key, _target("model", model), "VIEW_REFERENCES_MODEL", row)
            for field in _names(row.get("fields")):
                graph.link(key, _target("field", _member(model, field)), "VIEW_REFERENCES_FIELD", row)
        elif row.get("fields") or row.get("buttons"):
            graph.diagnostic(key, row, "View model not resolved. Field and object-button targets may depend on its parent.")
        for button in row.get("buttons") or []:
            if not isinstance(button, dict):
                continue
            name = _name(button.get("name"))
            if button.get("type") == "object" and model and name:
                graph.link(key, _target("method", _member(model, name)), "BUTTON_CALLS_METHOD", row)
            if button.get("type") == "action" and _name(button.get("ref")):
                graph.link(key, _target("action", _xml_id(button["ref"], module)), "BUTTON_CALLS_ACTION", row)
    if kind == "action" and model:
        relationship = "ACTION_OPENS_MODEL" if row.get("action_type") in {"ir.actions.act_window", "window", None} else "ACTION_REFERENCES_MODEL"
        graph.link(key, _target("model", model), relationship, row)
    if kind == "action":
        for field_name, target_type, relationship in (
            ("view", "view", "ACTION_USES_VIEW"), ("template", "template", "ACTION_USES_TEMPLATE"),
        ):
            if _name(row.get(field_name)):
                graph.link(key, _target(target_type, _xml_id(row[field_name], module)), relationship, row)
    if kind == "menu" and _name(row.get("action")):
        graph.link(key, _target("action", _xml_id(row["action"], module)), "MENU_REFERENCES_ACTION", row)
    if kind in {"rule", "access"} and model:
        graph.link(key, _target("model", model), "RULE_APPLIES_TO_MODEL" if kind == "rule" else "ACCESS_APPLIES_TO_MODEL", row)
    if kind == "group":
        for group in _names(row.get("implied_groups")):
            graph.link(key, _target("group", _xml_id(group, module)), "GROUP_IMPLIES_GROUP", row)
    groups = _names(row.get("groups")) + _names(row.get("group"))
    for group in groups:
        graph.link(key, _target("group", _xml_id(group, module)), "DECLARATION_REFERENCES_GROUP", row)


def _referenced_method(call: str, model: str) -> str:
    if call.startswith("self.") and model and call.count(".") == 1:
        return _member(model, call.partition(".")[2])
    return call if call.count(".") >= 2 and not call.startswith(("self.", "super.", "env.")) else ""


def _called_methods(graph: SourceGraph, key: str, row: dict, model: str, *, test: bool = False) -> None:
    references = row.get("references") or {}
    referenced_models = _names(references.get("models"))
    for target in referenced_models:
        graph.link(key, _target("model", target), "TEST_REFERENCES_MODEL" if test else "METHOD_REFERENCES_MODEL", row)
    for call in _names(references.get("calls")):
        qualified = _referenced_method(call, model)
        targets = [qualified] if qualified else []
        if "." not in call:
            targets.extend(_member(owner, call) for owner in sorted(set(referenced_models + ([model] if model else []))))
        for target in targets:
            if _target("method", target) in graph.nodes:
                graph.link(key, _target("method", target), "TEST_REFERENCES_METHOD" if test else "METHOD_MAY_CALL_METHOD", row, "potential")
    if model:
        for name in _names(references.get("fields")):
            field_key = _target("field", _member(model, name))
            if field_key in graph.nodes:
                graph.link(key, field_key, "TEST_REFERENCES_FIELD" if test else "METHOD_REFERENCES_FIELD", row, "potential")


def _method_links(graph: SourceGraph, declarations: dict, modules: dict, models: dict) -> None:
    by_method = defaultdict(list)
    for key, row in declarations.items():
        model = _name(row.get("model"))
        name = _name(row.get("name")).rsplit(".", 1)[-1]
        by_method[model, name].append((key, row))

    module_ancestors = {name: _ancestors(modules, name) for name in modules}
    model_ancestors = {name: _ancestors(models, name) for name in models}
    for key, row in declarations.items():
        model, module = _name(row.get("model")), _name(row.get("module"))
        name = _name(row.get("name")).rsplit(".", 1)[-1]
        alternatives = module_ancestors.get(module, set())
        parents = model_ancestors.get(model, set())

        def candidates(method: str, *, parents=parents, model=model, key=key, alternatives=alternatives):
            for owner in sorted(parents | {model}):
                for destination, other in by_method.get((owner, method), ()):
                    other_module = _name(other.get("module"))
                    if destination != key and (owner in parents or other_module in alternatives):
                        yield destination

        for destination in candidates(name):
            graph.link(key, destination, "METHOD_OVERRIDES_METHOD", row, "potential")
        for method in _names(row.get("super_calls")):
            method = method.rsplit(".", 1)[-1]
            targets = list(candidates(method))
            if not targets:
                graph.link(key, _target("method", _member(model, method)), "METHOD_CALLS_SUPER", row, "unresolved")
            for target in targets:
                graph.link(key, target, "METHOD_CALLS_SUPER", row, "potential")
        _called_methods(graph, key, row, model)


def _asset_links(graph: SourceGraph, rows: list[dict]) -> None:
    components = defaultdict(list)
    for row in rows:
        if row.get("kind") != "component":
            continue
        path = _evidence(row).get("path", "")
        module = _name(row.get("module"))
        tail = path.partition(f"{module}/")[2] if module else ""
        if tail:
            components[module].append((f"{module}/{tail}", _entity_key(row)))
    for row in rows:
        if row.get("kind") != "asset":
            continue
        pattern = row.get("asset_path") or row.get("path_pattern") or row.get("asset") or row.get("asset_value")
        if not pattern and "evidence" not in row:
            pattern = row.get("path")
        if not valid_path(pattern, glob=True) or row.get("directive") in {"remove", "include"}:
            continue
        for path, key in components.get(pattern.split("/")[0], ()):
            if path_matches(path, pattern):
                graph.link(_entity_key(row), key, "ASSET_CONTAINS_COMPONENT", row, "potential")


def _model_xml_refs(rows: list[dict]) -> dict[str, set[str]]:
    result = defaultdict(set)
    for row in rows:
        if row.get("kind") != "model":
            continue
        model = _name(row.get("model") or row.get("name"))
        if model:
            result[f"model_{model.replace('.', '_')}"].add(model)
    return result


def _possible_models(row: dict, model_refs: dict[str, set[str]]) -> set[str]:
    reference = _name(row.get("model_ref"))
    return model_refs.get(reference.rsplit(".", 1)[-1], set()) if reference else set()


def _make_graph(rows: list[dict]) -> SourceGraph:
    result = SourceGraph()
    ordered = sorted(rows, key=_sort_key)
    declarations = {}
    dependencies = defaultdict(set)
    lineage = defaultdict(set)
    model_refs = _model_xml_refs(ordered)
    for row in ordered:
        result.node(_entity_key(row), row)

    for row in ordered:
        key = _entity_key(row)
        if not key:
            continue
        kind = row["kind"]
        model, module = _name(row.get("model")), _name(row.get("module"))
        if row.get("unresolved") or row.get("dynamic") or row.get("unresolved_refs"):
            result.diagnostic(key, row, "The parser reported unresolved or dynamic declaration data.")
        if kind == "module":
            owner = key.partition(":")[2]
            for dependency in _names(row.get("depends")):
                dependencies[owner].add(dependency)
                result.link(key, _target("module", dependency), "MODULE_DEPENDS_ON", row)
        elif kind == "model":
            _model_links(result, key, row, module, lineage)
        elif kind in {"field", "method"}:
            result.link(_target("model", model), key, f"MODEL_HAS_{kind.upper()}", row)
            if kind == "field" and _name(row.get("comodel")):
                result.link(key, _target("model", row["comodel"]), "FIELD_REFERENCES_MODEL", row)
            if kind == "method":
                fingerprint = hashlib.sha256(repr(_sort_key(row)).encode()).hexdigest()[:16]
                declaration = _target("method_declaration", fingerprint)
                result.node(declaration, row, label=key.partition(":")[2])
                result.link(key, declaration, "METHOD_DECLARED_AT", row)
                declarations[declaration] = row
        elif kind in XML_KINDS:
            _xml_links(result, key, row, module, model)
            if not model and kind in {"access", "rule", "action"} and row.get("model_ref"):
                possibilities = _possible_models(row, model_refs)
                relationship = {"access": "ACCESS_APPLIES_TO_MODEL", "rule": "RULE_APPLIES_TO_MODEL",
                                "action": "ACTION_REFERENCES_MODEL"}[kind]
                for candidate in sorted(possibilities):
                    result.link(key, _target("model", candidate), relationship, row, "potential")
                result.diagnostic(key, row, "Model external ID is a potential match. Check the effective target registry.")
        elif kind == "component" and _name(row.get("template")):
            result.link(key, _target("template", _xml_id(row["template"], module)), "COMPONENT_USES_TEMPLATE", row, "potential")
        elif kind == "test":
            if module:
                result.link(_target("module", module), key, "MODULE_CONTAINS_TEST", row)
            _called_methods(result, key, row, model, test=True)
    _method_links(result, declarations, dependencies, lineage)
    _asset_links(result, ordered)
    return result


def _check_depth(depth: int) -> None:
    if type(depth) is not int or not 0 <= depth <= DEPTH_LIMIT:
        raise ValueError(f"depth must be an integer from 0 through {DEPTH_LIMIT}")


def graph(rows: list[dict], target: str, *, depth: int = 2, direction: str = "both") -> dict:
    """Walk indexed relationships in either direction without resolving runtime behavior."""
    _check_depth(depth)
    if not _name(target) or direction not in {"forward", "reverse", "both"}:
        raise ValueError("expected an entity identifier and direction forward, reverse, or both")
    return _make_graph(rows).walk(target, depth, direction)


def mermaid(result: dict) -> str:
    """Render portable graph output with generated Mermaid node identifiers."""
    lines = ["flowchart LR"]
    identifiers = {}
    for number, node in enumerate(result["nodes"]):
        identifier = f"n{number}"
        identifiers[node["id"]] = identifier
        label = re.sub(r"[^A-Za-z0-9_ .:/-]", " ", f"{node['kind']}: {node['name']}")
        lines.append(f'    {identifier}["{label}"]')
    for edge in result["edges"]:
        source, target = identifiers[edge["source"]], identifiers[edge["target"]]
        label = re.sub(r"[^A-Z_]", "", edge["type"])
        arrow = "-->" if edge["status"] == "declared" else "-.->"
        lines.append(f'    {source} {arrow}|{label}| {target}')
    return "\n".join(lines)


def _conflicts(method_rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in method_rows:
        groups[_name(row.get("model")), _name(row.get("name")).rsplit(".", 1)[-1]].append(row)
    result = []
    for (model, method), group in sorted(groups.items()):
        if len(group) > 1:
            result.append({
                "method": _member(model, method), "status": "POTENTIAL",
                "reason": "Multiple indexed declarations. Compare module dependencies and verify runtime resolution.",
                "declarations": [_method_record(item) for item in sorted(group, key=_sort_key)],
            })
    return result


def trace_model(rows: list[dict], model: str, method: str | None = None) -> dict:
    """Return declarations and override candidates for one logical Odoo model."""
    if not _name(model) or (method is not None and not _name(method)):
        raise ValueError("expected model and optional method identifiers")
    method_name = method.rsplit(".", 1)[-1] if method else None
    model_rows = [row for row in sorted(rows, key=_sort_key) if _name(row.get("model")) == model]
    declarations, extensions, fields, methods = [], [], [], []
    for row in model_rows:
        kind = row["kind"]
        if kind == "model":
            parents = _names(row.get("inherits"))
            delegates = row.get("delegates")
            entry = {**_record(row), "inherits": parents, "delegates": delegates if isinstance(delegates, dict) else {}}
            if row.get("inheritance") in {"extension", "extend"} or model in parents:
                extensions.append(entry)
            else:
                declarations.append(entry)
        elif kind == "field":
            fields.append(_field_record(row))
        elif kind == "method" and (not method_name or row["name"].rsplit(".", 1)[-1] == method_name):
            methods.append(row)
    graph_result = graph(rows, _target("method", _member(model, method_name)) if method_name else _target("model", model), depth=3)
    method_keys = {_entity_key(row) for row in methods}
    declaration_links = [
        edge for edge in graph_result["edges"]
        if edge["type"] == "METHOD_DECLARED_AT" and edge["source"] in method_keys
    ]
    declaration_keys = {edge["target"] for edge in declaration_links}
    overrides = declaration_links + [
        edge for edge in graph_result["edges"]
        if edge["source"] in declaration_keys and edge["type"] in {"METHOD_OVERRIDES_METHOD", "METHOD_CALLS_SUPER"}
    ]
    modules = sorted({_evidence(row).get("module") for row in model_rows if _evidence(row).get("module")})
    return {
        "model": model, "method": method_name, "declarations": declarations, "extensions": extensions,
        "contributors": modules, "modules": modules, "fields": fields,
        "methods": [_method_record(row) for row in methods], "overrides": overrides,
        "relationships": graph_result["edges"], "unresolved": graph_result["unresolved"],
        "potential_conflicts": _conflicts(methods), "runtime_mro": "UNKNOWN", "limitations": [LIMITATIONS],
    }


def dependencies(rows: list[dict], module: str, *, depth: int = 2) -> dict:
    """Return a bounded module dependency tree, missing declarations, and cycle paths."""
    _check_depth(depth)
    if not _name(module):
        raise ValueError("expected a module technical name")
    module_rows = [row for row in rows if row.get("kind") == "module"]
    by_module = defaultdict(list)
    for row in sorted(module_rows, key=_sort_key):
        by_module[_name(row.get("name"))].append(row)
    missing, cycles, seen = set(), set(), set()

    def tree(name: str, trail: tuple[str, ...], remaining: int) -> dict:
        entries = by_module.get(name, [])
        node = {"module": name, "resolved": bool(entries), "dependencies": [],
                "evidence": _coalesce_evidence([_evidence(row) for row in entries])}
        if not entries:
            missing.add(name)
            return node
        if name in trail:
            cycles.add((*trail[trail.index(name):], name))
            node["cycle"] = True
            return node
        names = sorted({dep for row in entries for dep in _names(row.get("depends"))})
        if entries and len(entries) > 1:
            node["ambiguous"] = True
        if remaining == 0 and names:
            node["truncated"] = True
            return node
        key = (name, remaining)
        if key in seen:
            node["shared"] = True
            return node
        seen.add(key)
        node["dependencies"] = [tree(dep, (*trail, name), remaining - 1) for dep in names]
        return node

    root = tree(module, (), depth)
    return {
        "module": module, "tree": root, "direct": sorted({
            dep for row in by_module.get(module, []) for dep in _names(row.get("depends"))
        }), "missing": sorted(missing), "cycles": [list(cycle) for cycle in sorted(cycles)],
        "limitations": [LIMITATIONS],
    }


def security(rows: list[dict], model: str) -> dict:
    """Return only declaration-level permissions and related groups."""
    if not _name(model):
        raise ValueError("expected a model identifier")
    indexed = sorted(rows, key=_sort_key)
    model_refs = _model_xml_refs(indexed)
    declarations = {"access": [], "rule": [], "group": []}
    related_groups = set()
    for row in indexed:
        kind = row.get("kind")
        if kind not in {"access", "rule"}:
            continue
        direct = row.get("model") == model
        if not direct and (row.get("model") or model not in _possible_models(row, model_refs)):
            continue
        module = _name(row.get("module"))
        groups = sorted({_xml_id(group, module) for group in _names(row.get("group")) + _names(row.get("groups"))})
        related_groups.update(groups)
        declarations[kind].append({
            **_record(row), "groups": groups, "permissions": row.get("permissions", row.get("operations")),
            **{key: row[key] for key in ("record_model", "declaration_name", "model_ref", "operation",
                                        "operations", "restriction", "domain", "unresolved_refs") if key in row},
            "model_binding": "declared" if direct else "potential_external_id",
        })
    indexed_groups = {
        _entity_key(row).partition(":")[2]: row for row in indexed if row.get("kind") == "group"
    }
    seen = set()
    pending = deque(sorted(related_groups))
    while pending:
        key = pending.popleft()
        if key in seen:
            continue
        seen.add(key)
        if key in indexed_groups:
            row = indexed_groups[key]
            implied = sorted({
                _xml_id(group, _name(row.get("module"))) for group in _names(row.get("implied_groups"))
            })
            declarations["group"].append({**_record(row), "implied_groups": implied})
            pending.extend(implied)
    return {
        "model": model, "access": declarations["access"], "access_controls": declarations["access"],
        "rules": declarations["rule"], "groups": declarations["group"],
        "missing_group_declarations": sorted(seen - indexed_groups.keys()),
        "effective_permissions": "UNKNOWN", "potential_effective_permissions": "UNKNOWN",
        "runtime_verified": False, "limitations": [LIMITATIONS],
    }


def impact(rows: list[dict], target: str, *, depth: int = 2) -> dict:
    """Estimate source impact through indexed and potential relationships."""
    related = graph(rows, target, depth=depth)
    direct = [node for node in related["nodes"] if node["depth"] == 1]
    indirect = [node for node in related["nodes"] if node["depth"] > 1]
    affected = sorted({
        module for node in related["nodes"] for module in (
            [node["name"]] if node["kind"] == "module" else [
                evidence.get("module") for evidence in node["evidence"]
            ]
        ) if module
    })
    touched = {node["name"] for node in related["nodes"] if node["kind"] == "method"}
    candidates = [
        row for row in rows if row.get("kind") == "method" and
        _member(_name(row.get("model")), _name(row.get("name"))) in touched
    ]
    tests = [node for node in related["nodes"] if node["kind"] == "test"]
    return {
        "target": target, "found": related["found"], "direct": direct, "indirect": indirect,
        "affected_modules": affected, "potential_conflicts": _conflicts(candidates),
        "existing_test_candidates": tests,
        "suggested_regression_tests": [
            "Exercise the ordinary entry point and both successful and rejected outcomes.",
            "Check group and company boundaries when access declarations or authorization may be affected.",
            "Run relevant existing tests on the verified target and check extension behavior on a disposable database.",
        ],
        "relationships": related["edges"], "unresolved": related["unresolved"],
        "runtime_resolution": "UNKNOWN", "limitations": related["limitations"],
    }


PURCHASE_APPROVAL_TERMS = ("purchase", "approval", "threshold", "amount")
FEATURE_ALIASES = {
    "purchase approval": PURCHASE_APPROVAL_TERMS,
    "purchase approval by amount": PURCHASE_APPROVAL_TERMS,
    "purchase approval based on amount": PURCHASE_APPROVAL_TERMS,
    "purchase order approval based on total amount": PURCHASE_APPROVAL_TERMS,
    "po approval": PURCHASE_APPROVAL_TERMS,
    "ဝယ်ယူမှု အတည်ပြုခြင်း": PURCHASE_APPROVAL_TERMS,
    "ဝယ်ယူမှု အတည်ပြုချက်": PURCHASE_APPROVAL_TERMS,
    "ဝယ်ယူမှုအတည်ပြုချက်": PURCHASE_APPROVAL_TERMS,
    "leave approval": ("leave", "time", "off", "approval"),
    "ခွင့် အတည်ပြုခြင်း": ("leave", "time", "off", "approval"),
    "ကုမ္ပဏီ အများအပြား": ("multi", "company"),
}
TOKEN_ALIASES = {
    "approval": {"approve", "approved", "approval", "validation"},
    "approve": {"approve", "approved", "approval", "validation"},
    "threshold": {"threshold", "minimum", "amount"},
    "amount": {"amount", "threshold", "total"},
    "leave": {"leave", "holiday", "holidays", "timeoff"},
    "attendance": {"attendance", "attendances"},
    "notification": {"notification", "notify", "activity", "mail"},
    "scanning": {"scan", "scanning", "barcode"},
}
STOP = {"a", "an", "and", "based", "by", "for", "in", "is", "of", "on", "the", "to", "with"}
CLASSIFICATIONS = {"STANDARD", "CONFIGURATION", "EXTENSION", "OCA", "CUSTOM", "DUPLICATE", "UNVERIFIED"}
DISCOVERY_KINDS = LOOKUP_KINDS | {"test"}
ORIGIN_PREFERENCE = {"community": 0, "enterprise": 1, "oca": 2, "custom": 3}
CONFIG_MODELS = {"res.config.settings", "res.company"}
PURCHASE_APPROVAL_ANCHORS = {
    "field:res.company.po_double_validation": 145,
    "field:res.company.po_double_validation_amount": 150,
    "field:res.config.settings.po_order_approval": 155,
    "field:res.config.settings.po_double_validation_amount": 149,
    "field:res.config.settings.po_double_validation": 144,
    "method:purchase.order._approval_allowed": 153,
    "method:purchase.order.button_confirm": 152,
    "method:purchase.order.button_approve": 151,
    "model:purchase.order": 120,
}


def _tokens(value: str) -> set[str]:
    separated = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    return set(re.findall(r"[^\W_]+", separated.casefold())) - STOP


def _feature_terms(query: str) -> tuple[set[str], str | None]:
    phrase = " ".join(query.casefold().split())
    if phrase in FEATURE_ALIASES:
        return set(FEATURE_ALIASES[phrase]), phrase
    return _tokens(query), None


def _feature_score(row: dict, query: str, terms: set[str]) -> tuple[int, list[str]]:
    key = _entity_key(row)
    names = {_name(row.get("name")).casefold(), key.partition(":")[2].casefold()}
    if query.casefold() in names and query.strip():
        return 200, ["exact indexed identifier"]
    if "purchase" in terms and terms & {"approve", "approval"} and key in PURCHASE_APPROVAL_ANCHORS:
        return PURCHASE_APPROVAL_ANCHORS[key], ["curated purchase approval symbol matched an indexed declaration"]

    raw = [
        _name(row.get("name")), _name(row.get("model")), _name(row.get("module")),
        _name(row.get("xml_id")), _name(row.get("comodel")),
        _evidence(row).get("path", ""),
        *_names(row.get("inherits")), *_names(row.get("fields")),
    ]
    for button in row.get("buttons") or []:
        if isinstance(button, dict):
            raw.extend(_names(button.get("name")))
    tokens = _tokens(" ".join(raw))
    direct = terms & tokens
    indirect = {term for term in terms - direct if TOKEN_ALIASES.get(term, set()) & tokens}
    if not direct and not indirect:
        return 0, []
    # Make a qualified identifier or a multi-word feature query specific enough
    # that unrelated entities sharing only one very common token are excluded.
    if len(terms) >= 2 and len(direct | indirect) < 2:
        return 0, []
    kind = row.get("kind")
    priority = {"module": 2, "field": 5, "method": 6, "test": 3, "view": 4, "model": 3}.get(kind, 0)
    score = 12 * len(direct) + 5 * len(indirect) + priority
    reasons = ["indexed terms: " + ", ".join(sorted(direct))] if direct else []
    if indirect:
        reasons.append("curated term aliases: " + ", ".join(sorted(indirect)))
    return score, reasons


def _feature_case(row: dict) -> str:
    kind, model = row.get("kind"), row.get("model")
    if model in CONFIG_MODELS and kind in {"field", "view", "method"}:
        return "settings"
    return {
        "module": "modules", "model": "models", "field": "fields", "method": "methods",
        "view": "views", "rule": "security", "group": "security", "access": "security",
        "test": "tests",
    }.get(kind, "related")


def _knowledge_record(hit: dict) -> dict:
    result = {}
    for key in ("id", "title", "path", "verification_status", "freshness", "reasons", "score",
                "source_references", "limitations", "missing_evidence"):
        if key in hit:
            result[key] = hit[key]
    return result


def discover(
    rows: list[dict], query: str, *, knowledge: list[dict] | None = None, limit: int = 20,
) -> dict:
    """Rank local indexes and curated aliases without deciding business fit."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("feature query must be nonempty")
    if type(limit) is not int or limit < 1:
        raise ValueError("limit must be a positive integer")
    query = query.strip()
    terms, alias = _feature_terms(query)
    ranked = []
    for row in rows:
        if row.get("kind") not in DISCOVERY_KINDS:
            continue
        score, reasons = _feature_score(row, query, terms)
        if score:
            ranked.append((score, reasons, row))
    ranked.sort(key=lambda item: (-item[0], ORIGIN_PREFERENCE.get(_origin(item[2]), 4), _sort_key(item[2])))

    candidates = []
    for score, reasons, row in ranked[:limit]:
        if alias:
            reasons = [f"curated phrase: {alias}", *reasons]
        candidates.append({
            **_record(row), "id": _entity_key(row), "origin": _origin(row) or "unknown",
            "area": _feature_case(row), "score": score, "reasons": reasons,
            "retrieval_confidence": "HIGH" if score >= 40 else "MEDIUM" if score >= 20 else "LOW",
            "functional_fit": "UNVERIFIED",
        })
    return {
        "query": query, "candidates": candidates,
        "knowledge": [_knowledge_record(row) for row in (knowledge or [])[:limit]],
        "functional_fit": "UNVERIFIED", "retrieval_strategy": "deterministic lexical terms and curated aliases",
        "limitations": [
            "Matching names and indexed sources identify candidates. Test the required behavior on the exact target.",
            "An empty result does not prove absence. Review missing, unauthorized and unindexed sources.",
            LIMITATIONS,
        ],
    }


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _objects(value, label: str) -> list[dict]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError(f"{label} must be an array of objects")
    return value


def _notes(value, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(_text(note) for note in value):
        raise ValueError(f"{label} must be an array of nonempty strings")
    return value


def _match_evidence(rows: list[dict], references: list[dict]) -> tuple[list[dict], list[str]]:
    results = []
    warnings = []
    for index, reference in enumerate(references, 1):
        label = f"evidence item {index}"
        keys = {"source", "path", "symbol", "revision", "line_start", "fingerprint"}
        required = {"source", "path", "symbol"}
        if (
            not required <= reference.keys() or reference.keys() - keys
            or not valid_path(reference.get("path")) or not _name(reference.get("source"))
            or not _name(reference.get("symbol"))
            or ("line_start" in reference and (type(reference["line_start"]) is not int or reference["line_start"] < 1))
            or any(not _name(reference[key]) for key in {"revision", "fingerprint"} & reference.keys())
        ):
            warnings.append(f"{label} must specify a source, repository-relative path and exact symbol")
            continue
        matches = []
        for row in rows:
            evidence = _evidence(row)
            if not all(evidence.get(key) == value for key, value in reference.items() if key != "symbol"):
                continue
            names = {evidence.get("symbol"), _entity_key(row).partition(":")[2]}
            if reference["symbol"] in names:
                matches.append(row)
        unique = {_sort_key(row): row for row in matches}
        if len(unique) != 1:
            warnings.append(f"{label} {'is ambiguous' if unique else 'does not match an indexed declaration'}")
            continue
        row = next(iter(unique.values()))
        evidence = _evidence(row)
        if evidence.get("stale") is True or evidence.get("freshness", "").upper() == "STALE":
            warnings.append(f"{label} is stale")
            continue
        if not (reference.get("revision") or reference.get("fingerprint")):
            warnings.append(f"{label} needs a matching revision or file fingerprint for a reviewed fit")
        if evidence.get("dirty") and not reference.get("fingerprint"):
            warnings.append(f"{label} needs a file fingerprint because the indexed source is dirty")
        if evidence.get("confidence") in {"heuristic", "unresolved", "filename_only"}:
            warnings.append(f"{label} is heuristic or unresolved and cannot establish a reviewed fit")
        results.append(row)
    return list({_sort_key(row): row for row in results}.values()), warnings


def _decision(
    decision, requirement: dict, evidence: list[dict], warnings: list[str],
) -> tuple[str, str, str, list[str], list[str]]:
    default_solution = "Continue targeted source and configuration discovery before choosing implementation."
    defaults = ["Verify the criterion against the target version, edition, configuration and relevant roles."]
    if decision is None:
        warnings.append("No scoped human decision was provided for this criterion.")
        return "UNVERIFIED", "", default_solution, [], defaults
    require_shape(isinstance(decision, dict), "criterion decision must be an object")
    classification = decision.get("classification")
    if not isinstance(classification, str) or classification not in CLASSIFICATIONS:
        raise ValueError("invalid criterion decision classification")
    version, edition = requirement.get("version"), requirement.get("edition")
    if (
        not valid_series(version) or edition not in ("community", "enterprise") or decision.get("version") != version
        or decision.get("edition") != edition or not _text(decision.get("reviewed_by")) or not _text(decision.get("rationale"))
    ):
        warnings.append("Decision requires a named reviewer, rationale, and the requirement's exact version and edition.")
    if not evidence:
        warnings.append("No unique current indexed evidence was matched for this criterion.")

    origins = {_origin(row) for row in evidence}
    if edition == "community" and "enterprise" in origins and classification != "UNVERIFIED":
        warnings.append("Enterprise declarations cannot establish Community fit.")
    if classification in {"STANDARD", "CONFIGURATION"} and not origins & {"community", "enterprise"}:
        warnings.append("Standard or configuration fit requires an indexed standard declaration.")
    if classification == "CONFIGURATION" and not any(_feature_case(row) == "settings" for row in evidence):
        warnings.append("Configuration fit requires an indexed settings declaration.")
    if classification == "OCA" and "oca" not in origins:
        warnings.append("OCA fit requires a declaration from an indexed OCA source.")
    if classification == "CUSTOM" and "custom" not in origins:
        warnings.append("Custom fit requires an indexed custom declaration.")
    if classification == "DUPLICATE":
        implementations = set()
        for row in evidence:
            entry = _evidence(row)
            source, module, path = entry.get("source"), entry.get("module"), entry.get("path")
            if source and module and path:
                origin_path = path.rpartition(f"/{module}/")[0]
                implementations.add((source, module, origin_path))
        if "custom" not in origins or len(implementations) < 2:
            warnings.append("Duplicate implementation needs custom evidence and two distinct indexed addon implementations.")

    notes = _notes(decision.get("missing_behavior"), "missing_behavior")
    runtime = _notes(decision.get("runtime_verification"), "runtime_verification") or defaults
    recommended = decision.get("recommended_solution")
    if recommended is not None and not _text(recommended):
        raise ValueError("recommended_solution must be a nonempty string")
    rationale = decision.get("rationale") if _text(decision.get("rationale")) else ""
    return (
        "UNVERIFIED" if warnings else classification, rationale,
        recommended if recommended and not warnings else default_solution, notes, runtime,
    )


def _candidate_groups(candidates: list[dict]) -> dict:
    groups = {key: [] for key in ("modules", "settings", "models", "methods", "views", "custom_implementations", "tests")}
    for row in candidates:
        area = row.get("area", _feature_case(row))
        if area in groups:
            groups[area].append(row)
        if row.get("origin") == "custom":
            groups["custom_implementations"].append(row)
    return groups


def gap(
    rows: list[dict], requirements, *, knowledge: list[dict] | None = None,
    target_version: str | None = None, target_edition: str | None = None,
) -> dict:
    """Analyze criteria; reviewed fit decisions require explicit current indexed evidence."""
    if isinstance(requirements, dict):
        requirements = requirements.get("requirements", [requirements])
    items = _objects(requirements, "requirements")
    if not items:
        raise ValueError("requirements must not be empty")
    result = []
    requirement_ids = set()
    for requirement in items:
        key, title = requirement.get("id"), requirement.get("title")
        if not _name(key) or key in requirement_ids or not _text(title):
            raise ValueError("each requirement needs a unique identifier and a title")
        requirement_ids.add(key)
        criteria = _objects(requirement.get("criteria"), f"{key} criteria")
        if not criteria:
            raise ValueError(f"{key}: criteria must not be empty")
        output = []
        criterion_ids = set()
        for criterion in criteria:
            item_id, text = criterion.get("id"), criterion.get("text")
            if not _name(item_id) or item_id in criterion_ids or not _text(text):
                raise ValueError(f"{key}: each criterion needs a unique identifier and text")
            criterion_ids.add(item_id)
            bindings = _objects(criterion.get("evidence", []), f"{key}/{item_id} evidence")
            matched, warnings = _match_evidence(rows, bindings)
            if ((target_version is not None and target_version != requirement.get("version"))
                    or (target_edition is not None and target_edition != requirement.get("edition"))):
                warnings.append("Requirement scope differs from the indexed target.")
            decision = criterion.get("decision")
            classification, rationale, solution, missing, runtime = _decision(decision, requirement, matched, warnings)
            candidate_result = discover(rows, f"{title} {text}", knowledge=knowledge, limit=15)
            verified_evidence = [
                {**_record(row), "origin": _origin(row), "area": _feature_case(row)}
                for row in sorted(matched, key=_sort_key)
            ]
            candidates = candidate_result["candidates"]
            output.append({
                "id": item_id, "text": text, "classification": classification,
                "existing_functionality": candidates,
                **_candidate_groups(verified_evidence + candidates),
                "evidence": verified_evidence, "confidence": "UNVERIFIED" if classification == "UNVERIFIED" else "DECLARED_HUMAN_REVIEW",
                "reviewed_by": decision.get("reviewed_by") if isinstance(decision, dict) and classification != "UNVERIFIED" else None,
                "rationale": rationale, "missing_behavior": missing,
                "recommended_solution": solution, "runtime_verification": runtime,
                "missing_evidence": warnings, "knowledge": candidate_result["knowledge"],
            })
        classifications = {criterion["classification"] for criterion in output}
        result.append({
            "id": key, "title": title, "version": requirement.get("version"), "edition": requirement.get("edition"),
            "classification": next(iter(classifications)) if len(classifications) == 1 else "UNVERIFIED",
            "criteria": output, "requires_human_validation": True,
        })
    return {
        "requirements": result,
        "limitations": ["Criterion-level reviewed fit is separate from runtime verification.", LIMITATIONS],
    }
