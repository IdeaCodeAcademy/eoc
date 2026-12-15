"""Validate task status snapshots and transitions without executing work."""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from urllib.parse import unquote, urlsplit

from .rules import valid_path

SCOPES = frozenset({"engineering", "analysis", "documentation"})
TEST_STATUSES = frozenset({"PASS", "FAIL", "BLOCKED", "NOT RUN"})
CRITERION_STATUSES = frozenset({"UNRESOLVED", "MET", "NOT_MET", "NOT_APPLICABLE"})
EVIDENCE_STATUSES = frozenset({"AVAILABLE", "MISSING", "UNVERIFIED"})
REVIEW_SEVERITIES = frozenset({"critical", "high", "medium", "low", "informational"})
REVIEW_STATUSES = frozenset({"OPEN", "RESOLVED"})
APPROVAL_STATUSES = frozenset({"NOT_REQUIRED", "PENDING", "APPROVED", "REJECTED"})
MAX_TEXT = 2048
MAX_ROWS = 256

TRANSITIONS = {
    "NEW": frozenset({"ANALYZING", "NEEDS_INFORMATION", "BLOCKED"}),
    "ANALYZING": frozenset({"NEEDS_INFORMATION", "READY_FOR_DESIGN", "BLOCKED"}),
    "NEEDS_INFORMATION": frozenset({"ANALYZING", "BLOCKED"}),
    "READY_FOR_DESIGN": frozenset({"ANALYZING", "READY_FOR_IMPLEMENTATION", "NEEDS_INFORMATION", "BLOCKED"}),
    "READY_FOR_IMPLEMENTATION": frozenset({"IMPLEMENTING", "ANALYZING", "NEEDS_INFORMATION", "BLOCKED"}),
    "IMPLEMENTING": frozenset({"READY_FOR_REVIEW", "NEEDS_INFORMATION", "BLOCKED"}),
    "READY_FOR_REVIEW": frozenset({"CHANGES_REQUESTED", "READY_FOR_TESTING", "READY_FOR_APPROVAL", "BLOCKED"}),
    "CHANGES_REQUESTED": frozenset({"ANALYZING", "IMPLEMENTING", "NEEDS_INFORMATION", "BLOCKED"}),
    "READY_FOR_TESTING": frozenset({"TESTING", "CHANGES_REQUESTED", "BLOCKED"}),
    "TESTING": frozenset({"READY_FOR_APPROVAL", "CHANGES_REQUESTED", "BLOCKED"}),
    "BLOCKED": frozenset({"ANALYZING", "NEEDS_INFORMATION"}),
    "READY_FOR_APPROVAL": frozenset({"COMPLETED", "CHANGES_REQUESTED", "NEEDS_INFORMATION", "BLOCKED"}),
    "COMPLETED": frozenset(),
}
STATUSES = frozenset(TRANSITIONS)
SCOPED_COMPLETION_ORIGINS = frozenset({"ANALYZING", "READY_FOR_REVIEW"})

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_HOST = re.compile(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+")
_HOST_PATH = re.compile(r"""(?:^|[\s"'(`\[={])(?:file:(?://)?|[A-Za-z]:[/\\]|\\\\|~/|/)[A-Za-z0-9_.-]""", re.MULTILINE)
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]")
_SENSITIVE_NAMES = {".git", ".ssh", ".aws", "credentials", "secrets", "customer-data", "customer_data"}
_SENSITIVE_SUFFIXES = (".key", ".pem", ".p12", ".sqlite", ".sqlite3", ".dump", ".db")


def issue(code: str, field: str, message: str) -> dict:
    return {"code": code, "field": field, "message": message}


def _is_private(text: str) -> bool:
    # Share the portable context's credential and personal-data screening.
    from .context import private_like

    return private_like(text)


def portable_text(value: object) -> bool:
    return (
        isinstance(value, str) and bool(value.strip()) and len(value) <= MAX_TEXT
        and not _CONTROL.search(value) and not _HOST_PATH.search(value)
        and not _is_private(value)
    )


def stable_id(value: object) -> bool:
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def portable_path(value: object) -> bool:
    if not valid_path(value) or len(value) > 350 or _CONTROL.search(value) or _is_private(value):
        return False
    return all(
        not part.lower().startswith((".env", "id_rsa", "id_ed25519"))
        and part.lower() not in _SENSITIVE_NAMES
        and not part.lower().endswith(_SENSITIVE_SUFFIXES)
        for part in value.split("/")
    )


