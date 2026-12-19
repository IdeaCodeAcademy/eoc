"""Offline quality observations and adapters for trusted Odoo evidence."""

from __future__ import annotations

import ast
import csv
import io
import re
from fnmatch import fnmatchcase
from pathlib import PurePosixPath
from types import SimpleNamespace

from .security_conventions import FIELDS, _company_domain, access_profile
from .source_analysis import discover
from .source_index import SourceIndexError, _cycle_paths, entities, search_entities
from .source_xml import _fields, _read_xml
from .workflow_store import WorkflowStore, approval_status, verify_artifact


def observation(check, status, explanation, *, path=None, symbol=None, line=None, correction=None,
                method="static", evidence=None):
    return {"check_id": check, "status": status, "explanation": explanation, "path": path, "symbol": symbol,
            "line": line, "recommended_correction": correction, "validation_method": method,
            "evidence": [] if evidence is None else evidence}


def _base(check, present, message):
    return observation(check, "PASS" if present else "NOT_APPLICABLE", message if present else
                       "No applicable declaration in the selected scope.")


def _selected(scope, suffix):
    return [(path, scope.data[path]) for path in scope.paths
            if path in scope.data and PurePosixPath(path).suffix in suffix]


def _declared_paths(scope):
    return sorted(path for path in scope.data if scope.module_for(path) and
                  PurePosixPath(path).suffix.lower() in {".py", ".xml", ".csv"})


def _declarations(scope):
    for path in _declared_paths(scope):
        for row in scope.parse(path)[0]:
            yield path, row


def _at(check, status, message, path, row, **kwargs):
    return observation(check, status, message, path=path, symbol=row.get("name"),
                       line=row.get("line_start"), **kwargs)


def _profile(scope):
    fact = scope.evidence.get("security.access")
    if fact is None:
        return None
    profile = access_profile(scope.version, scope.edition, fact["revision"])
    if profile and all(profile[k] == fact["value"].get(k) for k in FIELDS):
        return profile
    return None


def source_version(scope, context):
    check = "source-freshness"
    spec = scope.source
    if spec is None:
        return [observation(check, "NOT_RUN", "No authorized Phase 3 source scope is available.")]
    if spec.report["conflicts"]:
        return [observation(check, "FAIL", "Observed source versions conflict with the selected target.",
                            evidence=spec.report["conflicts"],
                            correction="Select a source checkout for the exact target series.")]
    observed = scope.source_state["observed_revision"]
    enterprise = any(row.get("origin") == "enterprise" and isinstance(row.get("revision"), str)
                     and row.get("dirty") is False for row in spec.report["sources"])
    if observed and scope.revision and observed != scope.revision:
        return [observation(check, "FAIL", "Observed Community revision conflicts with the requested revision.",
                            evidence=[{"observed_revision": observed}],
                            correction="Reconcile the authorized checkout and requested revision.")]
    if scope.source_state["state"] != "CURRENT" or observed is None or scope.edition == "enterprise" and not enterprise:
        return [observation(check, "BLOCKED" if context["strict"] else "NOT_RUN",
                            "An exact clean target and current authorized Phase 3 index are required.",
                            correction="Verify authorized sources with source detect and refresh the source index.")]
    result = [observation(check, "PASS", "Exact Community source evidence and the Phase 3 index are current.",
                          evidence=[{"revision": observed, "edition": scope.edition, "version": scope.version}])]
    if _profile(scope) and scope.version == "20.0":
        rows = list(_declarations(scope))
        local = {row["name"] for _, row in rows if row["kind"] == "method"}
        if "_lock_for_update" not in local:
            for path, _ in _selected(scope, {".py"}):
                for node in ast.walk(_tree(scope.data[path])):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and (
                        node.func.attr == "_lock_for_update"
                    ) and isinstance(node.func.value, ast.Name) and node.func.value.id == "self":
                        result.append(observation("source-compatibility", "WARNING",
                                                  "Self call references an unverified ORM lock method.",
                                                  path=path, line=node.lineno, symbol=node.func.attr,
                                                  correction="Verify the actual model extension point at the selected revision.",
                                                  evidence=[{"reference": "odoo/orm/models.py", "revision": observed}]))
    return result


