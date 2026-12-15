"""Project-isolated SQLite workflow state, audit events and approval binding."""

import hashlib
import json
import os
import re
import secrets
import sqlite3
import stat
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .platform_support import NOFOLLOW, WINDOWS, private
from .task_status import stable_id

STORE_PATH = Path(".eoc/workflows.sqlite3")
SCHEMA_VERSION = 1
APPLICATION_ID = 0x454F4357  # EOCW
MAX_PAYLOAD = 4 * 1024 * 1024
FINAL_STAGES = {"APPROVED", "COMPLETED", "SKIPPED"}
WORK_STATES = {
    "CREATED", "PLANNED", "PENDING", "READY", "RUNNING", "WAITING_INPUT", "WAITING_APPROVAL",
    "APPROVED", "REJECTED", "CHANGES_REQUESTED", "BLOCKED", "RETRY_PENDING", "FAILED",
    "PAUSED", "CANCELLED", "SKIPPED", "COMPLETED",
}
OPEN_STATES = {
    "READY", "RUNNING", "WAITING_INPUT", "WAITING_APPROVAL", "BLOCKED", "RETRY_PENDING", "PAUSED",
}
RUN_TRANSITIONS = {
    **dict.fromkeys(("CREATED", "PLANNED", "PENDING"), OPEN_STATES | {"PLANNED", "FAILED", "COMPLETED", "CANCELLED", "SKIPPED"}),
    **dict.fromkeys(OPEN_STATES, OPEN_STATES | {"APPROVED", "REJECTED", "CHANGES_REQUESTED", "FAILED", "COMPLETED", "CANCELLED"}),
    **dict.fromkeys(("APPROVED", "REJECTED", "CHANGES_REQUESTED", "FAILED"), OPEN_STATES | {"CHANGES_REQUESTED", "CANCELLED", "COMPLETED"}),
    "SKIPPED": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}
