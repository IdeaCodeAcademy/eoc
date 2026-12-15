"""Directional comparisons of static declarations. No resolution through an Odoo registry."""

import re
from collections import defaultdict
from itertools import zip_longest

from .migration_extract import enrich
from .versions import facts

__all__ = ["compare", "compare_facts", "enrich"]

SECURITY = {"access", "rule", "group"}
FRONTEND = {"js_module", "component", "registry", "service", "patch", "asset"}
XML = {"view", "action", "menu", "template", "xmlid"}
DECLARATIONS = SECURITY | FRONTEND | XML | {"model", "field", "method", "test", "constraint", "module"}
PRIVATE = {"custom", "oca"}
EVIDENCE = ("version", "edition", "origin", "module", "path", "symbol", "line_start", "line_end",
            "revision", "fingerprint", "parser", "confidence")
LOCATOR = re.compile(r"""^//field\[@name=(['"])([A-Za-z_]\w*)\1\]$""")


def _origin(row):
    return row.get("evidence", {}).get("origin") or row.get("traits", {}).get("origin")


def _category(row):
    kind = row["kind"]
    if kind in SECURITY:
        return "security"
    if kind in FRONTEND or row.get("traits", {}).get("action_type") == "client-registry":
        return "frontend"
    return "xml" if kind in XML else kind


def _reference(row, snapshot):
    if not row:
        return None
    ref = {k: v for k, v in row.get("evidence", {}).items() if k in EVIDENCE}
    for key in ("version", "edition", "revision"):
        ref.setdefault(key, snapshot.get(key))
    return {**ref, "module": row["module"], "symbol": row["name"], "path": row["path"]}


def _key(row):
    """Never collapse custom shadows into a stock declaration of the same name."""
    kind = row["kind"]
    owner = ""
    if kind in {"field", "method", "constraint", "test"}:
        owner = row.get("model") or row.get("class_name") or ""
    elif kind == "asset":
        owner = row["traits"].get("bundle") or ""
    elif kind == "registry":
        owner = row["traits"].get("category") or ""
    namespace = _origin(row) if _origin(row) in PRIVATE else "standard"
    return namespace, row["module"], kind, owner, row["name"]


def _rows(snapshot):
    grouped = defaultdict(list)
    for row in snapshot["rows"]:
        if row["kind"] in DECLARATIONS:
            grouped[_key(row)].append(row)
    for rows in grouped.values():
        if len(rows) > 1:
            rows.sort(key=lambda r: (r.get("class_name") or "", r["path"], r["evidence"].get("line_start") or 0))
    return grouped


def _attributes(row):
    if not row:
        return {}
    traits = row["traits"]
    if row["kind"] in XML or row["kind"] in SECURITY:
        return {**traits, "model": row.get("model")}
    return traits


def _changes(before, after):
    return {key: {"before": before.get(key), "after": after.get(key)}
            for key in sorted(before.keys() | after.keys()) if before.get(key) != after.get(key)}


def _implications(kind, status, changes, old, new):
    if status == "UNCHANGED":
        return ["NO_CHANGE_REQUIRED"]
    actions = set()
    if status != "UNVERIFIED":
        actions.add("CODE_ADJUSTMENT")
    if status not in {"MODIFIED", "ADDED"} or kind in {"frontend", "xml", "security", "method"}:
        actions.add("MANUAL_VERIFICATION")
    if kind in {"field", "model"}:
        if old and status in {"REMOVED", "RENAME_CANDIDATE", "EDITION_RESTRICTED", "UNVERIFIED"}:
            actions.add("DATA_TRANSFORMATION_REVIEW")
            if old.get("store") is not False:
                actions.add("DATA_LOSS_RISK")
        if {"_table", "_auto", "field_type", "company_dependent", "currency_field"} & changes.keys() and old:
            actions.add("DATA_TRANSFORMATION_REVIEW")
            if "field_type" in changes or "_table" in changes:
                actions.add("DATA_LOSS_RISK")
        if {"comodel", "relation", "inverse_name", "related", "delegates"} & changes.keys() and old:
            actions.add("RELATION_REMAPPING")
        if {"selection", "selection_add"} & changes.keys() and old:
            actions.add("SELECTION_MAPPING")
        if new.get("required") is True and old.get("required") is not True:
            actions.add("REQUIRED_VALUE_BACKFILL_REVIEW")
        if {"store", "compute", "compute_digest"} & changes.keys():
            actions.add("RECOMPUTE_REVIEW")
            if old.get("store") is True and new.get("store") is False:
                actions.add("DATA_LOSS_RISK")
    return sorted(actions)