def feature_discovery(scope, context):
    check = "discovery"
    query = context["query"]
    if not query or scope.source_state["state"] != "CURRENT" or scope.source is None:
        return [observation(check, "BLOCKED" if context["strict"] else "NOT_RUN",
                            "Discovery requires a feature query and current authorized indexed sources.",
                            correction="Supply the acceptance feature query and refresh the Phase 3 index.")]
    try:
        candidates = search_entities(scope.source, query, kinds={"module", "model", "method", "field", "view", "setting"},
                                     limit=80)
        candidates = [row for row in candidates if row.get("evidence", {}).get("freshness") == "CURRENT"]
        result = discover(candidates, query, limit=10)
    except (OSError, SourceIndexError, ValueError):
        return [observation(check, "BLOCKED", "Current source declarations could not be compared.")]
    matches = [row for row in result["candidates"] if row.get("module") not in scope.modules]
    return [observation(check, "WARNING" if matches else "PASS",
                        "Review indexed reuse candidates for business fit." if matches else
                        "No reusable candidate was identified by this query in current indexed declarations.",
                        evidence=[{"kind": row.get("kind"), "symbol": row.get("name"), "module": row.get("module"),
                                   "source": row.get("evidence")} for row in matches],
                        correction="Compare candidates with acceptance criteria before duplicating functionality." if matches else None)]


def _tree(data):
    try:
        return ast.parse(data)
    except (ValueError, SyntaxError, RecursionError):
        return ast.Module(body=[], type_ignores=[])


def _blank_source(data):
    return not data.removeprefix(b"\xef\xbb\xbf").strip()


def python_quality(scope, context):
    findings = []
    selected = _selected(scope, {".py"})
    for path, data in selected:
        if PurePosixPath(path).name != "__init__.py" and _blank_source(data):
            findings.append(observation("python-content", "FAIL", "Selected Python file is empty.",
                                        path=path, correction="Restore the implementation or remove the unused file."))
            continue
        try:
            compile(data, path, "exec", flags=ast.PyCF_ONLY_AST, dont_inherit=True)
            compile(data, path, "exec", dont_inherit=True)
        except (SyntaxError, ValueError, RecursionError, OverflowError) as error:
            findings.append(observation("python-syntax", "FAIL", "Python compiler rejected selected content.",
                                        path=path, line=getattr(error, "lineno", None),
                                        correction="Correct the syntax for the target Python environment."))
            continue
        findings.append(observation("python-syntax", "PASS", "Python AST and compilation succeeded.", path=path))
        for node in ast.walk(_tree(data)):
            if isinstance(node, ast.ImportFrom) and any(alias.name == "*" for alias in node.names):
                findings.append(observation("python-imports", "WARNING", "Wildcard import obscures imported names.",
                                            path=path, line=node.lineno, correction="Import used names explicitly."))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name != node.name.lower() and node.name not in {"setUp", "tearDown", "setUpClass", "tearDownClass"}:
                findings.append(observation("python-style", "WARNING", "Function name uses uppercase characters.",
                                            path=path, line=node.lineno, correction="Check the local naming convention."))
    return findings or [_base("python-syntax", False, "")]


def orm(scope, context):
    selected = {path for path, _ in _selected(scope, {".py"})}
    findings, examined = [], False
    declarations = list(_declarations(scope))
    models = {row.get("model") for _, row in declarations if row["kind"] == "model"}
    fields = {}
    methods = {}
    for _, row in declarations:
        target = row.get("model")
        if row["kind"] == "field":
            fields.setdefault(target, set()).add(row["name"])
        elif row["kind"] == "method":
            methods[(target, row["name"])] = row
    implicit_fields = {"id", "display_name", "create_uid", "create_date", "write_uid", "write_date"}
    for path, row in declarations:
        if path not in selected:
            continue
        if row["kind"] == "model":
            examined = True
        if row["kind"] == "field" and row.get("compute"):
            method = row.get("compute")
            target = row.get("model")
            method_row = methods.get((target, method)) if isinstance(method, str) else None
            if isinstance(method, str) and method_row is None:
                findings.append(_at("orm-depends", "WARNING", "Compute target is outside the local static declarations.",
                                    path, row, correction="Verify the target and its dependency declaration in inherited source."))
            dependencies = (method_row or {}).get("dependencies", [])
            missing = sorted({dependency for dependency in dependencies
                              if dependency.split(".", 1)[0] not in fields.get(target, set()) | implicit_fields})
            if missing:
                findings.append(_at("orm-depends", "WARNING", "Compute depends path begins with an unresolved local field.",
                                    path, row, evidence=[{"model": target, "dependencies": missing}],
                                    correction="Verify each dependency on the effective model and correct the declared path."))
    for path in selected:
        if scope.module_for(path) and "tests" not in PurePosixPath(path).parts:
            for node in ast.walk(_tree(scope.data[path])):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and (
                    node.func.attr in {"commit", "rollback"} and isinstance(node.func.value, ast.Attribute)
                    and node.func.value.attr == "cr"
                ):
                    findings.append(observation("orm-transaction", "WARNING", "Explicit cursor transaction control needs review.",
                                                path=path, line=node.lineno, correction="Verify transaction ownership and retries."))
    return [_base("orm", examined or bool(models), "Static Odoo model, inheritance and field declarations examined."), *findings]


