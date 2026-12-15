"""Typed EOC lifecycle events and deterministic dispatch of trusted checks."""

from __future__ import annotations

import re
from contextvars import ContextVar, copy_context
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path, PurePosixPath
from queue import Empty, Queue
from sys import version as python_version
from threading import Thread
from time import monotonic
from uuid import uuid4

from .agent_capabilities import CAPABILITIES
from .change_detection import (
    Change,
    ChangeSet,
    project_identity,
    read_content,
    visible_path,
)
from .hook_store import HookStore
from .input_validation import require_shape
from .rules import (
    EDITIONS,
    load_catalog,
    read_json,
    safe_path,
    valid_path,
    valid_series,
)
from .selection import path_matches
from .task_status import portable_text
from .workflow_store import digest, redact, utc_now

EVENTS = frozenset({
    "session_start", "session_end", "before_task", "after_task", "before_discovery", "after_discovery",
    "before_design", "after_design", "before_implementation", "before_file_edit", "after_file_edit",
    "after_python_edit", "after_xml_edit", "after_csv_edit", "after_javascript_edit", "after_manifest_edit",
    "after_security_edit", "before_test", "after_test", "before_commit", "after_commit", "before_merge",
    "before_release", "task_completion", "workflow_failure",
})
GATES = frozenset(f"QG-{number:02d}" for number in range(1, 13))
OPERATIONS = frozenset(f"quality:{gate}" for gate in GATES)
RESULT_STATES = ("FAIL", "BLOCKED", "NOT_RUN", "WARNING", "PASS", "NOT_APPLICABLE")
MODES = frozenset({"local", "manual", "offline", "read_only", "dry_run", "replay", "disposable", "test", "production",
                   "github", "git", "codex", "automatic", "plan", "supervised"})
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")
_HOOK_ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_REVISION = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
_KINDS = frozenset({"added", "modified", "deleted", "renamed", "copied", "type_changed", "unverified", "explicit"})
_PROFILES = frozenset({"FAST", "STANDARD", "STRICT"})
_PROFILE_NAME = re.compile(r"[A-Z][A-Z0-9_-]{1,39}\Z")
_ORIGINS = frozenset({"staged", "unstaged", "untracked", "snapshot", "workspace"})
_CONDITIONS = {"paths", "exclude_paths", "suffixes", "kinds", "modes", "staged", "has_changes"}
_MAX_CONFIG = 256 * 1024
_MAX_RESULTS = 500
_ACTIVE = ContextVar("eoc_hook_active", default=False)
_QUALITY_ADAPTER = object()


@dataclass(frozen=True)
class HookEvent:
    event_id: str
    name: str
    project_id: str
    workflow_id: str | None
    stage_id: str | None
    files: tuple[Change, ...]
    timestamp: str
    actor: str
    capabilities: tuple[str, ...]
    mode: str
    version: str | None
    edition: str | None
    revision: str | None
    staged: bool = False
    schema_version: int = 1


@dataclass(frozen=True)
class HookDefinition:
    id: str
    name: str
    description: str
    events: tuple[str, ...]
    priority: int
    conditions: dict
    versions: tuple[str, ...]
    editions: tuple[str, ...]
    capabilities: tuple[str, ...]
    timeout: int | float
    failure_policy: str
    operation: str
    output_contract: str
    related_rules: tuple[str, ...]
    related_gates: tuple[str, ...]
    profiles: tuple[str, ...]
    cache: bool
    layer: str


@dataclass(frozen=True)
class HookRegistry:
    hooks: dict[str, HookDefinition]
    digest: str


def _path_hash(project, path, *, staged):
    try:
        return sha256(read_content(project, path, staged=staged)).hexdigest()
    except FileNotFoundError:
        return None