STAGE_TRANSITIONS = {
    **dict.fromkeys(("CREATED", "PLANNED", "PENDING"), OPEN_STATES | {"PENDING", "SKIPPED", "FAILED", "CANCELLED"}),
    "READY": OPEN_STATES | {"SKIPPED", "FAILED", "CANCELLED"},
    "RUNNING": OPEN_STATES | {"CHANGES_REQUESTED", "SKIPPED", "FAILED", "COMPLETED", "CANCELLED"},
    "WAITING_INPUT": OPEN_STATES | {"FAILED", "COMPLETED", "CHANGES_REQUESTED", "CANCELLED"},
    "WAITING_APPROVAL": {"APPROVED", "REJECTED", "CHANGES_REQUESTED", "READY", "BLOCKED", "PAUSED", "CANCELLED"},
    "APPROVED": {"COMPLETED", "CANCELLED"},
    "REJECTED": {"READY", "WAITING_APPROVAL", "CHANGES_REQUESTED", "CANCELLED"},
    "CHANGES_REQUESTED": OPEN_STATES | {"PENDING", "CANCELLED"},
    "BLOCKED": OPEN_STATES | {"PENDING", "FAILED", "SKIPPED", "CANCELLED"},
    "RETRY_PENDING": {"READY", "RUNNING", "BLOCKED", "FAILED", "PAUSED", "CANCELLED"},
    "FAILED": {"READY", "RETRY_PENDING", "BLOCKED", "CANCELLED"},
    "PAUSED": OPEN_STATES | {"PENDING", "CANCELLED"},
    "CANCELLED": set(),
    "SKIPPED": set(),
    "COMPLETED": set(),
}
INVALIDATABLE = FINAL_STAGES | {"RUNNING", "FAILED", "REJECTED", "CHANGES_REQUESTED"}
RESET_STATES = {"PENDING", "READY", "WAITING_APPROVAL", "BLOCKED", "SKIPPED"}
APPROVAL_DECISIONS = {
    "REQUESTED", "APPROVED", "REJECTED", "CHANGES_REQUESTED", "EXPIRED", "REVOKED", "SUPERSEDED",
}
APPROVAL_ALIASES = {
    "APPROVE": "APPROVED", "REJECT": "REJECTED", "REQUEST_CHANGES": "CHANGES_REQUESTED",
    "EXPIRE": "EXPIRED", "REVOKE": "REVOKED", "SUPERSEDE": "SUPERSEDED", "PENDING": "REQUESTED",
}
REVISION = re.compile(r"[A-Fa-f0-9]{40}(?:[A-Fa-f0-9]{24})?")
DIGEST = re.compile(r"(?:sha256:)?[A-Fa-f0-9]{64}")
SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{12,}|github_pat_[A-Za-z0-9_]{12,}|sk-(?:proj-)?[A-Za-z0-9_-]{20,})\b|"
    r"\bBearer\s+[A-Za-z0-9._~+/-]{12,}|"
    r"[A-Z0-9_.+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|"
    r"\b(?:password|secret|api[_ -]?key|access[_ -]?token)\s*[:=]\s*[\"']?[^\s\"'`<>]{8,}",
    re.IGNORECASE,
)
PRIVATE_PATH = re.compile(
    r"(?<![\w:./])(?:file://|[A-Za-z]:[/\\]|~?/)(?:Users|home|private|var|tmp|mnt|Volumes|etc)"
    r"(?:[/\\][^\s\"'<>`]+)+",
)
SENSITIVE_KEY = re.compile(
    r"^(?:password|passwd|secret|credentials?|api[_ -]?key|access[_ -]?token|authorization|private[_ -]?key)$",
    re.IGNORECASE,
)
SCHEMA = (
    "CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE runs (
        id TEXT PRIMARY KEY, project_id TEXT NOT NULL, idempotency TEXT NOT NULL UNIQUE,
        request_hash TEXT NOT NULL, version INTEGER NOT NULL, payload TEXT NOT NULL
    )""",
    """CREATE TABLE events (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES runs(id),
        stage_id TEXT, payload TEXT NOT NULL
    )""",
    """CREATE TABLE artifacts (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, run_id TEXT NOT NULL REFERENCES runs(id),
        stage_id TEXT, payload TEXT NOT NULL
    )""",
    """CREATE TABLE approvals (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES runs(id),
        stage_id TEXT NOT NULL, payload TEXT NOT NULL
    )""",
    """CREATE TABLE attempts (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES runs(id),
        stage_id TEXT NOT NULL, payload TEXT NOT NULL
    )""",
    "CREATE INDEX events_run ON events(run_id, seq)",
    "CREATE INDEX artifacts_run ON artifacts(run_id, stage_id, seq)",
    "CREATE INDEX approvals_run ON approvals(run_id, stage_id, seq)",
    "CREATE INDEX attempts_run ON attempts(run_id, stage_id, seq)",
)


class WorkflowStoreError(ValueError):
    """The local workflow ledger could not safely read or commit a change."""


def utc_now() -> str:
    return _utc(datetime.now(UTC))


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _when(value: str | datetime) -> datetime:
    try:
        timestamp = datetime.fromisoformat(value) if isinstance(value, str) else value
        if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
            raise ValueError("missing timezone")
        return timestamp.astimezone(UTC)
    except (ValueError, OverflowError) as error:
        raise WorkflowStoreError("expected a timezone-aware ISO timestamp") from error


def lease_expired(lease: dict | None, now: str | datetime | None = None) -> bool:
    if not isinstance(lease, dict) or not lease.get("expires_at"):
        return False
    return _when(lease["expires_at"]) <= _when(now or utc_now())


def _json(value) -> str:
    try:
        output = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
        if len(output.encode("utf-8")) > MAX_PAYLOAD:
            raise WorkflowStoreError("workflow data exceeds the supported payload size")
        return output
    except (TypeError, UnicodeError, RecursionError) as error:
        raise WorkflowStoreError("workflow data must be portable JSON") from error


def digest(value) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def redact(value):
    """Redact recognized credential and local-path patterns before persistence/export."""
    if isinstance(value, str):
        return PRIVATE_PATH.sub("[redacted]", SECRET.sub("[redacted]", value))
    if isinstance(value, dict):
        return {
            redact(key): "[redacted]" if isinstance(key, str) and SENSITIVE_KEY.fullmatch(key) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    return value


def _actor(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 120 or any(ord(char) < 32 for char in value):
        raise WorkflowStoreError("actor must be a short nonempty local label")
    return redact(value)


def _hash(value: str | None, pattern: re.Pattern, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise WorkflowStoreError(f"invalid {label}")
    return value.lower()


def approval_binding(
    project_id: str, run_id: str, stage_id: str, action: str, *, requirements, plan,
    revision: str | None = None, tree_fingerprint: str | None = None,
    artifact_hashes=(), scope=None,
) -> dict:
    """Bind a human decision to one exact run/action and relevant immutable snapshots."""
    if not all(stable_id(value) for value in (project_id, run_id, stage_id, action)):
        raise WorkflowStoreError("approval binding requires stable project, run, stage, and action IDs")
    normalized = []
    for item in (artifact_hashes.values() if isinstance(artifact_hashes, dict) else artifact_hashes):
        entry = _hash(item, DIGEST, "artifact hash")
        if entry is None:
            raise WorkflowStoreError("artifact hashes must be nonempty")
        normalized.append("sha256:" + entry.removeprefix("sha256:"))
    fingerprint = _hash(tree_fingerprint, DIGEST, "working tree fingerprint")
    details = {
        "schema_version": SCHEMA_VERSION,
        "project_id": project_id, "run_id": run_id, "stage_id": stage_id, "action": action,
        "requirements_hash": digest(requirements), "plan_hash": digest(plan),
        "revision": _hash(revision, REVISION, "source revision"),
        "tree_fingerprint": "sha256:" + fingerprint.removeprefix("sha256:") if fingerprint else None,
        "artifact_hashes": sorted(set(normalized)), "scope": redact(scope if scope is not None else {}),
        "scope_hash": digest(scope if scope is not None else {}),
    }
    return {**details, "digest": digest(details)}


def _binding_valid(binding: dict) -> bool:
    required = {
        "schema_version", "project_id", "run_id", "stage_id", "action", "requirements_hash",
        "plan_hash", "revision", "tree_fingerprint", "artifact_hashes", "scope", "scope_hash", "digest",
    }
    if not isinstance(binding, dict) or set(binding) != required or type(binding["schema_version"]) is not int:
        return False
    if binding["schema_version"] != SCHEMA_VERSION or not all(
        stable_id(binding[key]) for key in ("project_id", "run_id", "stage_id", "action")
    ):
        return False
    if not all(isinstance(binding[key], str) and DIGEST.fullmatch(binding[key])
               for key in ("requirements_hash", "plan_hash", "scope_hash", "digest")):
        return False
    for key, pattern in (("revision", REVISION), ("tree_fingerprint", DIGEST)):
        value = binding[key]
        if value is not None and (not isinstance(value, str) or not pattern.fullmatch(value)):
            return False
    hashes = binding["artifact_hashes"]
    if not isinstance(hashes, list) or not all(isinstance(value, str) and DIGEST.fullmatch(value) for value in hashes):
        return False
    return binding["digest"] == digest({key: value for key, value in binding.items() if key != "digest"})


def approval_status(records: list[dict], binding: dict, *, now: str | datetime | None = None) -> str:
    """Classify the latest local decision without treating its actor label as authentication."""
    if not _binding_valid(binding):
        return "STALE"
    keys = ("project_id", "run_id", "stage_id", "action")
    relevant = [
        record for record in records if isinstance(record.get("binding"), dict)
        and all(record["binding"].get(key) == binding.get(key) for key in keys)
    ]
    if not relevant:
        return "PENDING"
    record = relevant[-1]
    observed = record["binding"]
    if not _binding_valid(observed) or observed["digest"] != binding["digest"]:
        return "STALE"
    if record.get("record_digest") != digest({
        key: value for key, value in record.items() if key not in {"record_digest", "seq"}
    }):
        return "STALE"
    decision = record.get("decision")
    expires_at = record.get("expires_at")
    if decision in {"APPROVED", "REQUESTED"} and expires_at and _when(expires_at) <= _when(now or utc_now()):
        return "EXPIRED"
    if decision == "REQUESTED":
        return "PENDING"
    return decision if isinstance(decision, str) and decision in APPROVAL_DECISIONS else "STALE"


def _records(connection, table: str, run_id: str, stage: str | None = None) -> list[dict]:
    if table not in {"events", "artifacts", "approvals", "attempts"}:
        raise WorkflowStoreError("unknown workflow record collection")
    # Table name is an internal allowlist, all data values are parameters.
    query = f"SELECT seq, payload FROM {table} WHERE run_id = ?"
    arguments = (run_id,)
    if stage is not None:
        query += " AND stage_id = ?"
        arguments = (run_id, stage)
    return [{**json.loads(payload), "seq": sequence}
            for sequence, payload in connection.execute(query + " ORDER BY seq", arguments)]


def _stage_id(snapshot: dict, stage: str | None, *, optional: bool = False) -> None:
    if stage is None and optional:
        return
    if not stable_id(stage) or stage not in snapshot["stages"]:
        raise WorkflowStoreError("unknown workflow stage")


def _reason(value: str) -> str:
    if not isinstance(value, str) or len(value) > 4096:
        raise WorkflowStoreError("audit reason must be bounded text")
    return redact(value)


class WorkflowTransaction:
    """Append records in the same SQLite transaction as a workflow snapshot."""

    def __init__(self, connection, snapshot: dict, actor: str, *, project: Path | None = None):
        self._connection = connection
        self.snapshot = snapshot
        self.actor = actor
        self.project = project
        self.changed = False
        self.learning_events = []

    def _append(self, table: str, record: dict) -> dict:
        record = redact(record)
        run_id, stage = self.snapshot["id"], record["stage_id"]
        serialized = _json(record)
        if table == "artifacts":
            cursor = self._connection.execute(
                "INSERT INTO artifacts(id, run_id, stage_id, payload) VALUES (?, ?, ?, ?)",
                (record["id"], run_id, stage, serialized),
            )
        else:
            if table not in {"events", "attempts", "approvals"}:
                raise WorkflowStoreError("unknown workflow record collection")
            cursor = self._connection.execute(
                f"INSERT INTO {table}(run_id, stage_id, payload) VALUES (?, ?, ?)",
                (run_id, stage, serialized),
            )
        self.changed = True
        return {**record, "seq": cursor.lastrowid}

    def event(
        self, kind: str, *, stage: str | None = None, reason: str = "", evidence=(),
        details: dict | None = None, actor: str | None = None,
        previous_state: str | None = None, new_state: str | None = None,
    ) -> dict:
        _stage_id(self.snapshot, stage, optional=True)
        if not stable_id(kind):
            raise WorkflowStoreError("audit event kind must be a stable identifier")
        return self._append("events", {
            "schema_version": SCHEMA_VERSION,
            "run_id": self.snapshot["id"], "stage_id": stage, "kind": kind,
            "timestamp": utc_now(), "actor": _actor(actor) if actor is not None else self.actor,
            "reason": _reason(reason), "evidence": list(evidence), "details": details or {},
            "previous_state": previous_state, "new_state": new_state,
        })

    def artifact(
        self, stage: str | None, kind: str, content, *, revision: str | None = None,
        generation: str = "deterministic", evidence=(),
    ) -> dict:
        _stage_id(self.snapshot, stage, optional=True)
        if not stable_id(kind) or not stable_id(generation):
            raise WorkflowStoreError("artifact kind and generation method must be stable identifiers")
        cleaned = redact(content)
        checksum = digest(cleaned)
        identifier = f"art-{uuid.uuid4().hex}"
        artifact = self._append("artifacts", {
            "schema_version": SCHEMA_VERSION, "id": identifier, "run_id": self.snapshot["id"],
            "project_id": self.snapshot["project_id"], "stage_id": stage,
            "kind": kind, "content": cleaned, "content_hash": checksum, "hash": checksum, "hash_algorithm": "sha256",
            "source_revision": _hash(revision, REVISION, "artifact source revision"),
            "generation": generation, "timestamp": utc_now(), "evidence": list(evidence),
            "redacted": _json(cleaned) != _json(content),
        })
        self.event("artifact_created", stage=stage, evidence=(identifier,), details={"kind": kind, "hash": checksum})
        return artifact

    def approval(
        self, stage: str, decision: str, binding: dict, *, actor: str,
        reason: str = "", expires_at: str | datetime | None = None,
    ) -> dict:
        _stage_id(self.snapshot, stage)
        if not isinstance(decision, str):
            raise WorkflowStoreError("unknown approval decision")
        decision = decision.upper().replace("-", "_")
        decision = APPROVAL_ALIASES.get(decision, decision)
        if decision not in APPROVAL_DECISIONS:
            raise WorkflowStoreError("unknown approval decision")
        if not _binding_valid(binding) or any(binding.get(key) != value for key, value in (
            ("project_id", self.snapshot["project_id"]), ("run_id", self.snapshot["id"]), ("stage_id", stage),
        )):
            raise WorkflowStoreError("approval binding does not match this project, run and stage")
        actor = _actor(actor)
        if decision in {"APPROVED", "REJECTED", "CHANGES_REQUESTED", "REVOKED"} and actor.casefold().startswith(
            ("agent:", "adapter:", "synthetic:", "system:")
        ):
            raise WorkflowStoreError("approval decisions require an explicit local human actor label")
        record = {
            "schema_version": SCHEMA_VERSION, "id": f"approval-{uuid.uuid4().hex}",
            "run_id": self.snapshot["id"], "stage_id": stage, "project_id": self.snapshot["project_id"],
            "decision": decision, "binding": binding, "actor": actor, "timestamp": utc_now(),
            "expires_at": _utc(_when(expires_at)) if expires_at is not None else None,
            "reason": _reason(reason), "identity": "LOCAL_LABEL_UNAUTHENTICATED",
        }
        if decision == "APPROVED" and record["expires_at"] and _when(record["expires_at"]) <= _when(record["timestamp"]):
            raise WorkflowStoreError("approval expiry must be in the future")
        record["record_digest"] = digest(redact(record))
        persisted = self._append("approvals", record)
        self.event("approval_decision", stage=stage, actor=actor, reason=reason, evidence=(record["id"],),
                   details={"decision": decision, "binding_digest": binding["digest"]})
        return persisted

    def attempt(self, stage: str, token: str, status: str, *, details: dict | None = None) -> dict:
        _stage_id(self.snapshot, stage)
        if not stable_id(token) or not stable_id(status):
            raise WorkflowStoreError("stage attempt token and status must be stable identifiers")
        record = self._append("attempts", {
            "schema_version": SCHEMA_VERSION, "run_id": self.snapshot["id"], "stage_id": stage,
            "token": token, "status": status, "timestamp": utc_now(), "actor": self.actor,
            "details": details or {},
        })
        self.event("stage_attempt", stage=stage, details={"status": status})
        return record

    def require_claim(self, stage: str, token: str) -> dict:
        """Check an attempt still owns its stage under the transaction lock."""
        _stage_id(self.snapshot, stage)
        entry = self.snapshot["stages"][stage]
        lease = entry.get("lease")
        if (
            entry.get("state") != "RUNNING" or not isinstance(lease, dict)
            or not isinstance(token, str) or not isinstance(lease.get("token"), str)
            or not secrets.compare_digest(lease["token"], token)
        ):
            raise WorkflowStoreError("that attempt no longer owns the stage claim")
        return entry

    def artifacts(self, stage: str | None = None) -> list[dict]:
        return _check_artifacts(_records(self._connection, "artifacts", self.snapshot["id"], stage))

    def approvals(self, stage: str | None = None) -> list[dict]:
        return _records(self._connection, "approvals", self.snapshot["id"], stage)

    def attempts(self, stage: str | None = None) -> list[dict]:
        return _records(self._connection, "attempts", self.snapshot["id"], stage)


def _check_artifacts(records: list[dict]) -> list[dict]:
    for record in records:
        if record.get("content_hash") != digest(record.get("content")) or record.get("hash") != record["content_hash"]:
            raise WorkflowStoreError("stored artifact failed content integrity verification")
    return records


def verify_artifact(record: dict, *, project_id: str, run_id: str | None = None, stage_id: str | None = None) -> bool:
    """Verify an imported artifact's local identity and portable-content hash."""
    if not isinstance(record, dict):
        return False
    if any(record.get(key) != value for key, value in (("project_id", project_id), ("run_id", run_id), ("stage_id", stage_id))
           if value is not None):
        return False
    if record.get("schema_version") != SCHEMA_VERSION or "content" not in record:
        return False
    checksum = record.get("content_hash")
    return checksum == digest(record["content"]) and record.get("hash", checksum) == checksum


