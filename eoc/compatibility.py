"""Read-only checks of project declarations against one reviewed Community sample."""

from __future__ import annotations

import ast
from pathlib import Path

from .quality_operations import (
    OPERATIONS,
    _company_domain_fault,
    _declarations,
    _selected,
    _tree,
    observation,
)
from .quality_scope import MODULE, REVISION, ModuleScopeError, prepare_scope
from .source_frontend import _at, _imports, _qualified, _string, _tokens
from .source_xml import _fields, _plain, _read_xml
from .versions import profile
from .workflow_store import redact

CONFIRMED = "CONFIRMED_INCOMPATIBILITY"
POTENTIAL = "POTENTIAL_INCOMPATIBILITY"
MISSING = "MISSING_EVIDENCE"
UNSUPPORTED = "UNSUPPORTED_VALIDATION"
VERIFIED = "VERIFIED_COMPATIBILITY"
PRIORITY = (CONFIRMED, POTENTIAL, MISSING, UNSUPPORTED, VERIFIED)
MAX_CHECKS = 100


def classification(row, scope=None):
    """Keep the compatibility verdict distinct from Phase 7 enforcement severity."""
    if scope is not None and not scope.evidence:
        return UNSUPPORTED if scope.source_state["target_status"] in {"UNSUPPORTED", "DETECTION_ONLY"} else MISSING
    if "compatibility_status" in row:
        return row["compatibility_status"]
    status = row["status"]
    if status == "WARNING" and row["check_id"] in {"manifest-dependency", "orm-depends", "access-model"}:
        return MISSING
    if status == "NOT_RUN" and row["check_id"] == "view-reference":
        return UNSUPPORTED
    return {"PASS": VERIFIED, "FAIL": CONFIRMED, "WARNING": POTENTIAL}.get(status, MISSING)


def _compare(scope, check, subject, path, line, matches, message, *, confirmed=False):
    fact = scope.evidence.get(subject)
    if not fact or matches is None:
        return {**observation(check, "WARNING", "No reviewed declaration resolves this reference.",
                              path=path, line=line, symbol=subject), "compatibility_status": MISSING}
    evidence = [{key: fact[key] for key in ("id", "revision", "path", "line", "symbol")}]
    return observation(check, "PASS" if matches else "FAIL" if confirmed else "WARNING",
                       message if matches else message + " " + fact["summary"], path=path,
                       line=line, symbol=subject, evidence=evidence)


def _xml(scope, path, data):
    """Limit backend conventions to view architectures and explicit window action modes."""
    for root in _read_xml(data)[0]:
        for node in root.walk():
            if node.tag != "record":
                continue
            fields = _fields(node)
            if node.attrs.get("model") == "ir.actions.act_window":
                modes = {mode.strip() for mode in (_plain(fields, "view_mode") or "").split(",")}
                if modes & {"list", "tree"}:
                    expected = scope.evidence["views.action"]["value"].split(",")[0]
                    match = modes & {"list", "tree"} == {expected}
                    yield _compare(scope, "view-reference", "views.action", path, fields["view_mode"].start,
                                   match, "Action mode matches the sample." if match else "Review the action mode.")
            if (node.attrs.get("model") != "ir.ui.view" or "arch" not in fields
                    or _plain(fields, "type") == "qweb"):
                continue
            pending = list(fields["arch"].children)
            while pending:
                child = pending.pop()
                if child.tag in {"templates", "t"}:
                    continue
                pending.extend(child.children)
                if child.tag in {"list", "tree"}:
                    match = scope.evidence["views.list"]["value"] == child.tag
                    yield _compare(scope, "view-reference", "views.list", path, child.start, match,
                                   "List element matches the target." if match else "List element differs from the target.",
                                   confirmed="inherit_id" not in fields)
                if {"attrs", "states"} & child.attrs.keys() or (
                    child.tag == "attribute" and child.attrs.get("name") in {"attrs", "states"}
                ):
                    match = scope.evidence["views.modifiers"]["value"] == "attrs"
                    yield _compare(scope, "view-reference", "views.modifiers", path, child.start, match,
                                   "Legacy modifiers match the sample." if match else "Legacy view modifiers found.",
                                   confirmed=True)