def make_event(project, name, *, workflow_id=None, stage_id=None, files=None, changes=None, actor="operator",
               capabilities=(), mode="local", version=None, edition=None, revision=None, event_id=None,
               staged=False, timestamp=None):
    """Build an identity-bound event from locally observed paths or a change set."""
    identity = project_identity(project)
    if files is not None and changes is not None:
        raise ValueError("use explicit files or an observed change set")
    if changes is not None:
        if not isinstance(changes, ChangeSet) or changes.project_id != identity:
            raise ValueError("hook changes belong to a different project")
        staged = changes.source == "git-index"
        files = changes.records
    records = []
    for file in files or ():
        if isinstance(file, Change):
            records.append(file)
        elif visible_path(file):
            fingerprint = _path_hash(Path(project), file, staged=staged)
            records.append(Change(file, "explicit" if fingerprint else "deleted", None, fingerprint,
                                  origin="staged" if staged else "workspace"))
        else:
            raise ValueError("expected a visible project-relative hook file")
    require_shape(isinstance(mode, str) and not isinstance(capabilities, str),
                  "hook event mode and capability declarations must use their expected types")
    event = HookEvent(event_id if event_id is not None else str(uuid4()), name, identity, workflow_id, stage_id,
                      tuple(sorted(records, key=lambda row: (row.path, row.origin, row.kind))), timestamp or utc_now(),
                      actor, tuple(sorted(set(capabilities))), mode.lower().replace("-", "_"), version, edition,
                      revision, staged)
    _validate_event(event)
    return event


def _validate_event(event):
    def matches(pattern, value):
        return isinstance(value, str) and pattern.fullmatch(value)

    if (not isinstance(event, HookEvent) or type(event.schema_version) is not int or event.schema_version != 1
            or not isinstance(event.name, str) or event.name not in EVENTS
            or not matches(_ID, event.event_id) or not matches(_HASH, event.project_id)
            or not portable_text(event.actor) or not isinstance(event.mode, str) or event.mode not in MODES
            or type(event.staged) is not bool or not isinstance(event.files, tuple)
            or any(value is not None and not matches(_ID, value) for value in (event.workflow_id, event.stage_id))
            or (event.version is not None and not valid_series(event.version))
            or (event.edition is not None and event.edition not in EDITIONS)
            or (event.revision is not None and not matches(_REVISION, event.revision))
            or not isinstance(event.capabilities, tuple) or any(not isinstance(name, str) for name in event.capabilities)
            or not set(event.capabilities) <= set(CAPABILITIES)):
        raise ValueError("invalid EOC hook event identity, target or mode")
    if not isinstance(event.timestamp, str) or datetime.fromisoformat(event.timestamp).utcoffset() is None:
        raise ValueError("hook timestamp must include a timezone")
    for row in event.files:
        if (not isinstance(row, Change) or not visible_path(row.path) or not isinstance(row.kind, str)
                or row.kind not in _KINDS or not isinstance(row.origin, str) or row.origin not in _ORIGINS
                or (row.old_path is not None and not visible_path(row.old_path))
                or any(sha is not None and not matches(_HASH, sha) for sha in (row.before_hash, row.after_hash))):
            raise ValueError("invalid path or fingerprint in EOC hook event")


def _strings(value, *, allowed=None, optional=False):
    if (not isinstance(value, list) or (not optional and not value)
            or any(not isinstance(item, str) or not item or len(item) > 240 for item in value)
            or len(set(value)) != len(value) or (allowed is not None and not set(value) <= allowed)):
        raise ValueError("expected a distinct array of permitted strings")
    return tuple(value)


def _validate_conditions(value):
    if not isinstance(value, dict) or set(value) - _CONDITIONS:
        raise ValueError("hook conditions accept only declared filters")
    result = {}
    for name, entries in value.items():
        if name in {"staged", "has_changes"}:
            if type(entries) is not bool:
                raise ValueError(f"hook condition {name} requires a boolean")
            result[name] = entries
        else:
            allowed = _KINDS if name == "kinds" else MODES if name == "modes" else None
            result[name] = _strings(entries, allowed=allowed)
            if name in {"paths", "exclude_paths"} and any(not valid_path(item, glob=True) for item in entries):
                raise ValueError("hook path filters must be repository-relative globs")
            if name == "suffixes" and any(not re.fullmatch(r"\.[a-z0-9]{1,12}", item) for item in entries):
                raise ValueError("hook suffix filters must be lowercase file extensions")
    return result