def _module_matches(old, new, missing, added):
    """Candidate edges need surviving model and member identifiers, independent of lexical similarity."""
    def anchors(groups, keys):
        owners = {}
        for k in keys:
            if k[2] == "module":
                owners[k[:2]] = k
        result = defaultdict(set)
        for key, rows in groups.items():
            module = owners.get(key[:2])
            if not module:
                continue
            if key[2] == "model" and rows[0]["traits"].get("inheritance") != "extension":
                result[module].add(("model", key[-1]))
            if key[2] in {"field", "method"} and key[3]:
                result[module].add(key[2:])
        return result

    left, right = anchors(old, missing), anchors(new, added)
    destinations = defaultdict(set)
    for module, symbols in right.items():
        for symbol in symbols:
            destinations[(module[0], symbol)].add(module)
    edges = defaultdict(set)
    incoming = defaultdict(set)
    for module, symbols in left.items():
        matches = defaultdict(set)
        for symbol in symbols:
            options = destinations[module[0], symbol]
            if len(options) == 1:
                matches[next(iter(options))].add(symbol)
        for target, shared in matches.items():
            models = {s[1] for s in shared if s[0] == "model"}
            if len(models) >= 2 or (models and any(s[0] != "model" and s[1] in models for s in shared)):
                edges[module].add(target)
                incoming[target].add(module)
    result = {}
    for key, values in edges.items():
        status = ("SPLIT_CANDIDATE" if len(values) > 1 else
                  "MERGE_CANDIDATE" if len(incoming[next(iter(values))]) > 1 else "RENAME_CANDIDATE")
        result[key] = (status, sorted(values), "Shared model definitions and member identities.")
    return result


def _rename_matches(old, new, missing, added):
    candidates = _module_matches(old, new, missing, added)

    def indexes(groups, keys, *, source_side):
        matches = defaultdict(set)
        members = defaultdict(set)
        for k in groups:
            if k[2] in {"field", "method"}:
                members[k[:2], k[3]].add((k[2], k[-1]))
        for key in sorted(keys):
            if len(groups[key]) != 1:
                continue
            traits = groups[key][0]["traits"]
            scope, kind = key[:-1], key[2]
            if kind == "model":
                if traits.get("_table"):
                    matches[scope, "shared table", traits["_table"]].add(key)
                fields = members[key[:2], key[-1]]
                if len(fields) >= 2:
                    matches[scope, "same member names", tuple(sorted(fields))].add(key)
            elif kind == "field":
                name = key[-1] if source_side else traits.get("oldname")
                if name:
                    matches[scope, "declared old name", name].add(key)
                for field in ("related", "compute"):
                    if isinstance(traits.get(field), str):
                        matches[scope, "matching technical binding", field, traits[field],
                                traits.get("field_type"), traits.get("comodel")].add(key)
            elif kind == "method" and traits.get("body") and traits.get("nontrivial"):
                matches[scope, "matching nontrivial AST and signature", traits["body"], traits.get("signature")].add(key)
            elif kind in XML and traits.get("definition"):
                matches[scope, "matching XML declaration structure", traits["definition"]].add(key)
        return matches

    left = indexes(old, missing, source_side=True)
    right = indexes(new, added, source_side=False)
    edges, reverse = defaultdict(dict), defaultdict(set)
    for anchor, keys in left.items():
        if len(keys) == len(right.get(anchor, ())) == 1:
            start, end = next(iter(keys)), next(iter(right[anchor]))
            edges[start][end] = anchor[1]
            reverse[end].add(start)
    for key, names in edges.items():
        if len(names) == 1 and len(reverse[next(iter(names))]) == 1:
            candidates[key] = ("RENAME_CANDIDATE", list(names), next(iter(names.values())))
    return candidates


def _references(snapshot):
    """Index literal name uses once. An attribute call is a possible caller, never a runtime dispatch."""
    refs = defaultdict(list)
    for row in snapshot["rows"]:
        kind = row["kind"]
        traits = row["traits"]
        model = row.get("model")
        labels = set()
        if kind in {"method", "test"}:
            links = traits.get("references", {})
            labels.update(("method", None, name) for name in links.get("calls", []))
            labels.update(("field", model, name) for name in links.get("fields", []))
            labels.update(("model", name, name) for name in links.get("models", []))
            if model:
                labels.add(("method", model, row["name"]))
        elif kind == "field":
            if traits.get("comodel"):
                labels.add(("model", traits["comodel"], traits["comodel"]))
            labels.add(("field", model, row["name"]))
        elif kind == "model":
            for m in [*traits.get("inherits", []), *traits.get("delegates", {})]:
                labels.add(("model", m, m))
        elif kind == "view":
            labels.update(("method", model, b["name"]) for b in traits.get("buttons", []) if b["type"] == "object")
            labels.update(("field", model, name) for name in traits.get("fields", []))
        elif kind == "module":
            labels.update(("module", None, name) for name in traits.get("depends", []))
        if model:
            labels.add(("model", model, model))
        if traits.get("parent"):
            labels.add((kind, None, traits["parent"]))
        for label in labels:
            refs[label].append(row)
    return refs