def _security_xml(scope, path, data):
    for root in _read_xml(data)[0]:
        for node in root.walk():
            if node.tag != "record":
                continue
            model, fields = node.attrs.get("model"), _fields(node)
            for target, names, subject in (("res.groups", {"privilege_id", "category_id"}, "security.group"),
                                           ("res.users", {"group_ids", "groups_id"}, "security.user_groups")):
                if model == target:
                    for name in sorted(names & fields.keys()):
                        match = scope.evidence[subject]["value"] == name
                        yield _compare(scope, "access-group", subject, path, fields[name].start, match,
                                       "Group field matches the sample." if match else "Review group field name.")
            if model not in {"ir.access", "ir.model.access", "ir.rule"}:
                continue
            if ((model == "ir.access" and any(key.startswith("perm_") or key == "domain_force" for key in fields))
                    or model == "ir.model.access" and fields.keys() & {"operation", "domain", "domain_force"}):
                yield _compare(scope, "access-schema", "security.model", path, node.start, False,
                               "Mixed permission field conventions.", confirmed=True)
            for field in ("domain", "domain_force"):
                if field in fields and _company_domain_fault(_plain(fields, field)):
                    yield _compare(scope, "access-domain", "security.company", path, fields[field].start, False,
                                   "Review the company variable and domain operator.")


def _javascript(scope, path, data):
    try:
        tokens = _tokens(data.decode("utf-8-sig"))
    except UnicodeError:
        return
    aliases = _imports(tokens)[1]
    for i, token in enumerate(tokens):
        if aliases.get(_at(tokens, i)) != "patch" or _at(tokens, i + 1) != "(" or _at(tokens, i - 1) == ".":
            continue
        target, cursor = _qualified(tokens, i + 2)
        if not target or _at(tokens, cursor) != ",":
            continue
        style = "named" if _string(tokens, cursor + 1) is not None else (
            "extension" if _at(tokens, cursor + 1) == "{" else None)
        match = style and style == scope.evidence["javascript.patch"]["value"]
        yield _compare(scope, "view-reference", "javascript.patch", path, token.line, match,
                       "Patch arguments match the sample." if match else "Review patch arguments.")


def _tests(scope, path, tree):
    for item in ast.walk(tree):
        if isinstance(item, ast.ImportFrom) and item.module in {"odoo.tests", "odoo.tests.common"}:
            for alias in item.names:
                subject = {"TransactionCase": "testing.transaction", "SavepointCase": "testing.savepoint"}.get(alias.name)
                if subject:
                    match = bool(scope.evidence[subject]["value"])
                    yield _compare(scope, "test-selection", subject, path, item.lineno, match,
                                   "Test class declared in the sample." if match else "Review test class availability.")


def _python(scope, path, tree, classes, methods, *, exhaustive):
    for cls in (node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)):
        model = classes.get((path, cls.lineno))
        if not model:
            continue
        for call in ast.walk(cls):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                continue
            name, receiver = call.func.attr, call.func.value
            on_self = isinstance(receiver, ast.Name) and receiver.id == "self"
            on_super = isinstance(receiver, ast.Call) and isinstance(receiver.func, ast.Name) and receiver.func.id == "super"
            if not (on_self or on_super) or on_self and (model, name) in methods:
                continue
            subject = "orm.group_private" if name == "_read_group" else "orm." + name
            fact = scope.evidence.get(subject)
            if not fact:
                if exhaustive:
                    yield _compare(scope, "orm", subject, path, call.lineno, None, "")
                continue
            value = fact["value"]
            if isinstance(value, bool):
                match = value
            elif isinstance(value, str) and value.startswith(name + "("):
                # The sampled declarations retain parameter names, without default values.
                params = [arg.strip() for arg in value[len(name) + 1:-1].split(",")][1:]
                if any(keyword.arg is None for keyword in call.keywords) or any(
                    isinstance(arg, ast.Starred) for arg in call.args
                ):
                    match = None
                else:
                    match = len(call.args) <= len(params) and all(
                        keyword.arg in params[len(call.args):] for keyword in call.keywords)
            else:
                continue
            yield _compare(scope, "orm", subject, path, call.lineno, match,
                           "Method and supplied argument names match the sample." if match else
                           "Review the call against the target method and inherited overrides.")