def _definition(value, layer, rules):
    required = {"id", "name", "description", "events", "priority", "conditions", "versions", "editions",
                "capabilities", "timeout", "failure_policy", "operation", "output_contract", "related_rules",
                "related_gates", "profiles", "cache"}
    if not isinstance(value, dict) or value.keys() != required:
        raise ValueError("hook definition fields do not match the schema")
    row = dict(value)
    if (not isinstance(row["id"], str) or not _HOOK_ID.fullmatch(row["id"])
            or any(not portable_text(row[key]) for key in ("description", "name"))
            or type(row["priority"]) is not int or not 0 <= row["priority"] <= 1000
            or type(row["timeout"]) not in {int, float} or not 0.01 <= row["timeout"] <= 300
            or row["failure_policy"] not in ("block", "advisory")
            or not isinstance(row["operation"], str) or row["operation"] not in OPERATIONS
            or row["output_contract"] != "quality-result/v1" or type(row["cache"]) is not bool):
        raise ValueError("invalid hook ID, authority, registered operation or output contract")
    if layer != "canonical" and not row["id"].startswith(layer + "-"):
        raise ValueError(f"{layer} hooks require IDs starting with {layer}-")
    for key, allowed in (("events", EVENTS), ("versions", None), ("editions", set(EDITIONS)),
                         ("capabilities", set(CAPABILITIES)), ("related_rules", rules),
                         ("related_gates", GATES), ("profiles", _PROFILES if layer == "canonical" else None)):
        row[key] = _strings(row[key], allowed=allowed, optional=key == "capabilities")
    if any(item != "*" and not valid_series(item) for item in row["versions"]):
        raise ValueError("hook versions must be exact supported series or *")
    if row["operation"] != f"quality:{row['related_gates'][0]}":
        raise ValueError("hook operation must match its primary quality gate")
    if any(not _PROFILE_NAME.fullmatch(name) for name in row["profiles"]):
        raise ValueError("invalid named hook profile")
    if row["cache"] and row["operation"] != "quality:QG-03":
        raise ValueError("cached hooks must use a source-local quality operation")
    row["conditions"] = _validate_conditions(row["conditions"])
    return HookDefinition(**row, layer=layer)


def _config(root, path):
    candidate = safe_path(root, path)
    if not candidate.is_file():
        raise ValueError("hook configuration must be a regular project file")
    with candidate.open("rb") as stream:
        data = stream.read(_MAX_CONFIG + 1)
    if len(data) > _MAX_CONFIG:
        raise ValueError("hook configuration exceeds size limit")
    return read_json(data.decode("utf-8"))


def load_registry(repository, *, project=None, organization=None, extension=None):
    """Read the canonical library and optional additive project-local policy registries."""
    repository = Path(repository).resolve(strict=True)
    rules = load_catalog(repository).rules
    rule_ids = {rule.id for rule in rules}
    root = Path(project).resolve(strict=True) if project is not None else None
    if (organization or extension) and root is None:
        raise ValueError("hook extensions require an explicit project")
    hooks = {}
    for layer, home, name in (("canonical", repository, "hooks/registry.yaml"),
                              ("organization", root, organization), ("project", root, extension)):
        if not name:
            continue
        manifest = _config(home, name)
        if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", "hooks"}
                or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
                or not isinstance(manifest["hooks"], list) or len(manifest["hooks"]) > 128):
            raise ValueError("invalid hook registry schema")
        for value in manifest["hooks"]:
            if isinstance(value, str):
                if layer == "canonical" and not value.startswith("hooks/"):
                    raise ValueError("canonical hook definitions must remain in hooks")
                value = _config(home, value)
            hook = _definition(value, layer, rule_ids)
            if hook.id in hooks:
                raise ValueError(f"hook extensions may not replace hook {hook.id}")
            hooks[hook.id] = hook
        if layer == "canonical" and (
            {event for hook in hooks.values() for event in hook.events} != EVENTS
            or {hook.operation for hook in hooks.values()} != OPERATIONS
        ):
            raise ValueError("canonical hook library must cover every event and quality gate")
    ordered = dict(sorted(hooks.items(), key=lambda item: (item[1].priority, item[0])))
    fingerprint = digest([[asdict(hook) for hook in ordered.values()], [rule.record(body=True) for rule in rules]])
    return HookRegistry(ordered, fingerprint)