def public_url(value: object) -> bool:
    if (
        not isinstance(value, str) or len(value) > 600 or not value.startswith("https://")
        or any(char.isspace() for char in value) or "\\" in value
    ):
        return False
    decoded = unquote(value)
    if _CONTROL.search(decoded) or _is_private(decoded):
        return False
    try:
        url = urlsplit(value)
        host = url.hostname or ""
        port = url.port
    except ValueError:
        return False
    path = unquote(url.path).strip("/")
    if (
        not _HOST.fullmatch(host) or url.username is not None or url.password is not None
        or port not in {None, 443} or "?" in value
        or host.lower().endswith((".local", ".internal", ".localhost", ".test", ".invalid"))
        or (path and not portable_path(path))
        or re.search(r"(?:token|secret|password|api[_-]?key)=", unquote(url.fragment), re.IGNORECASE)
    ):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return address.is_global


def evidence_ref(value: object) -> bool:
    return (
        (stable_id(value) and portable_path(value))
        or public_url(value)
        or (isinstance(value, str) and "/" in value and portable_path(value))
    )


def exact_keys(value: object, required: set[str], optional: set[str], field: str, findings: list[dict]) -> bool:
    if not isinstance(value, dict):
        findings.append(issue("invalid_shape", field, "Expected an object."))
        return False
    missing = required - value.keys()
    for key in sorted(missing):
        findings.append(issue("missing_field", f"{field}.{key}", "Required field is missing."))
    if value.keys() - required - optional:
        findings.append(issue("unknown_field", field, "Contains an unsupported field."))
    return not missing


def _text(value: object, field: str, findings: list[dict]) -> None:
    if not portable_text(value):
        findings.append(issue("nonportable_text", field, "Expected bounded, redacted text without machine-local paths."))


def _enum(value: object, allowed: frozenset[str], field: str, findings: list[dict]) -> bool:
    if not isinstance(value, str) or value not in allowed:
        findings.append(issue("invalid_status_value", field, "Value is outside the supported contract."))
        return False
    return True


def _boolean(value: object, field: str, findings: list[dict]) -> None:
    if type(value) is not bool:
        findings.append(issue("invalid_boolean", field, "Expected a boolean."))


def _evidence(record: dict, field: str, findings: list[dict], *, required: bool = False) -> None:
    if "evidence_ref" not in record and not required:
        return
    if not evidence_ref(record.get("evidence_ref")):
        findings.append(issue("missing_evidence_reference" if "evidence_ref" not in record else "restricted_reference",
                              f"{field}.evidence_ref", "A portable evidence reference is required."))


def record_list(
    task: Mapping, key: str, required: set[str], optional: set[str], findings: list[dict],
):
    records = task.get(key)
    if not isinstance(records, list) or len(records) > MAX_ROWS:
        findings.append(issue("invalid_shape", key, "Expected a bounded list of records."))
        return
    seen = set()
    for index, record in enumerate(records):
        field = f"{key}[{index}]"
        if not exact_keys(record, required, optional, field, findings):
            continue
        if "id" in required:
            value = record["id"]
            if not stable_id(value) or _is_private(value):
                findings.append(issue("invalid_identifier", f"{field}.id", "Expected a stable redacted identifier."))
            elif value in seen:
                findings.append(issue("duplicate_identifier", f"{field}.id", "Record identifier must be unique."))
            else:
                seen.add(value)
        yield record, field


def default_completion() -> dict:
    return {
        "completion_scope": "engineering",
        "acceptance_criteria": [],
        "test_evidence": [],
        "required_evidence": [],
        "review_findings": [],
        "approval_status": {"required": False, "status": "NOT_REQUIRED"},
    }