def _csv(data):
    return csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)


def xml_frontend(scope, context):
    result = []
    declarations = list(_declarations(scope))
    identifiers = {row.get("xml_id") for _, row in declarations if row.get("xml_id")}
    templates = {row["name"] for _, row in declarations if row["kind"] == "template"
                 and not row.get("xml_id") and row.get("parent") != row["name"]}
    fields, methods, models = {}, {}, set()
    for _, row in declarations:
        target = row.get("model")
        if row["kind"] == "model" and row.get("inheritance") == "definition" and not row.get("inherits"):
            models.add(target)
        if row["kind"] in {"field", "method"}:
            (fields if row["kind"] == "field" else methods).setdefault(target, set()).add(row["name"])
    selected = _selected(scope, {".xml", ".csv", ".js", ".mjs", ".ts", ".jsx", ".tsx"})
    for path, data in selected:
        module = scope.module_for(path)
        if path.endswith(".csv"):
            try:
                rows = _csv(data)
                header = next(rows, [])
                malformed = not header or len(set(header)) != len(header)
                failing_line = 1
                for row in rows:
                    if row and len(row) != len(header):
                        malformed, failing_line = True, rows.line_num
                        break
            except (UnicodeError, csv.Error, OverflowError):
                malformed, failing_line = True, 1
            result.append(observation("csv", "FAIL" if malformed else "PASS",
                                      "CSV header or record structure is invalid." if malformed else "CSV records match their header.",
                                      path=path, line=failing_line if malformed else None))
            continue
        if not path.endswith(".xml"):
            if _blank_source(data):
                result.append(observation("frontend-content", "FAIL", "Selected frontend script is empty.",
                                          path=path, correction="Restore the script or remove the unused asset."))
                continue
            components, diagnostics = scope.parse(path)
            for component in components:
                template = component.get("template")
                if (module and component["kind"] == "component" and isinstance(template, str)
                        and template.startswith(module + ".") and template not in templates):
                    result.append(_at("owl-template", "WARNING", "No local template declaration for this component.",
                                      path, component, evidence=[{"template": template}],
                                      correction="Verify the t-name and XML asset bundle in the target browser."))
            result.append(observation("view-reference", "WARNING" if diagnostics else "NOT_RUN",
                                      "Frontend declarations were observed with unresolved syntax." if diagnostics else
                                      "Frontend compatibility requires a compatible configured tool or runtime.", path=path))
            continue
        rows, diagnostics = scope.parse(path)
        for issue in diagnostics:
            code = issue.get("code", "")
            fail = code in {"xml_syntax", "xml_unsafe"}
            result.append(observation("xml", "FAIL" if fail else "WARNING", issue["message"],
                                      path=path, line=issue.get("line_start")))
        if not diagnostics:
            result.append(observation("xml", "PASS", "XML parser accepted the selected declaration.", path=path))
        for row in rows:
            refs = [*(row.get("xml_refs") or []), *(row.get("groups") or []),
                    row.get("inherit_id"), row.get("parent"), row.get("action")]
            for ref in {item for item in refs if isinstance(item, str)}:
                if module and ref.startswith(module + ".") and ref not in identifiers and not ref.split(".", 1)[1].startswith("model_"):
                    result.append(_at("xml-reference", "FAIL", "Local XML ID has no matching declaration.", path, row,
                                      evidence=[{"reference": ref}], correction="Declare the local XML ID or correct the reference."))
            target = row.get("model")
            if row["kind"] != "view" or target not in models:
                continue
            implicit_fields = {"id", "display_name", "create_uid", "create_date", "write_uid", "write_date"}
            for field in sorted(set(row.get("fields", [])) - fields.get(target, set()) - implicit_fields):
                result.append(_at("view-reference", "WARNING", "View field is absent from the local model declarations.",
                                  path, row, evidence=[{"field": field, "model": target}],
                                  correction="Verify inherited and relationship-level field definitions."))
            for button in row.get("buttons", []):
                if button.get("type") == "object" and button.get("name") not in methods.get(target, set()):
                    result.append(_at("view-reference", "WARNING", "Object method is absent from local model declarations.",
                                      path, row, evidence=[{"method": button.get("name"), "model": target}],
                                      correction="Verify the bound button method on the effective model."))
    return result or [_base("xml", False, "")]