def _targets(hook, files):
    conditions = hook.conditions

    def matches(path):
        return ((not conditions.get("paths") or any(path_matches(path, item) for item in conditions["paths"]))
                and not any(path_matches(path, item) for item in conditions.get("exclude_paths", ()))
                and (not conditions.get("suffixes") or PurePosixPath(path).suffix.lower() in conditions["suffixes"]))

    return tuple(row for row in files if
                 (not conditions.get("kinds") or row.kind in conditions["kinds"])
                 and any(matches(path) for path in (row.path, row.old_path) if path is not None))


def _selected_profiles(profile, profile_base):
    profile = (profile or "FAST").upper()
    if profile in _PROFILES and profile_base in (None, profile):
        return frozenset({profile})
    if profile not in _PROFILES and _PROFILE_NAME.fullmatch(profile) and profile_base in _PROFILES:
        return frozenset({profile, profile_base})
    raise ValueError("unknown hook profile or missing its verified canonical base")


def select_hooks(registry, event, *, profile=None, profile_base=None):
    """Select deterministically using event, target and matching file conditions."""
    _validate_event(event)
    profiles = _selected_profiles(profile, profile_base)
    result = []
    for hook in registry.hooks.values():
        conditions = hook.conditions
        if (event.name not in hook.events or not profiles.intersection(hook.profiles)
                or (event.version and "*" not in hook.versions and event.version not in hook.versions)
                or (event.edition and event.edition not in hook.editions)
                or (conditions.get("modes") and event.mode not in conditions["modes"])
                or ("staged" in conditions and event.staged != conditions["staged"])
                or ("has_changes" in conditions and bool(event.files) != conditions["has_changes"])):
            continue
        if (any(name in conditions for name in ("paths", "suffixes", "kinds", "exclude_paths"))
                and not _targets(hook, event.files)):
            continue
        result.append(hook)
    return tuple(result)


def _aggregate(results):
    statuses = []
    for item in results:
        status = item["status"]
        if item["failure_policy"] == "advisory" and status in {"FAIL", "BLOCKED", "NOT_RUN"}:
            status = "WARNING"
        elif item["failure_policy"] == "block" and status == "NOT_RUN":
            status = "BLOCKED"
        statuses.append(status)
    return next((state for state in RESULT_STATES if state in statuses), "NOT_APPLICABLE")


class _ValidatorFailure(Exception):
    """An adapter raised an exception that must stay inside the worker."""


def _call_validator(handler, event, hook):
    try:
        return handler(event, hook, hook.timeout)
    except Exception as error:
        # Third-party validators can raise arbitrary exceptions containing private input.
        # Keep the thread boundary opaque and allow process-level interrupts to propagate.
        raise _ValidatorFailure from error


def _run(handler, event, hook):
    queue = Queue(maxsize=1)
    context = copy_context()

    def invoke():
        try:
            output = context.run(_call_validator, handler, event, hook)
        except _ValidatorFailure:
            queue.put((False, None))
        else:
            queue.put((True, output))

    Thread(target=invoke, name=f"eoc-{hook.id}", daemon=True).start()
    try:
        ok, output = queue.get(timeout=hook.timeout)
    except Empty:
        return {"status": "BLOCKED", "reason": "validation deadline exceeded", "findings": []}
    if not ok:
        return {"status": "FAIL", "reason": "registered validator failed", "findings": []}
    if (isinstance(output, list) and output and len(output) <= _MAX_RESULTS
            and all(isinstance(item, dict) and item.get("status") in RESULT_STATES for item in output)):
        output = {"status": next(state for state in RESULT_STATES if any(
            row["status"] == state for row in output)), "findings": output}
    if not isinstance(output, dict) or output.get("status") not in RESULT_STATES:
        return {"status": "BLOCKED", "reason": "validator did not return a quality-result/v1 status", "findings": []}
    try:
        sanitized = redact(output)
        digest(sanitized)
    except (TypeError, ValueError, RecursionError):
        return {"status": "BLOCKED", "reason": "validator result is not portable", "findings": []}
    return sanitized


