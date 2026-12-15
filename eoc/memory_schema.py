"""Portable, bounded Phase 8 input. Authority and observed hashes are assigned locally."""

import hashlib
import re
import unicodedata

from .rules import valid_editions, valid_path, valid_series
from .workflow_store import PRIVATE_PATH, SECRET

SCOPES = ("organization", "project", "repository", "agent", "task", "session")
TYPES = {
    "organization_memory": ("rationale",),
    "project_memory": ("rationale",),
    "agent_memory": ("agents", "rationale"),
    "architecture_decision": ("decision_id", "business_context", "technical_context", "alternatives",
                              "resolution", "rationale", "tradeoffs", "consequences"),
    "engineering_lesson": ("problem", "resolution"),
    "error_pattern": ("error_category", "exception_type", "root_cause"),
    "verified_solution": ("problem", "resolution", "regression_test"),
    "review_finding": ("problem",),
    "regression_case": ("problem", "resolution", "regression_test"),
    "performance_finding": ("problem", "resolution"),
    "migration_lesson": ("problem", "resolution"),
    "developer_preference": ("rationale",),
    "business_rule": ("business_context", "rationale"),
    "session_checkpoint": ("next_action",),
    "rejected_approach": ("problem", "rationale"),
}
STATES = ("CANDIDATE", "PENDING_REVIEW", "APPROVED", "ACTIVE", "STALE", "CONFLICTED",
          "REJECTED", "SUPERSEDED", "ARCHIVED")
ARRAYS = ("modules", "models", "fields", "methods", "skills", "agents", "rules", "knowledge", "workflows",
          "gates", "aliases", "paths", "stages", "tasks", "alternatives")
TEXT = ("title", "summary", "problem", "root_cause", "resolution", "limitations", "rationale", "decision_id",
        "business_context", "technical_context", "tradeoffs", "consequences", "error_category", "exception_type",
        "regression_test", "topic", "next_action", "source_revision", "error_signature")
INPUT_FIELDS = {*TEXT, *ARRAYS, "type", "scope", "versions", "editions", "evidence", "review_days", "expiry_days",
                "schema_version", "scope_id", "error_message", "migration_from", "migration_to"}
SHA = re.compile(r"[0-9a-f]{64}\Z")
IDENTITY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}\Z")
REVISION = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
SENSITIVE = re.compile(
    r"\b(?:passwd|password|secret|api[-_ ]?key|token|cookie|authorization|session_id|private_key|"
    r"customer[_ ]?(?:name|phone|address|email|id)|phone|mobile|birth_?date|national_?id|ssn)\s*[:=]"
    r"|(?:https?|postgres(?:ql)?|ssh)://[^/\s]*@|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    r"|\b(?:Bearer|Basic)\s+[a-z0-9+/=_.-]{6,}|\beyJ[\w-]+\.[\w-]+\.[\w-]+"
    r"|\b(?:\d[ -]?){13,19}\b|(?<!\w)\+\d[\d ()-]{8,}\d|Traceback \(most recent call last\)"
    r"|(?:^|\s)(?:[A-Za-z]:[\\/]|/(?:root|opt|srv|data|workspace)/)|\b(?:xox[baprs]-|sk_live_)\w+",
    re.IGNORECASE,
)


