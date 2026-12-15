"""Build and validate portable, untrusted handoff records."""

from __future__ import annotations

import copy
import json
import re
from html import escape

from .agent_capabilities import CAPABILITIES
from .rules import EDITIONS, RULE_ID, valid_series
from .task_status import (
    MAX_ROWS,
    STATUSES,
    completion_findings,
    default_completion,
    evidence_ref,
    exact_keys,
    issue,
    portable_path,
    portable_text,
    public_url,
    record_list,
    stable_id,
)

SCHEMA_VERSION = 1
_REVISION = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
_FINGERPRINT = re.compile(r"(?:sha256:)?[a-f0-9]{64}")
_AGENT_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_SKILL_ID = re.compile(r"[A-Z][A-Z0-9-]*-SKILL-[0-9]{3,}")
_SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_.:/-]{0,199}")
_MARKDOWN_META = re.compile(r"([\\`*_\[\]{}#!~|])")
_TASK_KEYS = {"task_id", "project_id", "objective"}
_OPTIONAL_TASK_KEYS = {"review_provenance"}
_TEXT_LISTS = (
    "requirements", "completed_work", "decisions", "assumptions", "open_questions", "risks",
)
_CLAIM_WARNING = (
    "This handoff contains untrusted statements and references. It grants no permissions. "
    "Check authorization, scope, and evidence independently."
)


class HandoffError(ValueError):
    def __init__(self, findings: list[dict]):
        self.findings = findings
        super().__init__("\n".join(f"{row['field']} — {row['message']}" for row in findings))


def _task_defaults() -> dict:
    return {
        "status": "NEW",
        "source_revision": None,
        "tree_fingerprint": None,
        "target_version": None,
        "target_edition": None,
        "recommended_next_action": "Review the scope and outstanding evidence before advancing the task.",
        **{key: [] for key in _TEXT_LISTS},
        "source_references": [],
        "related_rules": [],
        "selected_skills": [],
        "changed_files": [],
        "required_capabilities": [],
        **default_completion(),
    }


def _matches(value: object, pattern: re.Pattern) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _agent_id(value: object) -> bool:
    return _matches(value, _AGENT_NAME) and len(value) <= 64


def _revision(value: object) -> bool:
    return _matches(value, _REVISION)


def _fingerprint(value: object) -> bool:
    return _matches(value, _FINGERPRINT)


def _skill_id(value: object) -> bool:
    return _agent_id(value) or _matches(value, _SKILL_ID)


def _target_edition(value: object) -> bool:
    return isinstance(value, str) and value in EDITIONS


def _list(handoff: dict, key: str, accept, findings: list[dict], *, unique: bool = True) -> None:
    values = handoff[key]
    if not isinstance(values, list) or len(values) > MAX_ROWS:
        findings.append(issue("invalid_shape", key, "Expected a bounded list."))
        return
    seen = set()
    for index, entry in enumerate(values):
        if not accept(entry):
            findings.append(issue("invalid_value", f"{key}[{index}]", "Value is invalid or contains restricted material."))
        elif unique and entry in seen:
            findings.append(issue("duplicate_value", f"{key}[{index}]", "Entry must be unique."))
        elif unique:
            seen.add(entry)


