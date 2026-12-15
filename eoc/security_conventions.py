"""Static source-backed checks for advertised Odoo access declaration conventions."""

from __future__ import annotations

import ast
import json
import re

from .distribution import resource_root

CATALOG = resource_root() / "configurations/odoo-security-conventions.json"
FIELDS = ("file", "access_model", "headers", "model_reference", "group_reference", "operation_encoding")
RECORD = "EOC-ACCESS "
HISTORICAL = re.compile(r"^(historical|legacy|migration|previous design)\b", re.IGNORECASE)
COMPANY_FIELD = re.compile(r"(?:[a-z_][a-z0-9_]*\.)*company_id\Z")


def access_profile(version, edition, revision):
    """Compare only the exact reviewed scope. An arbitrary revision is not a match."""
    profiles = json.loads(CATALOG.read_text(encoding="utf-8"))["profiles"]
    return next((p for p in profiles if (p["version"], p["edition"], p["revision"]) ==
                 (version, edition, revision)), None)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate declaration key")
        result[key] = value
    return result


def _company_domain(text, variable):
    """Recognize a simple selected-company restriction without evaluating model text."""
    if not isinstance(text, str) or len(text) > 512:
        return False
    try:
        tree = ast.parse(text, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return False
    if not isinstance(tree, ast.List) or len(tree.elts) != 1 or not isinstance(tree.elts[0], ast.Tuple):
        return False
    term = tree.elts[0].elts
    return (
        len(term) == 3 and all(isinstance(node, ast.Constant) and isinstance(node.value, str) for node in term[:2])
        and COMPANY_FIELD.fullmatch(term[0].value) is not None and term[1].value == "in"
        and isinstance(term[2], ast.Name) and term[2].id == variable
    )


def _check_record(record, profile):
    errors = [f"{field} differs from the verified convention" for field in FIELDS if record.get(field) != profile[field]]
    recognized = set(FIELDS)
    if profile["operation_encoding"] == "ordered-crud":
        recognized.update(("grant_operation", "restriction_operation", "company_domain"))
        grant = record.get("grant_operation")
        if not isinstance(grant, str) or not re.fullmatch(r"(?=.)c?r?u?d?", grant):
            errors.append("grant_operation must be a nonempty canonical CRUD subset")
        if record.get("restriction_operation") != "crud" or not _company_domain(
            record.get("company_domain"), profile["company_context"]
        ):
            errors.append("company restriction must cover all operations and use active company IDs")
    if set(record) - recognized:
        errors.append("access declaration contains unexpected fields")
    return errors


def verify_security_design(outputs, *, version, edition, revision):
    """Verify a design contract against an exact source profile, without claiming effective access."""
    security = outputs.get("security_design")
    if not isinstance(security, list) or not all(isinstance(line, str) for line in security):
        return {"status": "UNVERIFIED", "findings": ["no typed security design was submitted"]}
    profile = access_profile(version, edition, revision)
    if profile is None:
        return {"status": "UNVERIFIED", "findings": ["no verified access profile for this exact source scope"]}
    report = {"edition": edition, "version": version, "source_revision": revision,
              "references": profile["references"], "runtime_verification": "NOT RUN"}
    profiles = json.loads(CATALOG.read_text(encoding="utf-8"))["profiles"]
    other_files = {p["file"].rsplit("/", 1)[-1] for p in profiles if p["file"] != profile["file"]}
    filenames = set()
    for area in ("module_structure", "dependencies", "security_design"):
        lines = outputs.get(area)
        for line in lines if isinstance(lines, list) else ():
            if isinstance(line, str) and not HISTORICAL.match(line.lstrip()):
                filenames.update(re.findall(r"[a-z0-9_.-]+\.csv\b", line))
    conflicts = sorted(filenames & other_files)
    if conflicts:
        return {**report, "status": "FAIL", "findings": ["Different-version access file in active design: " +
                                                        ", ".join(conflicts)]}
    records = [line.removeprefix(RECORD) for line in security if line.startswith(RECORD)]
    if not records:
        return {**report, "status": "UNVERIFIED", "findings": ["no EOC-ACCESS convention record was submitted"]}
    if len(records) != 1:
        return {**report, "status": "FAIL", "findings": ["expected exactly one EOC-ACCESS convention record"]}
    try:
        record = json.loads(records[0], object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        record = None
    if not isinstance(record, dict):
        return {**report, "status": "FAIL", "findings": ["invalid EOC-ACCESS convention record"]}
    findings = _check_record(record, profile)
    return {**report, "status": "FAIL" if findings else "PASS", "findings": findings, "declaration": record}