def _state(record: dict) -> str:
    value = record.get("state")
    if not isinstance(value, str) or value not in WORK_STATES:
        raise WorkflowStoreError("unknown workflow or stage state")
    return value


def _dependencies(snapshot: dict) -> dict[str, set[str]]:
    result = {}
    plan = snapshot.get("plan", {})
    stages = plan.get("stages", ()) if isinstance(plan, dict) else ()
    for stage in stages:
        if not isinstance(stage, dict):
            continue
        identifier = stage.get("id")
        dependencies = stage.get("depends_on", stage.get("dependencies", ()))
        if stable_id(identifier) and isinstance(dependencies, (list, tuple)) and all(stable_id(dep) for dep in dependencies):
            result[identifier] = set(dependencies)
    return result


def _shape(snapshot: dict) -> None:
    _state(snapshot)
    stages = snapshot.get("stages")
    if not isinstance(stages, dict):
        raise WorkflowStoreError("workflow stages must be an object keyed by stage ID")
    for stage, entry in stages.items():
        if not stable_id(stage) or not isinstance(entry, dict):
            raise WorkflowStoreError("invalid workflow stage snapshot")
        _state(entry)
        attempts = entry.get("attempts", 0)
        if type(attempts) is not int or attempts < 0:
            raise WorkflowStoreError("stage attempt count must be a nonnegative integer")
        lease = entry.get("lease")
        if lease is not None:
            if not isinstance(lease, dict) or not stable_id(lease.get("token")) or not lease.get("expires_at"):
                raise WorkflowStoreError("stage lease requires a valid token and expiry")
            _when(lease["expires_at"])
            if entry["state"] != "RUNNING":
                raise WorkflowStoreError("only running stages can retain an active claim")
        elif entry["state"] == "RUNNING":
            raise WorkflowStoreError("a running stage requires a claim lease")
    if snapshot["state"] == "COMPLETED" and any(entry["state"] not in FINAL_STAGES for entry in stages.values()):
        raise WorkflowStoreError("workflow cannot complete with unresolved stages")