def _qualified(root, path):
    return (PurePosixPath(root) / path).as_posix()


def manifest(scope, context):
    result = []
    external = {}
    for module, root in scope.modules.items():
        path = _qualified(root, "__manifest__.py")
        if path not in scope.data:
            result.append(observation("manifest", "FAIL", "Affected addon has no readable manifest.", path=path))
            continue
        rows, issues = scope.parse(path)
        if issues or not rows:
            result.append(observation("manifest", "FAIL", "Manifest has no unambiguous static declaration.",
                                      path=path, evidence=[{"code": row["code"]} for row in issues]))
        if not rows:
            continue
        row = rows[0]
        if not row.get("display_name") or row.get("unresolved"):
            result.append(_at("manifest", "FAIL", "Manifest contains missing or invalid static metadata.", path, row,
                              evidence=[{"fields": sorted(row.get("unresolved", {}))}]))
        else:
            result.append(_at("manifest", "PASS", "Manifest dictionary and recognized metadata fields parsed.", path, row))
        if _qualified(root, "__init__.py") not in scope.data:
            result.append(observation("manifest-file", "FAIL", "Addon package initializer is missing.", path=path))
        if re.match(r"^[0-9]{2,}\.[0-9]+\.", row.get("version", "")) and not row["version"].startswith(scope.version + "."):
            result.append(_at("manifest", "WARNING", "Manifest version prefix differs from the selected target.", path, row))
        entries = row.get("data", []) + row.get("demo", [])
        declared_groups = {}
        for ix, rel in enumerate(entries):
            selected = _qualified(root, rel)
            if selected not in scope.data:
                result.append(observation("manifest-file", "FAIL", "Declared manifest data file is absent or unreadable.",
                                          path=path, evidence=[{"declaration": rel}]))
                continue
            for entry in scope.parse(selected)[0]:
                if entry["kind"] == "group":
                    declared_groups[entry["xml_id"]] = ix
        for ix, rel in enumerate(entries):
            selected = _qualified(root, rel)
            if selected not in scope.data:
                continue
            for entry in scope.parse(selected)[0]:
                ref = entry.get("group")
                if entry["kind"] == "access" and ref in declared_groups and declared_groups[ref] >= ix:
                    result.append(_at("manifest-order", "FAIL", "Local access group is loaded after its declaration is used.",
                                      selected, entry, evidence=[{"group": ref}]))
        for dependency in row.get("depends", []):
            if dependency == module:
                result.append(_at("manifest-dependency", "FAIL", "Addon depends on itself.", path, row))
                continue
            if dependency in scope.available_modules and scope.available_modules[dependency] is not None:
                continue
            if dependency not in external:
                try:
                    external[dependency] = bool(scope.source and scope.source_state["state"] == "CURRENT" and
                                                entities(scope.source, kinds={"module"}, name=dependency, limit=1))
                except (OSError, SourceIndexError, ValueError):
                    external[dependency] = False
            if not external[dependency] and not (dependency == "base" and scope.revision and _profile(scope)):
                result.append(_at("manifest-dependency", "WARNING", "Dependency availability is outside the inspected sources.",
                                  path, row, evidence=[{"module": dependency}]))
        for item in rows[1:]:
            target = item.get("path") or item.get("asset_path")
            if item["kind"] == "asset" and isinstance(target, str) and target.startswith(module + "/"):
                target = _qualified(root, target.split("/", 1)[1])
                if not any(fnmatchcase(name, target) for name in scope.inventory):
                    result.append(_at("manifest-asset", "FAIL", "Local asset pattern matches no scoped file.",
                                      path, item, evidence=[{"path": target}]))
    for cycle in _cycle_paths(scope.dependencies):
        result.append(observation("manifest-dependency", "FAIL", "Local addon dependency graph contains a cycle.",
                                  evidence=[{"modules": cycle}],
                                  correction="Remove the circular manifest dependency."))
    return result or [_base("manifest", False, "")]