def clean_text(value, limit=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("memory requires bounded nonempty text")
    value = unicodedata.normalize("NFKC", value).strip()
    if (len(value) > limit or any(unicodedata.category(char) in {"Cc", "Cs", "Cf", "Zl", "Zp"} for char in value)
            or SECRET.search(value) or PRIVATE_PATH.search(value) or SENSITIVE.search(value)):
        raise ValueError("sensitive or nonportable memory data refused")
    return value


def tokens(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    terms = re.findall(r"[\w\u1000-\u109f]+(?:[./-][\w\u1000-\u109f]+)*", normalized)
    return set(terms) | {word for term in terms for word in re.split(r"[-_./]", term) if word}


def error_signature(message, exception_type=""):
    """Hash a normalized diagnostic. Raw error messages never enter the store."""
    if not isinstance(message, str) or len(message) > 8192 or not message.strip():
        raise ValueError("invalid error diagnostic")
    normalized = re.sub(r"\b\d{4}-\d\d-\d\d(?:[ T][\d:.,Z+-]+)?", "<time>", message)
    normalized = re.sub(r"(?i)\b(?:db|database)(?: name)?[ =:]+['\"]?[\w.-]+['\"]?", "<db>", normalized)
    normalized = re.sub(r"(?:[A-Za-z]:)?[/\\](?:tmp|private|home|Users|var|opt|mnt|Temp)[/\\]\S+", "<path>", normalized)
    normalized = re.sub(r"(?i)\b(record(?: id)?|id|line)[= :#]+\d+|\(\d+,?\)|0x[0-9a-f]+", "<id>", normalized)
    key = " ".join(f"{exception_type} {normalized}".casefold().split())
    return hashlib.sha256(key.encode()).hexdigest()


def validate_input(value):
    if not isinstance(value, dict) or value.keys() - INPUT_FIELDS:
        raise ValueError("memory contains unsupported fields or authority claims")
    if type(value.get("schema_version", 1)) is not int or value.get("schema_version", 1) != 1:
        raise ValueError("unsupported memory schema")
    kind = value.get("type")
    if not isinstance(kind, str) or kind not in TYPES:
        raise ValueError("unknown memory type")
    scope = value.get("scope", "project")
    if scope not in SCOPES:
        raise ValueError("invalid memory scope")
    strict_scope = {"organization_memory": "organization", "project_memory": "project",
                    "agent_memory": "agent", "session_checkpoint": "session"}
    if kind in strict_scope and strict_scope[kind] != scope:
        raise ValueError("incompatible memory type and scope")
    row = {"schema_version": 1, "type": kind, "scope": scope}
    for key in TEXT:
        if key in value:
            row[key] = clean_text(value[key], 180 if key == "title" else 2000)
    for key in ARRAYS:
        values = value.get(key, [])
        if not isinstance(values, list) or len(values) > 50:
            raise ValueError("memory metadata requires a bounded list")
        row[key] = sorted({clean_text(item, 500 if key == "alternatives" else 200) for item in values})
    for key in ("title", "summary", *TYPES[kind]):
        if not row.get(key):
            raise ValueError(f"{kind} requires {key}")
    if not all(valid_path(item) for item in row["paths"]):
        raise ValueError("invalid memory file path")
    versions = value.get("versions")
    if not isinstance(versions, list) or not 1 <= len(versions) <= 20 or not all(map(valid_series, versions)):
        raise ValueError("explicit Odoo versions are required")
    if not valid_editions(value.get("editions")):
        raise ValueError("explicit Odoo editions are required")
    row.update(versions=sorted(set(versions)), editions=sorted(value["editions"]))
    if "migration_from" in value or "migration_to" in value:
        start, end = value.get("migration_from"), value.get("migration_to")
        if (kind != "migration_lesson" or not valid_series(start) or not valid_series(end)
                or start == end or row["versions"] != [end]):
            raise ValueError("Directional migration lessons require an exact source and one distinct target.")
        row.update(migration_from=start, migration_to=end)
    if "source_revision" in row and not REVISION.fullmatch(row["source_revision"]):
        raise ValueError("invalid memory source revision")
    if "error_message" in value:
        row["error_signature"] = error_signature(value["error_message"], row.get("exception_type", ""))
    if kind == "error_pattern" and "error_signature" not in row:
        row["error_signature"] = error_signature(row.get("problem", row["root_cause"]), row["exception_type"])
    if "error_signature" in row and not SHA.fullmatch(row["error_signature"]):
        raise ValueError("invalid error signature")
    for key in ("review_days", "expiry_days"):
        if key in value:
            days = value[key]
            if type(days) is not int or not 1 <= days <= 3650:
                raise ValueError("review and expiration intervals must be in days")
            row[key] = days
    if "scope_id" in value:
        row["scope_id"] = clean_text(value["scope_id"], 128)
        if not IDENTITY.fullmatch(row["scope_id"]):
            raise ValueError("invalid scope identity")
    refs = value.get("evidence")
    if not isinstance(refs, list) or not 1 <= len(refs) <= 24:
        raise ValueError("one to 24 evidence references required")
    row["evidence"] = []
    for item in refs:
        if not isinstance(item, dict) or item.keys() - {"origin", "path", "sha256"}:
            raise ValueError("invalid evidence object")
        origin = item.get("origin", "project")
        path = clean_text(item.get("path"), 400)
        if origin not in ("catalog", "project", "ledger", "source"):
            raise ValueError("unrecognized evidence origin")
        if origin == "ledger":
            if not re.fullmatch(r"(?:workflow|quality|runner|hook|checkpoint):[a-zA-Z0-9_.:-]+", path):
                raise ValueError("invalid local evidence identifier")
        elif (not valid_path(path) or any(part.startswith(".") for part in path.split("/"))
              or path.endswith((".pem", ".key", ".sqlite3", ".db", ".log"))):
            raise ValueError("evidence path must be portable and private-state free")
        if "sha256" in item and (not isinstance(item["sha256"], str) or not SHA.fullmatch(item["sha256"])):
            raise ValueError("invalid evidence digest")
        row["evidence"].append({**item, "origin": origin, "path": path})
    if scope == "organization" and (
        kind not in {"organization_memory", "engineering_lesson", "migration_lesson"}
        or row["paths"] or any(item["origin"] != "catalog" for item in row["evidence"])
    ):
        raise ValueError("organization exchanges require sanitized engineering guidance and catalog references")
    return row