def _validate_transition(old: dict, new: dict, *, allow_amend: bool) -> None:
    _shape(new)
    for key in ("id", "project_id", "created_at", "mode", "workflow", "workflow_id", "workflow_version",
                "definition", "workflow_definition", "definition_id", "definition_version"):
        if old.get(key) != new.get(key):
            raise WorkflowStoreError("workflow identity and definition are immutable")
    before, after = old["state"], new["state"]
    if before != after and after not in RUN_TRANSITIONS[before] and not (
        allow_amend and before == "COMPLETED" and after in RESET_STATES
    ):
        raise WorkflowStoreError(f"illegal workflow transition {before} → {after}")
    if before == "CANCELLED" and old != new:
        raise WorkflowStoreError("cancelled workflow is terminal")
    if not allow_amend and any(old.get(key) != new.get(key) for key in ("task", "input", "plan")):
        raise WorkflowStoreError("require an explicit amendment for task or plan changes")
    if old["stages"].keys() != new["stages"].keys():
        raise WorkflowStoreError("stage IDs are pinned to the workflow plan")
    dependencies = _dependencies(new)
    for identifier, previous in old["stages"].items():
        updated = new["stages"][identifier]
        before, after = previous["state"], updated["state"]
        if before != after and after not in STAGE_TRANSITIONS[before] and not (
            allow_amend and before in INVALIDATABLE and after in RESET_STATES
        ):
            raise WorkflowStoreError(f"illegal stage transition {identifier}: {before} → {after}")
        if updated.get("attempts", 0) < previous.get("attempts", 0):
            raise WorkflowStoreError("stage attempt history cannot move backwards")
        if (before != after and after in {"RUNNING", "WAITING_APPROVAL", "WAITING_INPUT", "COMPLETED", "APPROVED"}
                and any(new["stages"].get(dep, {}).get("state") not in FINAL_STAGES for dep in dependencies.get(identifier, ()))):
            raise WorkflowStoreError(f"stage {identifier} has unresolved prerequisites")