def _access_columns(data):
    selected = {}
    records = _csv(data)
    header = next(records, [])
    while True:
        line = records.line_num + 1
        try:
            row = next(records)
        except StopIteration:
            break
        if len(row) == len(header):
            selected[line] = dict(zip(header, row))
    return header, selected


def _company_domain_fault(expression):
    if not expression:
        return False
    try:
        tree = ast.parse(expression, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return True
    for item in ast.walk(tree):
        if not isinstance(item, (ast.Tuple, ast.List)) or len(item.elts) != 3:
            continue
        field, operator, value = item.elts
        if not isinstance(field, ast.Constant) or not isinstance(field.value, str) or not (
            field.value == "company_id" or field.value.endswith(".company_id")
        ) or not isinstance(operator, ast.Constant) or not isinstance(value, ast.Name):
            continue
        if operator.value in {"in", "not in"} and value.id in {"company_id", "allowed_company_ids"}:
            return True
        if operator.value in {"=", "!="} and value.id in {"company_ids", "allowed_company_ids"}:
            return True
    return False


def _grant_targets(scope, rows, loaded, profile):
    """Collect declared grant targets, excluding group-less restrictions on the unified dialect."""
    targets = set()
    if profile:
        for path, entry in rows:
            if path not in loaded or entry["kind"] != "access" or not entry.get("operations"):
                continue
            if entry.get("record_model") != profile["access_model"]:
                continue
            if entry["record_model"] == "ir.access" and not entry.get("group"):
                continue
            target = entry.get("model") or (entry.get("model_ref") or "").rsplit(".", 1)[-1]
            targets.add((scope.module_for(path), target))
    return targets


def access_control(scope, context):
    rows = list(_declarations(scope))
    profiles = {"ir.model.access", "ir.access"}
    files = [(path, scope.data[path]) for path in _declared_paths(scope)
             if PurePosixPath(path).suffix == ".csv" and PurePosixPath(path).stem.split("-", 1)[0] in profiles]
    sensitive = re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9]{32,}|sk_live_[A-Za-z0-9]{20,})\b")
    result = [observation("security-leak", "FAIL", "Content resembles a private key or live token.",
                          path=path, correction="Remove the credential and follow the project's rotation process.")
              for path, content in _selected(scope, {".py", ".xml", ".csv", ".js", ".mjs", ".ts"})
              if sensitive.search(content)]
    profile = _profile(scope)
    groups = {entry["name"] for _, entry in rows if entry["kind"] == "group"}
    known_models = {entry["name"] for _, entry in rows if entry["kind"] == "model"}
    manifests = {scope.module_for(path): set(row.get("data", []))
                 for path, row in rows if row["kind"] == "module"}
    loaded = {_qualified(scope.modules[module], name) for module, names in manifests.items() for name in names}
    grants = _grant_targets(scope, rows, loaded, profile)
    for path, row in rows:
        model = row["name"]
        if row["kind"] == "model" and row.get("inheritance") == "definition" and row.get("model_type") == "regular" and (
            (scope.module_for(path), model) not in grants and
            (scope.module_for(path), "model_" + model.replace(".", "_")) not in grants
        ):
            result.append(_at("access-model", "WARNING", "No local access coverage was identified for this model.",
                              path, row, correction="Verify server-side model access and applicable inherited declarations."))
    if not files and not any(row["kind"] in {"access", "rule"} for _, row in rows):
        return result or [_base("access-schema", False, "")]
    if profile is None:
        result.append(observation("access-schema", "BLOCKED" if context["strict"] else "NOT_RUN",
                                  "No verified access dialect covers the exact target and revision.",
                                  correction="Select verified source evidence for the target before confirming access conventions."))
        return result
    allowed = profile["access_model"]
    unified = allowed == "ir.access"
    evidence = [{"source_revision": profile["revision"], "references": profile["references"]}]
    for path, entry in rows:
        if unified and entry["kind"] == "rule":
            result.append(_at("access-schema", "WARNING", "A separate record rule differs from the sampled unified declarations.",
                              path, entry, evidence=evidence, correction="Review the model and loader on this target."))
        if path.endswith(".xml") and entry["kind"] == "access" and entry.get("record_model") in profiles - {allowed}:
            result.append(_at("access-schema", "FAIL", "XML access declaration targets a different version-specific model.",
                              path, entry, evidence=evidence))
        if path.endswith(".xml") and entry["kind"] in {"access", "rule"}:
            if ("operation" in entry.get("unresolved_refs", []) or None in entry["permissions"].values()
                    or not unified and entry.get("operation")):
                result.append(_at("access-operation", "FAIL", "Incompatible XML permission declaration.",
                                  path, entry, evidence=evidence))
            if "group_id" in entry.get("unresolved_refs", []):
                result.append(_at("access-group", "WARNING", "XML access group requires review.",
                                  path, entry, evidence=evidence))
    for path, data in files:
        module = scope.module_for(path)
        rel = PurePosixPath(path).relative_to(scope.modules[module]).as_posix()
        if PurePosixPath(path).stem.split("-", 1)[0] != allowed:
            result.append(observation("access-filename", "FAIL", "Access filename targets a different version-specific model.",
                                      path=path, correction=f"Use the verified {profile['file']} declaration dialect.", evidence=evidence))
            continue
        if rel not in manifests.get(module, set()):
            result.append(observation("access-loading", "FAIL", "Access file is missing from the manifest's data declarations.",
                                      path=path, evidence=evidence))
        try:
            header, records = _access_columns(data)
            normalized = {item.replace(":id", "/id") for item in header}
            expected = {item.replace(":id", "/id") for item in profile["headers"]}
        except (UnicodeError, csv.Error):
            header, records, normalized, expected = [], {}, set(), {"id"}
        conflicting = {"perm_read", "perm_create", "perm_write", "perm_unlink"} if unified else {"domain", "operation"}
        if len(header) != len(normalized) or not expected <= normalized or normalized & conflicting:
            result.append(observation("access-schema", "FAIL", "CSV headers do not implement the verified access dialect.",
                                      path=path, line=1, evidence=evidence))
            continue
        result.append(observation("access-schema", "PASS", "CSV headers implement the verified access dialect.",
                                  path=path, line=1, evidence=evidence))
        declarations, diagnostics = scope.parse(path)
        for issue in diagnostics:
            if issue["code"] != "csv_operation":
                result.append(observation("access-schema", "FAIL", issue["message"], path=path,
                                          line=issue.get("line_start"), evidence=evidence))
        for entry in declarations:
            cols = records.get(entry["line_start"], {})
            unresolved = set(entry.get("unresolved_refs", []))
            ref = entry.get("group")
            model = entry.get("model") or entry.get("model_hint")
            if "model_id" in unresolved or not unified and entry.get("model_ref") in known_models or unified and (
                not model or not re.fullmatch(r"[a-z_][a-z0-9_.]*", model)
                or model.startswith("model_") and model[6:].replace("_", ".") in known_models
            ):
                result.append(_at("access-model", "FAIL", "Access record has an invalid target model reference.", path, entry))
            elif unified and model not in known_models:
                result.append(_at("access-model", "WARNING", "Access target model is outside the local declarations.",
                                  path, entry, evidence=[{"model": model}]))
            if "group_id" in unresolved or ref and ref.startswith(module + ".") and ref not in groups:
                result.append(_at("access-group", "FAIL", "Access group reference cannot be resolved locally.", path, entry))
            if unified and "name" in unresolved:
                result.append(_at("access-schema", "FAIL", "Unified access requires a declaration name.", path, entry))
            operation = cols.get("operation", "")
            if unresolved & {"operation", "permissions"} or unified and not re.fullmatch(r"(?=.)c?r?u?d?", operation):
                result.append(_at("access-operation", "FAIL", "Access operation encoding differs from the verified dialect.", path, entry))
            domain = entry.get("domain") or {}
            if domain.get("kind") == "unresolved" or unified and _company_domain_fault(cols.get("domain")):
                result.append(_at("access-domain", "FAIL", "Access domain uses an unverified expression or company variable.",
                                  path, entry, evidence=evidence))
    return result or [observation("access-schema", "PASS", "Static XML access model matches the verified dialect.")]