def static_rows(gate, scope, *, exhaustive=False):
    """Shared by the compatibility command and the corresponding quality gates."""
    if not scope.evidence or not scope.modules:
        return
    if gate == "QG-05":
        for path, data in _selected(scope, {".xml", ".js", ".mjs"}):
            if scope.module_for(path):
                yield from (_xml if path.endswith(".xml") else _javascript)(scope, path, data)
    if gate == "QG-07":
        for path, data in _selected(scope, {".xml"}):
            if scope.module_for(path):
                yield from _security_xml(scope, path, data)
    if gate == "QG-10":
        for path, data in _selected(scope, {".py"}):
            if scope.module_for(path) and "tests" in Path(path).parts:
                yield from _tests(scope, path, _tree(data))
    if gate != "QG-04":
        return
    declarations = list(_declarations(scope))
    classes = {(p, r["line_start"]): r["model"] for p, r in declarations if r["kind"] == "model"}
    methods = {(r.get("model"), r["name"]) for _, r in declarations if r["kind"] == "method"}
    defined = {r["name"] for _, r in declarations if r["kind"] == "model" and r.get("inheritance") == "definition"}
    for path, row in declarations:
        if path not in scope.paths:
            continue
        if row["kind"] == "field" and row.get("compute"):
            yield _compare(scope, "orm", "fields.compute", path, row["line_start"],
                           scope.evidence["fields.compute"]["value"] == "compute", "Computed field keyword examined.")
        if exhaustive and row["kind"] == "model":
            for name in row.get("inherits", []):
                if name in defined:
                    continue
                subject = next((s for s in ("models.declaration", "models.inheritance")
                                if scope.evidence[s]["value"] == name), None)
                yield _compare(scope, "orm", subject or name, path, row["line_start"],
                               True if subject else None, "Inherited model referenced by the sample.")
    for path, data in _selected(scope, {".py"}):
        if scope.module_for(path):
            yield from _python(scope, path, _tree(data), classes, methods, exhaustive=exhaustive)


def _checks(scope):
    context = {"strict": False, "runtime": None, "runtime_reason": "Static comparison only.", "runtime_requested": None}
    for path, reason in scope.issues:
        yield observation("scope", "BLOCKED", reason, path=path)
    for gate in ("QG-03", "QG-04", "QG-05", "QG-06", "QG-07", "QG-08", "QG-10"):
        for row in OPERATIONS[gate](scope, context):
            if row["validation_method"] != "static" or row["status"] == "NOT_APPLICABLE":
                continue
            if row["check_id"] == "test-selection" and row["status"] == "WARNING":
                continue
            yield row
        yield from static_rows(gate, scope, exhaustive=True)


def check(project: Path, *, version, edition="community", module=None, revision=None, config=None):
    """Compare visible addon declarations without invoking runners, writing reports or indexing."""
    target = profile(version, edition)
    if module is not None and not MODULE.fullmatch(module):
        raise ValueError("Select a technical addon name.")
    if revision is not None and not REVISION.fullmatch(revision):
        raise ValueError("Select a full hexadecimal Git revision.")
    report = {"version": version, "edition": edition, "module": module, "source_revision": None,
              "requested_revision": revision, "evidence_revision": None, "runtime_verification": "NOT RUN",
              "scope": "Static comparison of visible addon declarations only.", "checks": []}

    def unavailable(status, reason):
        return {**report, "status": status, "reason": reason}

    if target["status"] in {"UNSUPPORTED", "DETECTION_ONLY"}:
        return unavailable(UNSUPPORTED, "No implementation checks are supported for this series.")
    if target["status"] != "STATIC_VERIFIED" or revision and target["revision"] != revision:
        return unavailable(MISSING, "No exact edition and revision sample is available.")
    try:
        scope = prepare_scope(project, module=module, version=version, edition=edition, revision=revision,
                              source_config=config, addons_only=True)
    except ModuleScopeError:
        return unavailable(MISSING, "No unique visible addon manifest for the selected scope.")
    report.update(source_revision=scope.source_state["observed_revision"],
                  evidence_revision=scope.source_state["evidence_revision"])
    if not scope.modules:
        return unavailable(MISSING, "No visible addon manifests in the project.")
    if not scope.evidence:
        return unavailable(MISSING, "Resolve conflicting, dirty or unsampled source evidence first.")
    rows = sorted(_checks(scope), key=lambda r: (PRIORITY.index(classification(r)), r["path"] or "",
                                                  r["line"] or 0, r["check_id"], r["symbol"] or ""))
    if not rows:
        return unavailable(MISSING, "No applicable declarations.")
    for row in rows[:MAX_CHECKS]:
        evidence = row["evidence"]
        if row["check_id"].startswith(("access-", "company-")) and row["symbol"] not in scope.evidence:
            subject = {"access-operation": "security.model", "access-domain": "security.domain",
                       "access-loading": "security.manifest", "access-filename": "security.loader",
                       "company-restriction": "security.company"}.get(row["check_id"], "security.access")
            fact = scope.evidence[subject]
            evidence = [{key: fact[key] for key in ("id", "revision", "path", "line", "symbol")}]
        report["checks"].append({"check": row["check_id"], "status": classification(row), "path": row["path"],
                                 "line": row["line"], "symbol": row["symbol"], "explanation": row["explanation"],
                                 "evidence": evidence[:3]})
    return redact({**report, "status": classification(rows[0]), "total": len(rows), "truncated": len(rows) > MAX_CHECKS})