def _usage(row, refs, snapshot):
    kind, model, name = row["kind"], row.get("model"), row["name"]
    candidates = list(refs.get((kind, model, name), []))
    if model:
        candidates.extend(refs.get((kind, None, name), []))
    custom, seen, callers = set(), set(), []
    # Keep representative call sites and all affected custom module names.
    for link in candidates:
        key = (link["module"], link["path"], link["kind"], link["name"], link["evidence"].get("line_start"))
        if row is link or key in seen:
            continue
        seen.add(key)
        if _origin(link) in PRIVATE:
            custom.add(link["module"])
        if len(callers) < 12:
            callers.append({**_reference(link, snapshot), "kind": link["kind"]})
    return sorted(custom), callers, len(seen)


def _providers(snapshot):
    """Observed declarations only. Module and class order cannot establish a runtime MRO."""
    providers = defaultdict(list)
    for row in snapshot["rows"]:
        if row["kind"] == "method" and row.get("model"):
            providers[row["model"], row["name"]].append(row)
    return providers


def _overrides(source, target):
    old, new = _providers(source), _providers(target)
    changes = {}

    def identity(rows):
        return sorted((r["module"], r.get("class_name") or "", _origin(r) or "") for r in rows)

    for key in old.keys() & new.keys():
        if max(len(old[key]), len(new[key])) > 1 and identity(old[key]) != identity(new[key]):
            changes[key] = {"before": [_reference(r, source) for r in old[key]],
                            "after": [_reference(r, target) for r in new[key]]}
    return changes


def _targets(snapshot):
    table = defaultdict(dict)
    table["conventions"] = _pinned(snapshot)
    for row in snapshot["rows"]:
        kind, attrs = row["kind"], row["traits"]
        if kind in XML or kind in {"component", "service"}:
            table[kind][row["name"]] = attrs
        if kind in {"field", "method"}:
            table[kind][row.get("model"), row["name"]] = attrs
    return table


def _gaps(row, table):
    attrs = row["traits"]
    gaps = []
    if row["kind"] in {"view", "template"} and attrs.get("parent"):
        parent = table[row["kind"]].get(attrs["parent"])
        if not parent:
            gaps.append({"kind": "parent", "name": attrs["parent"]})
        else:
            for xpath in attrs.get("xpaths", []):
                match = LOCATOR.fullmatch(xpath.get("expr") or "")
                if match and match[2] not in parent.get("fields", []):
                    gaps.append({"kind": "xpath_field", "name": match[2]})
    if row["kind"] == "view" and row.get("model"):
        for name in attrs.get("fields", []):
            if (row["model"], name) not in table["field"]:
                gaps.append({"kind": "field", "name": name})
        for btn in attrs.get("buttons", []):
            if btn.get("type") == "object" and (row["model"], btn["name"]) not in table["method"]:
                gaps.append({"kind": "button_method", "name": btn["name"]})
    if row["kind"] == "component" and attrs.get("template") and attrs["template"] not in table["template"]:
        gaps.append({"kind": "template", "name": attrs["template"]})
    if row["kind"] in {"view", "action"}:
        examples = table["conventions"]
        cases = {"views.list": attrs.get("view_type"), "views.action": attrs.get("view_mode")}
        if "attrs" in attrs.get("modifiers", {}):
            cases["views.modifiers"] = "attrs"
        for subject, observed in cases.items():
            fact = examples.get(subject)
            if fact and observed in {"tree", "list", "tree,form", "list,form", "attrs"} and observed != fact["value"]:
                gaps.append({"kind": "syntax_review", "name": observed, "target_example": fact["value"],
                             "evidence": _pin_ref(fact)})
    return gaps


def _status(row, before, after, changes, source, target):
    if before and after:
        if _origin(row) != _origin(after) and _origin(after) == "enterprise":
            return "EDITION_RESTRICTED"
        return "MODIFIED" if changes else "UNCHANGED"
    if before:
        if _origin(row) == "enterprise" and target["edition"] == "community":
            return "EDITION_RESTRICTED"
        if _origin(row) in PRIVATE or not target["coverage"].get("complete"):
            return "UNVERIFIED"
        return "REMOVED"
    return "ADDED" if source["coverage"].get("complete") else "UNVERIFIED"