def _restrictions(scope, profile):
    """Recognize only loaded, global, all-operation restrictions on the selected dialect."""
    if not profile:
        return set()
    unified = profile["access_model"] == "ir.access"
    loaded = {_qualified(scope.modules[scope.module_for(path)], name) for path, row in _declarations(scope)
              if row["kind"] == "module" for name in row.get("data", [])}
    restrictions = set()
    for path in sorted(loaded & scope.data.keys()):
        if unified and path.endswith(".csv") and PurePosixPath(path).stem.split("-", 1)[0] == "ir.access":
            try:
                for row in csv.DictReader(io.StringIO(scope.data[path].decode("utf-8-sig"), newline=""), strict=True):
                    if not (row.get("group_id/id") or row.get("group_id:id") or row.get("group_id")) and (
                        row.get("active", "1") in {"1", "True", "true"} and row.get("operation") == "crud"
                    ) and (
                        _company_domain(row.get("domain"), profile["company_context"])
                    ):
                        restrictions.add(row.get("model_id"))
            except (UnicodeError, csv.Error):
                continue
        if path.endswith(".xml"):
            for root in _read_xml(scope.data[path])[0]:
                for node in root.walk():
                    if node.tag != "record" or node.attrs.get("model") != ("ir.access" if unified else "ir.rule"):
                        continue
                    fields = _fields(node)
                    domain = "domain" if unified else "domain_force"
                    if fields.keys() & {"groups", "group_id"} or "model_id" not in fields or domain not in fields:
                        continue
                    if unified and ("operation" not in fields or fields["operation"].scalar() != "crud"):
                        continue
                    if any((value.attrs.get("eval") or value.scalar()) not in {"1", "True"} for name, value
                           in fields.items() if name.startswith("perm_") or name == "active"):
                        continue
                    ref = fields["model_id"].attrs.get("ref", "").rsplit(".", 1)[-1]
                    if _company_domain(fields[domain].scalar(), "company_ids"):
                        restrictions.add(ref if ref.startswith("model_") else fields["model_id"].scalar())
    return restrictions