def completion_findings(task: Mapping, *, completing: bool = False) -> list[dict]:
    """Check status claims and, if requested, readiness to finish the engineering scope."""
    findings: list[dict] = []
    _enum(task.get("completion_scope"), SCOPES, "completion_scope", findings)

    for criterion, field in record_list(
        task, "acceptance_criteria", {"id", "description", "status", "required"}, {"evidence_ref"}, findings,
    ):
        state = criterion["status"]
        _enum(state, CRITERION_STATUSES, f"{field}.status", findings)
        _text(criterion["description"], f"{field}.description", findings)
        _boolean(criterion["required"], f"{field}.required", findings)
        _evidence(criterion, field, findings, required=state == "MET")
        if completing and criterion["required"] is True and state != "MET":
            findings.append(issue("criterion_unresolved", field, "A mandatory acceptance criterion is not met."))

    for test, field in record_list(
        task, "test_evidence", {"id", "check", "status", "required", "executed"}, {"evidence_ref"}, findings,
    ):
        state = test["status"]
        known_state = _enum(state, TEST_STATUSES, f"{field}.status", findings)
        _text(test["check"], f"{field}.check", findings)
        _boolean(test["required"], f"{field}.required", findings)
        _boolean(test["executed"], f"{field}.executed", findings)
        if known_state and type(test["executed"]) is bool and test["executed"] != (state in {"PASS", "FAIL"}):
            findings.append(issue("invalid_test_claim", field, "PASS and FAIL must reflect an executed check."))
        _evidence(test, field, findings, required=known_state and state in {"PASS", "FAIL"})
        if completing and test["required"] is True and state != "PASS":
            findings.append(issue("required_test_incomplete", field, "A required test has not passed."))

    for record, field in record_list(task, "required_evidence", {"id", "status"}, {"evidence_ref"}, findings):
        _enum(record["status"], EVIDENCE_STATUSES, f"{field}.status", findings)
        _evidence(record, field, findings, required=record["status"] == "AVAILABLE")
        if completing and record["status"] != "AVAILABLE":
            findings.append(issue("required_evidence_unavailable", field, "Required evidence is missing or unverified."))

    for record, field in record_list(task, "review_findings", {"id", "severity", "status"}, set(), findings):
        _enum(record["severity"], REVIEW_SEVERITIES, f"{field}.severity", findings)
        _enum(record["status"], REVIEW_STATUSES, f"{field}.status", findings)
        if completing and record["severity"] == "critical" and record["status"] != "RESOLVED":
            findings.append(issue("critical_review_open", field, "A critical review finding remains open."))

    approval = task.get("approval_status")
    if exact_keys(approval, {"required", "status"}, {"evidence_ref"}, "approval_status", findings):
        _boolean(approval["required"], "approval_status.required", findings)
        approval_state = approval["status"]
        known_state = _enum(approval_state, APPROVAL_STATUSES, "approval_status.status", findings)
        _evidence(approval, "approval_status", findings, required=known_state and approval_state in {"APPROVED", "REJECTED"})
        if approval["required"] is True and approval_state == "NOT_REQUIRED":
            findings.append(issue("invalid_approval_claim", "approval_status", "Required approval cannot be waived by this record."))
        if completing and (approval_state == "REJECTED" or approval["required"] is True and approval_state != "APPROVED"):
            findings.append(issue("required_authorization_missing", "approval_status", "Recorded authorization does not support completion."))
    criteria = task.get("acceptance_criteria")
    if completing and isinstance(criteria, list) and not criteria:
        findings.append(issue("missing_completion_basis", "acceptance_criteria", "Completion requires a defined acceptance basis."))
    return findings


def validate_transition(from_status: str, to_status: str, task: dict | None = None) -> dict:
    """Validate an offline status proposal and its declared evidence. Never change the task."""
    findings: list[dict] = []
    payload = default_completion()
    if task is not None:
        if not isinstance(task, dict):
            findings.append(issue("invalid_shape", "task", "Expected a task object."))
        else:
            payload.update({key: task[key] for key in payload.keys() & task.keys()})
    known_from = _enum(from_status, STATUSES, "from_status", findings)
    known_to = _enum(to_status, STATUSES, "to_status", findings)
    scope = payload["completion_scope"]
    if known_from and known_to:
        scoped_completion = (
            to_status == "COMPLETED" and isinstance(scope, str) and scope in {"analysis", "documentation"}
            and from_status in SCOPED_COMPLETION_ORIGINS
        )
        if to_status not in TRANSITIONS[from_status] and not scoped_completion:
            findings.append(issue("invalid_transition", "to_status", "The status transition is outside the defined workflow."))
    findings.extend(completion_findings(payload, completing=to_status == "COMPLETED"))
    return {
        "status": "FAIL" if findings else "PASS",
        "valid": not findings,
        "findings": findings,
        "execution": "NOT RUN",
        "production_release_readiness": "UNVERIFIED",
    }