def _signature(event):
    return {key: value for key, value in asdict(event).items() if key not in {"event_id", "timestamp"}}


def _scope_current(project, event):
    try:
        return all(row.kind != "unverified" and
                   _path_hash(project, row.path, staged=event.staged or row.origin == "staged") == row.after_hash
                   for row in event.files)
    except (OSError, ValueError):
        return False


def dispatch(project, registry, event, handlers, *, context_fingerprint="", profile=None, profile_base=None):
    """Dispatch registered validators, recording an atomic event result and safe reusable observations."""
    if _ACTIVE.get():
        raise ValueError("recursive EOC hook dispatch is blocked")
    if not isinstance(context_fingerprint, str) or (context_fingerprint and not _HASH.fullmatch(context_fingerprint)):
        raise ValueError("hook cache context requires a SHA-256 fingerprint")
    profile = (profile or "FAST").upper()
    selected = select_hooks(registry, event, profile=profile, profile_base=profile_base)
    if project_identity(project) != event.project_id:
        raise ValueError("hook event belongs to a different project")
    profile_key = (profile, profile_base or profile)
    identity = digest([_signature(event), registry.digest, context_fingerprint, profile_key,
                       sorted(set(handlers) & OPERATIONS)])
    store = HookStore(project)
    fresh, acknowledgement = store.claim(asdict(event), identity)
    if not fresh:
        if acknowledgement is not None and not _scope_current(project, event):
            return {"status": "BLOCKED", "reason": "replayed event content is stale", "event": asdict(event),
                    "results": [], "reused": False, "profile": profile}
        return ({**acknowledgement, "reused": True} if acknowledgement is not None else
                {"status": "BLOCKED", "reason": "event still running or interrupted", "event": asdict(event),
                 "results": [], "reused": False, "profile": profile})
    active = _ACTIVE.set(True)
    results, cache = [], {}
    try:
        for hook in selected:
            start = monotonic()
            scoped = replace(event, files=_targets(hook, event.files))
            reusable = bool(context_fingerprint and hook.cache)
            key = digest([hook.id, registry.digest, _signature(scoped), context_fingerprint, profile_key, python_version])
            output = store.cached(key) if reusable else None
            cached = output is not None
            missing = sorted(set(hook.capabilities) - set(event.capabilities))
            if missing or hook.operation not in handlers:
                output = {"status": "BLOCKED" if hook.failure_policy == "block" else "NOT_RUN",
                          "reason": "required validation capability or adapter unavailable",
                          "missing_capabilities": missing, "findings": []}
                cached = False
            elif not _scope_current(project, scoped):
                output = {"status": "BLOCKED", "reason": "event file hashes could not be verified", "findings": []}
                cached = False
            elif not cached:
                output = _run(handlers[hook.operation], scoped, hook)
                if not _scope_current(project, scoped):
                    output = {"status": "BLOCKED", "reason": "event files changed during validation", "findings": []}
                if reusable and output["status"] in {"PASS", "WARNING", "FAIL", "NOT_APPLICABLE"} and "reason" not in output:
                    cache[key] = output
            results.append({"hook_id": hook.id, "gate_ids": list(hook.related_gates), "operation": hook.operation,
                            "status": output["status"], "failure_policy": hook.failure_policy,
                            "builtin_quality": getattr(handlers.get(hook.operation), "_adapter", None) is _QUALITY_ADAPTER,
                            "cached": cached, "duration_ms": round((monotonic() - start) * 1000, 3),
                            "output": output})
        response = {"status": _aggregate(results), "event": asdict(event), "results": results,
                    "reused": False, "profile": profile}
        store.finish(event.event_id, response, cache)
        if not event.workflow_id:
            # Workflow-owned events are collected only after the outer commit.
            from .memory_learning import auto_collect

            auto_collect(project, "hook", event.event_id)
        return response
    finally:
        _ACTIVE.reset(active)


def history(project, *, limit=100):
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("hook history limits are 1–1000")
    return HookStore(project).history(limit)