def _request_digest(snapshot: dict) -> str:
    runtime = {"id", "state", "stages", "version", "created_at", "updated_at"}
    return digest({key: value for key, value in snapshot.items() if key not in runtime})


class WorkflowStore:
    """SQLite ledgers owned by explicitly selected, existing local project roots."""

    def __init__(self, project: Path):
        try:
            location = project if isinstance(project, (str, os.PathLike)) else project.root
            self.root = Path(location).resolve(strict=True)
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError) as error:
            raise WorkflowStoreError("workflow project must be an existing directory") from error
        if not self.root.is_dir():
            raise WorkflowStoreError("workflow project must be an existing directory")
        self.project = self.root
        self.project_id = hashlib.sha256(os.fsencode(self.root)).hexdigest()
        self.path = self.root / STORE_PATH

    def _safe_files(self, *, create: bool) -> None:
        directory = self.path.parent
        if create:
            directory.mkdir(mode=0o700, exist_ok=True)
        try:
            info = directory.lstat()
        except FileNotFoundError as error:
            raise WorkflowStoreError("no workflow state exists in the selected project") from error
        if not stat.S_ISDIR(info.st_mode) or (WINDOWS and not private(directory, info)):
            raise WorkflowStoreError("unsafe workflow state directory")
        if create:
            try:
                descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(descriptor)
        guards = [self.path, *(self.path.with_name(self.path.name + suffix) for suffix in ("-journal", "-wal", "-shm"))]
        for candidate in guards:
            try:
                details = candidate.lstat()
            except FileNotFoundError:
                if candidate == self.path:
                    raise WorkflowStoreError("no workflow state exists in the selected project") from None
                continue
            if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1 or not private(candidate, details, check_owner=False):
                raise WorkflowStoreError("unsafe workflow state file")

    def _check_database(self, connection, *, create: bool) -> None:
        application = connection.execute("PRAGMA application_id").fetchone()[0]
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if create and application == 0 and version == 0:
            if connection.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise WorkflowStoreError("state database does not belong to EOC workflows")
            for statement in SCHEMA:
                connection.execute(statement)
            connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            connection.execute("INSERT INTO metadata(key, value) VALUES ('project_id', ?)", (self.project_id,))
            return
        if application != APPLICATION_ID or version != SCHEMA_VERSION:
            raise WorkflowStoreError("unsupported workflow state schema")
        project = connection.execute("SELECT value FROM metadata WHERE key = 'project_id'").fetchone()
        if project is None or project[0] != self.project_id:
            raise WorkflowStoreError("workflow database belongs to a different project")

    @contextmanager
    def _connection(self, *, write: bool = False, create: bool = False):
        try:
            self._safe_files(create=create)
            suffix = "?mode=rw" if write else "?mode=ro"
            connection = sqlite3.connect(self.path.as_uri() + suffix, uri=True, timeout=20, isolation_level=None)
        except (OSError, sqlite3.Error) as error:
            raise WorkflowStoreError("could not open project workflow state") from error
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA trusted_schema = OFF")
            if write:
                connection.execute("PRAGMA synchronous = FULL")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            self._check_database(connection, create=create)
            yield connection
            connection.commit()
        except sqlite3.Error as error:
            connection.rollback()
            raise WorkflowStoreError("could not safely read or commit project workflow state") from error
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _snapshot(self, connection, run_id: str) -> dict:
        if not stable_id(run_id):
            raise WorkflowStoreError("invalid workflow run ID")
        row = connection.execute(
            "SELECT version, payload FROM runs WHERE id = ? AND project_id = ?",
            (run_id, self.project_id),
        ).fetchone()
        if row is None:
            raise WorkflowStoreError("workflow run is not present in the selected project")
        version, payload = row
        snapshot = json.loads(payload)
        if snapshot.get("id") != run_id or snapshot.get("project_id") != self.project_id or snapshot.get("version") != version:
            raise WorkflowStoreError("workflow snapshot identity or version does not match stored state")
        _shape(snapshot)
        return snapshot

    def create(
        self, snapshot: dict, *, idempotency_key: str | None = None, actor: str = "operator",
    ) -> tuple[dict, bool]:
        """Create a run once for an identical request, or return its persisted state."""
        if not isinstance(snapshot, dict):
            raise WorkflowStoreError("workflow snapshot must be a JSON object")
        actor = _actor(actor)
        snapshot = dict(snapshot)
        snapshot.setdefault("state", "CREATED")
        snapshot.setdefault("stages", {})
        snapshot.setdefault("project_id", self.project_id)
        if snapshot["project_id"] != self.project_id:
            raise WorkflowStoreError("workflow input belongs to a different project")
        request_hash = _request_digest(snapshot)
        if idempotency_key is not None:
            if not stable_id(idempotency_key) or redact(idempotency_key) != idempotency_key:
                raise WorkflowStoreError("invalid workflow idempotency key")
            key = digest({"key": idempotency_key})
        else:
            key = request_hash
        now = utc_now()
        snapshot.update(id=snapshot.get("id") or f"run-{uuid.uuid4().hex}", version=1, created_at=now, updated_at=now)
        if not stable_id(snapshot["id"]) or redact(snapshot["id"]) != snapshot["id"]:
            raise WorkflowStoreError("invalid workflow run ID")
        _shape(snapshot)
        if snapshot["state"] == "RUNNING" or any(
            stage.get("state") == "RUNNING" for stage in snapshot["stages"].values()
        ):
            raise WorkflowStoreError("create the workflow before claiming stages")
        snapshot = redact(snapshot)
        _shape(snapshot)
        with self._connection(write=True, create=True) as connection:
            prior = connection.execute("SELECT id, request_hash FROM runs WHERE idempotency = ?", (key,)).fetchone()
            if prior:
                if prior[1] != request_hash:
                    raise WorkflowStoreError("idempotency key was already used for a different request")
                return self._snapshot(connection, prior[0]), False
            if connection.execute("SELECT 1 FROM runs WHERE id = ?", (snapshot["id"],)).fetchone():
                raise WorkflowStoreError("workflow run ID is already in use")
            connection.execute(
                "INSERT INTO runs(id, project_id, idempotency, request_hash, version, payload) VALUES (?, ?, ?, ?, ?, ?)",
                (snapshot["id"], self.project_id, key, request_hash, snapshot["version"], _json(snapshot)),
            )
            tx = WorkflowTransaction(connection, snapshot, actor, project=self.root)
            tx.event("workflow_created", reason="Workflow request recorded", new_state=snapshot["state"])
            return snapshot, True

    def snapshot(self, run_id: str) -> dict:
        with self._connection() as connection:
            return self._snapshot(connection, run_id)

    def transact(
        self, run_id: str, change, *, actor: str = "operator",
        reason: str = "workflow state update", allow_amend: bool = False,
    ):
        """Apply an internal data-only callback atomically. Do execution outside the lock."""
        if not callable(change) or type(allow_amend) is not bool:
            raise WorkflowStoreError("workflow mutation requires a callable and explicit amendment flag")
        actor, reason = _actor(actor), _reason(reason)
        if allow_amend and not reason.strip():
            raise WorkflowStoreError("workflow amendment requires a reason")
        with self._connection(write=True) as connection:
            before = self._snapshot(connection, run_id)
            after = json.loads(_json(before))
            tx = WorkflowTransaction(connection, after, actor, project=self.root)
            result = change(after, tx)
            _validate_transition(before, after, allow_amend=allow_amend)
            if before["state"] != after["state"]:
                tx.event("workflow_transition", reason=reason,
                         previous_state=before["state"], new_state=after["state"])
            for stage in sorted(after["stages"]):
                old, new = before["stages"][stage]["state"], after["stages"][stage]["state"]
                if old != new:
                    artifact = after["stages"][stage].get("latest_artifact")
                    tx.event("stage_transition", stage=stage, reason=reason, evidence=(artifact,) if artifact else (),
                             previous_state=old, new_state=new)
            amended = {key: {"previous_hash": digest(before.get(key)), "new_hash": digest(after.get(key))}
                       for key in ("task", "input", "plan") if before.get(key) != after.get(key)}
            if amended:
                tx.event("workflow_amended", reason=reason, details=amended)
            if after != before or tx.changed:
                after["version"] = before["version"] + 1
                after["updated_at"] = utc_now()
                cleaned = redact(after)
                after.clear()
                after.update(cleaned)
                connection.execute(
                    "UPDATE runs SET version = ?, payload = ? WHERE id = ? AND version = ?",
                    (after["version"], _json(after), run_id, before["version"]),
                )
        if tx.learning_events:
            from .memory_learning import auto_collect

            for origin, identifier in tx.learning_events:
                auto_collect(self.root, origin, identifier)
        return result

    def _read_records(self, collection: str, run_id: str, stage: str | None = None) -> list[dict]:
        with self._connection() as connection:
            snapshot = self._snapshot(connection, run_id)
            _stage_id(snapshot, stage, optional=True)
            return _records(connection, collection, run_id, stage)

    def history(self, run_id: str, stage: str | None = None) -> list[dict]:
        return self._read_records("events", run_id, stage)

    def artifacts(self, run_id: str, stage: str | None = None) -> list[dict]:
        return _check_artifacts(self._read_records("artifacts", run_id, stage))

    def approvals(self, run_id: str, stage: str | None = None) -> list[dict]:
        return self._read_records("approvals", run_id, stage)

    def attempts(self, run_id: str, stage: str | None = None) -> list[dict]:
        return self._read_records("attempts", run_id, stage)