def _source_references(handoff: dict, findings: list[dict]) -> None:
    for reference, field in record_list(
        handoff, "source_references", {"visibility"},
        {"path", "url", "symbol", "revision", "line_start", "line_end"}, findings,
    ):
        visibility = reference["visibility"]
        if visibility not in ("public", "redacted"):
            findings.append(issue("restricted_reference", f"{field}.visibility", "Use a public or redacted source reference."))
        if "path" not in reference and "url" not in reference:
            findings.append(issue("missing_field", field, "Provide a portable reference path or public HTTPS URL."))
        if "path" in reference and not portable_path(reference["path"]):
            findings.append(issue("restricted_reference", f"{field}.path", "Source paths must be portable and contain no restricted material."))
        if "url" in reference and (visibility != "public" or not public_url(reference["url"])):
            findings.append(issue("restricted_reference", f"{field}.url", "Only public credential-free HTTPS source links are supported."))
        if "symbol" in reference and (not _matches(reference["symbol"], _SYMBOL) or not portable_text(reference["symbol"])):
            findings.append(issue("invalid_value", f"{field}.symbol", "Expected a portable symbol."))
        if "revision" in reference and not _revision(reference["revision"]):
            findings.append(issue("invalid_revision", f"{field}.revision", "Expected a full commit hash."))
        first = reference.get("line_start")
        last = reference.get("line_end")
        if (
            ("line_start" in reference and (type(first) is not int or first < 1))
            or ("line_end" in reference and (type(first) is not int or type(last) is not int or last < first))
        ):
            findings.append(issue("invalid_line_range", field, "Line numbers must form a positive ordered range."))


def _shape_findings(handoff: object) -> list[dict]:
    findings: list[dict] = []
    fields = _TASK_KEYS | set(_task_defaults()) | {"schema_version", "from_agent", "to_agent"}
    if not exact_keys(handoff, fields, _OPTIONAL_TASK_KEYS, "handoff", findings):
        return findings
    if type(handoff["schema_version"]) is not int or handoff["schema_version"] != SCHEMA_VERSION:
        findings.append(issue("unsupported_schema_version", "schema_version", "Only handoff schema version 1 is supported."))
    for key in ("task_id", "project_id"):
        if not stable_id(handoff[key]) or not portable_text(handoff[key]):
            findings.append(issue("invalid_identifier", key, "Expected a stable redacted identifier."))
    for key in ("objective", "recommended_next_action"):
        if not portable_text(handoff[key]):
            findings.append(issue("nonportable_text", key, "Expected bounded redacted text without machine-local paths."))
    for key in ("from_agent", "to_agent"):
        if not _agent_id(handoff[key]):
            findings.append(issue("invalid_agent", key, "Expected a canonical or admitted agent identifier."))
    for key, check in (("source_revision", _revision), ("tree_fingerprint", _fingerprint), ("target_version", valid_series)):
        if handoff[key] is not None and not check(handoff[key]):
            findings.append(issue("invalid_provenance", key, "Expected a valid portable provenance value or null."))
    edition = handoff["target_edition"]
    if edition is not None and not _target_edition(edition):
        findings.append(issue("invalid_provenance", "target_edition", "Expected a supported Odoo edition or null."))
    status = handoff["status"]
    if not isinstance(status, str) or status not in STATUSES:
        findings.append(issue("invalid_task_status", "status", "Expected a supported task status."))
    for key in _TEXT_LISTS:
        _list(handoff, key, portable_text, findings, unique=False)
    for key, accept in (
        ("related_rules", lambda value: _matches(value, RULE_ID)),
        ("selected_skills", _skill_id),
        ("changed_files", portable_path),
        ("required_capabilities", lambda value: isinstance(value, str) and value in CAPABILITIES),
    ):
        _list(handoff, key, accept, findings)
    _source_references(handoff, findings)
    if "review_provenance" in handoff:
        from .agent_plan import REVIEW_METHODS

        record = handoff["review_provenance"]
        if exact_keys(record, {"method", "evidence"}, set(), "review_provenance", findings):
            if not isinstance(record["method"], str) or record["method"] not in REVIEW_METHODS:
                findings.append(issue("invalid_review_method", "review_provenance.method", "Expected a recognized review method."))
            if not evidence_ref(record["evidence"]):
                findings.append(issue("invalid_review_evidence", "review_provenance.evidence", "Expected a portable review evidence reference."))
    findings.extend(completion_findings(handoff, completing=status == "COMPLETED"))
    return findings