def multi_company(scope, context):
    rows = list(_declarations(scope))
    models = {row.get("model") for _, row in rows if row["kind"] == "field" and row["name"] == "company_id"}
    profile = _profile(scope)
    restrictions = _restrictions(scope, profile)
    results = []
    for model in sorted(models - {None}):
        recognized = bool({model, "model_" + model.replace(".", "_")} & restrictions)
        results.append(observation("company-restriction", "PASS" if recognized else "WARNING",
                                   "Recognized static company restriction." if recognized else
                                   "No simple company restriction was recognized for this model.", symbol=model,
                                   correction=None if recognized else "Verify effective access and cross-company rules."))
    for path, row in rows:
        if row["kind"] == "field" and row.get("model") in models and row.get("comodel") in models and (
            row.get("relational") and not row.get("check_company")
        ):
            results.append(_at("company-consistency", "WARNING", "Company-owned relation needs consistency review.",
                               path, row, correction="Verify company checking for writes and related defaults."))
    if models or context["strict"] or context["runtime"] is not None:
        results.append(_runtime_check("multi-company-runtime", "multi_company", context))
    return results or [_base("company-restriction", False, "")]


def performance(scope, context):
    findings = []
    names = {"search", "search_count", "search_read", "read_group", "_read_group", "create", "write", "unlink"}
    selected = _selected(scope, {".py"})
    for path, data in selected:
        if not scope.module_for(path) or "tests" in PurePosixPath(path).parts:
            continue
        seen = set()
        for loop in ast.walk(_tree(data)):
            if not isinstance(loop, (ast.For, ast.AsyncFor, ast.While)):
                continue
            for node in ast.walk(loop):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and (
                    node.func.attr in names and node.lineno not in seen
                ):
                    seen.add(node.lineno)
                    findings.append(observation("performance", "WARNING", "Possible ORM operation inside a loop.",
                                                path=path, line=node.lineno, symbol=node.func.attr,
                                                correction="Review batching with representative data and query measurements."))
    return findings or [_base("performance", selected, "Inspected selected AST for common repeated ORM operations.")]


def _runtime_check(check, runner_key, context, *, counts=False):
    runtime = context["runtime"]
    if runtime is None:
        return observation(check, "BLOCKED" if context["strict"] or context["runtime_requested"] else "NOT_RUN",
                           context["runtime_reason"], method="odoo-native",
                           correction="Collect a trusted local runner result for the exact module, revision and workflow scope.")
    raw_check = runtime.get("checks", {}).get(runner_key, "NOT_RUN")
    state = raw_check if isinstance(raw_check, str) else raw_check.get("status", "NOT_RUN")
    if state not in {"PASS", "FAIL", "BLOCKED", "NOT_RUN", "NOT_APPLICABLE"}:
        state = "BLOCKED"
    test_counts = runtime.get("test_counts", {})
    if state == "PASS" and counts:
        count = test_counts.get("install", {})
        if not count.get("native_methods", 0) or not count.get("total", 0) or count.get("failures", 0) or count.get("errors", 0):
            state = "BLOCKED"
    if context["strict"] and state == "NOT_APPLICABLE":
        state = "BLOCKED"
    message = {"PASS": "Trusted runner recorded this exact operation and its required assertions.",
               "FAIL": "Trusted runner recorded a failure for this operation.",
               "BLOCKED": "Required runner assertions were unavailable or incomplete.",
               "NOT_RUN": "Runner did not execute this operation.",
               "NOT_APPLICABLE": "Runner determined this operation did not apply."}[state]
    return observation(check, state, message, method="odoo-native",
                       evidence=[{"request_id": context["runtime_requested"], "operation": runner_key,
                                  "result_fingerprint": runtime["result_digest"],
                                  "test_counts": test_counts} if counts else
                                 {"request_id": context["runtime_requested"], "operation": runner_key,
                                  "result_fingerprint": runtime["result_digest"]}])