def _item(before, after, source, target, refs, table, candidate, overrides):
    row = before or after
    kind = _category(row)
    old, new = _attributes(before), _attributes(after)
    changes = _changes(old, new)
    status = _status(row, before, after, changes, source, target)
    extra = {}
    if candidate:
        status, choices, reason = candidate
        extra["candidates"] = [_reference(r, target) for r in choices]
        extra["reason"] = reason
        if len(choices) == 1:
            extra["candidate"] = choices[0]["name"]
            after = choices[0]
            new = _attributes(after)
            changes = _changes(old, new)
            changes["name"] = {"before": row["name"], "after": after["name"]}
    elif not before or not after:
        extra["reason"] = "Observed only on the source side." if before else "Observed only on the target side."
    if kind == "method" and (key := (row.get("model"), row["name"])) in overrides:
        extra["observed_override_change"] = overrides[key]
    if before and (status != "UNCHANGED" or "observed_override_change" in extra):
        modules, callers, count = _usage(row, refs, source)
        extra.update(affected_modules=modules, callers=callers, caller_count=count)
    if before and (gaps := _gaps(row, table)):
        extra["unresolved_target_references"] = gaps
    if kind == "method":
        if not before or not after:
            level = "UNVERIFIED" if status == "UNVERIFIED" else "API_COMPATIBILITY_RISK"
        elif {"signature", "defaults", "decorators", "decorator_digest"} & changes.keys():
            level = "API_COMPATIBILITY_RISK"
        elif "observed_override_change" in extra or {"returns", "body", "super_calls", "references"} & changes.keys():
            level = "POTENTIAL_BEHAVIOR_CHANGE"
        else:
            level = "SYNTACTIC_CHANGE" if changes else "UNCHANGED_DECLARATION"
        extra.update(assessment=level, behavior_verified=False)
    confidence = ("LOW" if status == "UNVERIFIED" or candidate or kind == "frontend" else "STATIC")
    if row.get("evidence", {}).get("confidence") in {"unresolved", "heuristic"}:
        confidence = "LOW"
    implications = _implications(kind, status, changes, old, new)
    if status == "UNCHANGED" and ("observed_override_change" in extra or "unresolved_target_references" in extra):
        implications = ["MANUAL_VERIFICATION"]
    return {"kind": kind, "declaration": row["kind"], "module": row["module"], "model": row.get("model"),
            "name": row["name"], "status": status, "changes": changes, "before": _reference(before, source),
            "after": _reference(after, target), "confidence": confidence,
            "implications": implications, **extra}


def compare(source, target):
    """Compare indexed declarations in the requested direction. Preserve both sides of candidate matches."""
    old, new = _rows(source), _rows(target)
    candidates = _rename_matches(old, new, old.keys() - new.keys(), new.keys() - old.keys())
    refs, table = _references(source), _targets(target)
    overrides = _overrides(source, target)
    result = []
    for key in sorted(old.keys() | new.keys()):
        link = candidates.get(key)
        if link:
            status, options, reason = link
            link = status, [new[k][0] for k in options], reason
        for before, after in zip_longest(old.get(key, []), new.get(key, [])):
            result.append(_item(before, after, source, target, refs, table, link, overrides))
    return result


def _pinned(snapshot):
    revision = snapshot.get("revision")
    if not revision or snapshot.get("dirty") or snapshot["edition"] != "community":
        return {}
    return {f["subject"]: f for f in facts(snapshot["version"], "community", revision=revision)}


def _pin_ref(fact):
    if not fact:
        return None
    return {"version": fact["versions"][0], "edition": "community", "origin": "community",
            "revision": fact["revision"], "symbol": fact["symbol"], "path": fact["path"],
            "line_start": fact["line"], "fact": fact["id"]}


def compare_facts(source, target):
    """Compare the exact sampled Community declarations. Never attach a pin to another revision."""
    old, new = _pinned(source), _pinned(target)
    if not old or not new:
        return []
    result = []
    for name in sorted(old.keys() | new.keys()):
        a, b = old.get(name), new.get(name)
        fact = a or b
        category, path = fact["category"], fact["path"]
        kind = {"views": "xml", "inheritance": "xml", "qweb": "frontend", "javascript": "frontend",
                "owl": "frontend"}.get(category, category)
        changes = _changes({"value": a["value"]} if a else {}, {"value": b["value"]} if b else {})
        status = "UNVERIFIED" if not (a and b) else "MODIFIED" if changes else "UNCHANGED"
        result.append({"kind": kind, "declaration": "fact", "name": name, "model": None,
                       "module": path.split("/")[1] if path.startswith("addons/") else "base",
                       "before": _pin_ref(a), "after": _pin_ref(b), "changes": changes, "status": status,
                       "confidence": "STATIC" if a and b else "LOW",
                       "implications": ["MANUAL_VERIFICATION" if changes else "NO_CHANGE_REQUIRED"]})
    return result