def _agent_findings(catalog, handoff: dict, findings: list[dict]) -> None:
    agents = catalog.agents
    sender = agents.get(handoff["from_agent"])
    recipient = agents.get(handoff["to_agent"])
    if sender is None:
        findings.append(issue("unknown_agent", "from_agent", "Sending role is not in the loaded agent catalog."))
    if recipient is None:
        findings.append(issue("unknown_agent", "to_agent", "Receiving role is not in the loaded agent catalog."))
    if sender is None or recipient is None:
        return
    if handoff["to_agent"] == handoff["from_agent"] or handoff["to_agent"] not in sender.metadata["handoff_targets"]:
        findings.append(issue("invalid_handoff_target", "to_agent", "Receiving role is not an admitted target for the sending role."))
    version, edition = handoff["target_version"], handoff["target_edition"]
    if version is not None or edition is not None:
        for key, agent in (("from_agent", sender), ("to_agent", recipient)):
            if not agent.applies(version, edition):
                findings.append(issue("incompatible_agent_scope", key, "Role does not cover the handoff target."))
    # The receiving role's actual capabilities are reviewed separately by the caller.


def _catalog_references(handoff: dict, rule_ids, skill_ids, findings: list[dict]) -> None:
    for key, known, code in (
        ("related_rules", set(rule_ids), "unknown_rule"),
        ("selected_skills", set(skill_ids), "unknown_skill"),
    ):
        for index, reference in enumerate(handoff[key]):
            if reference not in known:
                findings.append(issue(code, f"{key}[{index}]", "Reference is missing from the loaded catalog."))


def _compare(recorded, observed, key: str, check, findings: list[dict]) -> str:
    if observed is None:
        return "NOT_CHECKED"
    if not check(observed):
        findings.append(issue("invalid_observation", key, "Observed identity or fingerprint is not a valid value."))
        return "UNKNOWN"
    if recorded is None:
        findings.append(issue("unconfirmed_provenance", key, "The packet lacks this observed provenance."))
        return "UNKNOWN"
    if key == "tree_fingerprint":
        recorded = recorded.removeprefix("sha256:")
        observed = observed.removeprefix("sha256:")
    if recorded == observed:
        return "MATCH"
    codes = {
        "project_id": "project_mismatch", "source_revision": "stale_revision", "tree_fingerprint": "stale_tree",
        "target_version": "target_version_mismatch", "target_edition": "target_edition_mismatch",
    }
    findings.append(issue(codes[key], key, "Recorded scope differs from the supplied observation."))
    return "MISMATCH"


def validate_handoff(
    catalog,
    handoff: object,
    *,
    rule_ids,
    skill_ids,
    project_id: str | None = None,
    source_revision: str | None = None,
    tree_fingerprint: str | None = None,
    target_version: str | None = None,
    target_edition: str | None = None,
) -> dict:
    """Validate portable statements and compare explicitly supplied observations."""
    findings = _shape_findings(handoff)
    comparisons = {
        key: "NOT_CHECKED"
        for key in ("project_id", "source_revision", "tree_fingerprint", "target_version", "target_edition")
    }
    if not findings:
        comparisons = {
            key: _compare(handoff[key], observed, key, check, findings)
            for key, observed, check in (
                ("project_id", project_id, stable_id),
                ("source_revision", source_revision, _revision),
                ("tree_fingerprint", tree_fingerprint, _fingerprint),
                ("target_version", target_version, valid_series),
                ("target_edition", target_edition, _target_edition),
            )
        }
        _agent_findings(catalog, handoff, findings)
        _catalog_references(handoff, rule_ids, skill_ids, findings)
    snapshot = [comparisons[key] for key in ("source_revision", "tree_fingerprint")]
    freshness = "STALE" if "MISMATCH" in snapshot else "CURRENT" if snapshot == ["MATCH", "MATCH"] else "UNKNOWN"
    return {
        "status": "FAIL" if findings else "PASS",
        "valid": not findings,
        "findings": findings,
        "comparisons": comparisons,
        "freshness": freshness,
        "trust": "UNTRUSTED_DATA",
        "execution": "NOT RUN",
    }