def _has_test_declaration(data):
    body = _tree(data).body
    groups = [body] + [node.body for node in body if isinstance(node, ast.ClassDef)]
    return any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")
               for group in groups for node in group)


def automated_tests(scope, context):
    tests = [path for path in sorted(scope.data) if scope.module_for(path)
             and PurePosixPath(path).suffix == ".py" and "tests" in PurePosixPath(path).parts
             and PurePosixPath(path).name.startswith("test_") and _has_test_declaration(scope.data[path])]
    result = [observation("test-selection", "PASS" if tests else "WARNING" if scope.modules else "NOT_APPLICABLE",
                          "Selected existing addon test declarations." if tests else "No scoped addon test declarations were found.",
                          evidence=[{"path": path} for path in tests[:50]])]
    if scope.modules or context["strict"] or context["runtime_requested"]:
        result += [_runtime_check("module-tests", "run_module_tests", context, counts=True),
                   _runtime_check("concurrency", "concurrency", context)]
    return result


def install_upgrade(scope, context):
    return [_runtime_check(check, operation, context) for check, operation in (
        ("clean-install", "clean_install"), ("module-upgrade", "module_upgrade"), ("data-persistence", "data_persistence"),
    )]


def readiness(scope, context):
    """Check available release evidence and retain Phase 6's local approval boundary."""
    check, run_id = "readiness", context["workflow_run_id"]
    message = "Readiness requires admitted criterion, review and rollback evidence with a current human decision."
    evidence, correction = [], "Record the missing release evidence and review the exact candidate."
    if run_id:
        from .workflow_engine import _binding, _observed_files

        try:
            store = WorkflowStore(scope.project)
            snapshot = store.snapshot(run_id)
            verified = [record for record in store.artifacts(run_id)
                        if verify_artifact(record, project_id=scope.project_id, run_id=run_id)
                        and record.get("source_revision") == scope.revision]
            evidence.append({"workflow_run_id": run_id, "workflow_state": snapshot["state"],
                             "integrity_checked_artifact_types": sorted({row["kind"] for row in verified}),
                             "outstanding_stage_ids": sorted({row for row, data in snapshot["stages"].items()
                                                                if data["state"] in {"FAILED", "BLOCKED", "REJECTED"}})})
            observed = _observed_files(scope.project, snapshot["task"], snapshot["permissions"])
            if observed != snapshot["files"] or snapshot["source_revision"] != scope.revision:
                evidence.append({"release_approval": "STALE_INPUTS"})
            else:
                gate = next((row for row in snapshot["plan"]["stages"] if row["type"] == "approval"
                             and row.get("action") == "acknowledge-readiness-assessment"), None)
                if gate is not None:
                    source = SimpleNamespace(artifacts=lambda stage: [row for row in verified if row["stage_id"] == stage])
                    decision = approval_status(store.approvals(run_id, gate["id"]), _binding(snapshot, source, gate))
                    evidence.append({"release_approval": decision, "approval_stage_id": gate["id"]})
                else:
                    evidence.append({"release_approval": "UNAVAILABLE"})
        except (OSError, ValueError, KeyError):
            evidence.append({"workflow_readiness": "UNVERIFIED"})
    return [observation(check, "BLOCKED" if context["strict"] else "NOT_RUN", message,
                        method="workflow-ledger", evidence=evidence, correction=correction)]


OPERATIONS = dict(zip((f"QG-{number:02d}" for number in range(1, 13)), (
    source_version, feature_discovery, python_quality, orm, xml_frontend, manifest, access_control,
    multi_company, performance, automated_tests, install_upgrade, readiness,
)))
