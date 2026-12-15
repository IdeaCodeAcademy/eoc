"""Declarative quality scopes with inherited, non-waivable checks."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from pathlib import Path

from .distribution import resource_root
from .rules import load_catalog, read_json, safe_path

ROOT = resource_root()
REGISTRY = "configurations/quality-registry.yaml"
STATUSES = ("FAIL", "BLOCKED", "WARNING", "NOT_RUN", "PASS", "NOT_APPLICABLE")
GATE_OPERATIONS = dict(zip(
    (f"QG-{number:02d}" for number in range(1, 13)),
    ("source-version", "discovery", "python", "orm", "xml-frontend", "manifest", "access-control",
     "multi-company", "performance", "automated-tests", "install-upgrade", "readiness"),
))
TOOLS = frozenset({"ruff", "pylint", "pylint-odoo", "eslint", "git", "eoc"})
BUILTINS = ("FAST", "STANDARD", "STRICT")
PROFILE_NAME = re.compile(r"[A-Z][A-Z0-9_-]{1,39}\Z")
CHECK_NAME = re.compile(r"[a-z][a-z0-9-]{1,47}\Z")


@dataclass(frozen=True)
class QualityCatalog:
    gates: dict
    profiles: dict


def _choices(value, scope):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError("quality configuration requires an array of identifiers")
    if len(set(value)) != len(value) or not set(value) <= set(scope):
        raise ValueError("quality configuration contains unknown or duplicate identifiers")
    return set(value)


def _load(root: Path, name: str) -> dict:
    with safe_path(root, name).open("rb") as handle:
        raw = handle.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError("quality configuration is larger than 256 KiB")
    result = read_json(raw.decode("utf-8-sig"))
    if not isinstance(result, dict) or type(result.get("schema_version")) is not int or result["schema_version"] != 1:
        raise ValueError("unsupported quality configuration schema")
    return result


def _profiles(raw, allowed):
    if not isinstance(raw, dict) or len(raw) > 64:
        raise ValueError("quality profiles must be a bounded object")
    resolved = dict(allowed)
    for name, row in raw.items():
        if not PROFILE_NAME.fullmatch(name) or name in resolved or not isinstance(row, dict):
            raise ValueError("quality profile must use a new name")
        if set(row) - {"required_tools"} != {"extends", "gates", "required_gates", "tools"}:
            raise ValueError("quality profile has unknown or missing fields")
        parent = row["extends"]
        if parent is not None and (not isinstance(parent, str) or parent not in resolved):
            raise ValueError("quality profile must extend a previously defined profile")
        inherited = resolved.get(parent, {"gates": [], "required_gates": [], "tools": [],
                                          "required_tools": [], "strict": False})
        gates = _choices(row["gates"], GATE_OPERATIONS) | set(inherited["gates"])
        required = _choices(row["required_gates"], gates) | set(inherited["required_gates"])
        tools = _choices(row["tools"], TOOLS) | set(inherited["tools"])
        required_tools = _choices(row.get("required_tools", []), tools) | set(inherited["required_tools"])
        tool_gates = {"ruff": "QG-03", "pylint": "QG-03", "pylint-odoo": "QG-03", "git": "QG-03",
                      "eoc": "QG-03", "eslint": "QG-05"}
        if any(tool_gates[tool] not in gates for tool in tools):
            raise ValueError("configured tool requires its corresponding quality gate")
        resolved[name] = {"extends": parent, "gates": sorted(gates), "required_gates": sorted(required),
                          "tools": sorted(tools), "required_tools": sorted(required_tools),
                          "strict": name == "STRICT" or inherited["strict"]}
    return resolved


def load_quality_catalog(root: Path = ROOT, *, project: Path | None = None,
                         organization_config: str | None = None, project_config: str | None = None) -> QualityCatalog:
    raw = _load(root, REGISTRY)
    if set(raw) != {"schema_version", "gates", "profiles"} or not isinstance(raw["gates"], list):
        raise ValueError("invalid quality gate registry")
    rule_ids = {rule.id for rule in load_catalog(root).rules}
    gates = {}
    for row in raw["gates"]:
        if not isinstance(row, dict) or set(row) != {"id", "name", "operation", "scope", "rules", "checks"}:
            raise ValueError("invalid quality gate metadata")
        gate = row["id"]
        if not isinstance(gate, str) or gate in gates or GATE_OPERATIONS.get(gate) != row["operation"]:
            raise ValueError("quality gate used an unregistered operation")
        if any(not isinstance(row[key], str) or not row[key].strip() for key in ("name", "scope")):
            raise ValueError("quality gate must declare its name and scope")
        if not _choices(row["rules"], rule_ids) or not isinstance(row["checks"], list) or not row["checks"] or any(
            not isinstance(check, str) or not CHECK_NAME.fullmatch(check) for check in row["checks"]
        ) or len(set(row["checks"])) != len(row["checks"]):
            raise ValueError("quality gate must reference valid rules and unique check identifiers")
        gates[gate] = row
    if set(gates) != set(GATE_OPERATIONS) or not isinstance(raw["profiles"], dict) or tuple(raw["profiles"]) != BUILTINS:
        raise ValueError("the canonical quality gates and profiles must all be defined")
    profiles = _profiles(raw["profiles"], {})
    if not all(profiles[child]["extends"] == parent for parent, child in itertools.pairwise(BUILTINS)):
        raise ValueError("canonical quality profile inheritance is invalid")
    for path in (organization_config, project_config):
        if path is None:
            continue
        if project is None:
            raise ValueError("quality extensions require a project directory")
        extension = _load(project, path)
        if set(extension) != {"schema_version", "profiles"} or not isinstance(extension["profiles"], dict):
            raise ValueError("quality extensions may only define additive profiles")
        if any(not isinstance(row, dict) or row.get("extends") is None for row in extension["profiles"].values()):
            raise ValueError("quality extension profiles must inherit mandatory gates")
        profiles = _profiles(extension["profiles"], profiles)
    return QualityCatalog(gates, profiles)


def aggregate(results: list[dict]) -> dict:
    """Keep each observation and block on failed or unavailable required checks."""
    counts = {status: 0 for status in STATUSES}
    for result in results:
        counts[result["status"]] += 1
    if any(result["required"] and result["status"] == "FAIL" for result in results):
        status = "FAIL"
    elif any(result["required"] and result["status"] in {"BLOCKED", "NOT_RUN"} for result in results):
        status = "BLOCKED"
    elif any(result["status"] in {"FAIL", "BLOCKED", "WARNING"} for result in results):
        status = "WARNING"
    elif counts["PASS"]:
        status = "PASS"
    elif counts["NOT_RUN"]:
        status = "NOT_RUN"
    else:
        status = "NOT_APPLICABLE"
    return {"status": status, "blocking": status in {"FAIL", "BLOCKED"}, "summary": counts}