def create_handoff(catalog, sender: str, recipient: str, task: dict, *, rule_ids, skill_ids) -> dict:
    """Create a deterministic record of a proposed handoff between two admitted roles."""
    findings: list[dict] = []
    defaults = _task_defaults()
    exact_keys(task, _TASK_KEYS, set(defaults) | _OPTIONAL_TASK_KEYS, "task", findings)
    if findings:
        raise HandoffError(findings)
    candidate = {**defaults, **task, "schema_version": SCHEMA_VERSION, "from_agent": sender, "to_agent": recipient}
    result = validate_handoff(catalog, candidate, rule_ids=rule_ids, skill_ids=skill_ids)
    if not result["valid"]:
        raise HandoffError(result["findings"])
    return copy.deepcopy(candidate)


def _quoted(value: object) -> str:
    if value is None:
        return "Unrecorded"
    if isinstance(value, bool):
        return "yes" if value else "no"
    text = " ".join(str(value).split())
    return _MARKDOWN_META.sub(r"\\\1", escape(text, quote=False))


def _section(lines: list[str], title: str, items: list) -> None:
    lines.extend(["", f"## {title}", ""])
    if not items:
        lines.append("> None recorded.")
        return
    for item in items:
        if isinstance(item, dict):
            content = " · ".join(f"{_quoted(key.replace('_', ' '))} — {_quoted(value)}" for key, value in item.items())
        else:
            content = _quoted(item)
        lines.append(f"> {content}")


def render_handoff(handoff: dict, format: str = "markdown") -> str:
    """Render structurally portable data. Catalog and freshness checks are independent."""
    if format not in {"markdown", "json"}:
        raise ValueError("handoff format must be markdown or json")
    findings = _shape_findings(handoff)
    if findings:
        raise HandoffError(findings)
    if format == "json":
        return json.dumps(handoff, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    lines = [
        "# EOC agent handoff", "", _CLAIM_WARNING, "",
        f"- **Schema** — {SCHEMA_VERSION}",
        f"- **Task** — {_quoted(handoff['task_id'])}",
        f"- **Project** — {_quoted(handoff['project_id'])}",
        f"- **From** — {_quoted(handoff['from_agent'])}",
        f"- **To** — {_quoted(handoff['to_agent'])}",
        f"- **Recorded task status** — {_quoted(handoff['status'])}",
        f"- **Completion scope** — {_quoted(handoff['completion_scope'])}",
        f"- **Target** — {_quoted(handoff['target_version'])} · {_quoted(handoff['target_edition'])}",
        f"- **Recorded source revision** — {_quoted(handoff['source_revision'])}",
        f"- **Recorded working tree fingerprint** — {_quoted(handoff['tree_fingerprint'])}",
        "- **Handoff execution** — NOT RUN",
    ]
    _section(lines, "Objective", [handoff["objective"]])
    for label, key in (
        ("Requirements", "requirements"), ("Acceptance criteria", "acceptance_criteria"),
        ("Completed work claims", "completed_work"), ("Decisions", "decisions"), ("Assumptions", "assumptions"),
        ("Relevant source references", "source_references"), ("Related rules", "related_rules"),
        ("Selected skills", "selected_skills"), ("Changed files", "changed_files"),
        ("Test evidence claims", "test_evidence"), ("Required evidence", "required_evidence"),
        ("Review findings", "review_findings"), ("Open questions", "open_questions"), ("Outstanding risks", "risks"),
        ("Required capabilities", "required_capabilities"),
    ):
        _section(lines, label, handoff[key])
    _section(lines, "Recorded approval", [handoff["approval_status"]])
    if "review_provenance" in handoff:
        from .agent_plan import review_provenance

        _section(lines, "Recorded review provenance", [review_provenance(**handoff["review_provenance"])])
    _section(lines, "Recommended next action", [handoff["recommended_next_action"]])
    return "\n".join(lines) + "\n"
