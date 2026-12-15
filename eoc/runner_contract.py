"""Strict portable contracts and content-addressed addon snapshots for the local runner."""

import hashlib
import os
import re
import stat
from datetime import datetime
from pathlib import Path
from uuid import UUID

from .input_validation import require_shape
from .platform_support import WINDOWS, open_read, windows_local
from .task_status import stable_id
from .workflow_store import digest

SCHEMA_VERSION = 1
PINNED_COMMUNITY_REVISION = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
OPERATIONS = frozenset({
    "environment_preflight", "validate_module", "clean_install", "module_upgrade", "run_module_tests",
    "run_concurrency_tests", "verify_data_persistence", "collect_test_results", "cleanup_owned_resources",
})
RUNTIME_OPERATIONS = frozenset({
    "clean_install", "module_upgrade", "run_module_tests", "run_concurrency_tests", "verify_data_persistence",
})
REQUEST_OPERATIONS = OPERATIONS - {"collect_test_results", "cleanup_owned_resources"}
PROFILES = {"fast": "validate_module", "standard": "run_module_tests", "strict": "verify_data_persistence"}
OUTCOMES = frozenset({"PASS", "FAIL", "BLOCKED", "NOT_RUN"})
CHECKS = {
    "clean_install", "run_module_tests", "multi_company", "concurrency", "module_upgrade", "data_persistence",
    "module_validation", "environment_preflight",
}
CONTRACT = {
    "environment_preflight": "host-and-target-evidence",
    "validate_module": "manifest-and-content-evidence",
    **dict.fromkeys(RUNTIME_OPERATIONS, "odoo-framework-and-docker-evidence"),
}
MODULE = re.compile(r"[a-z][a-z0-9_]{0,79}")
DIGEST = re.compile(r"[0-9a-f]{64}")
SAFE_RELATIVE = re.compile(r"[A-Za-z0-9_.-]+")
REJECTED_SUFFIXES = {".pem", ".key", ".pfx", ".p12", ".env", ".sqlite", ".sqlite3", ".db", ".log"}
MAX_FILES = 2_000
MAX_FILE = 4 * 1024 * 1024
MAX_ADDON = 48 * 1024 * 1024


def date(value):
    """Parse a timezone-aware timestamp."""
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("expected an ISO 8601 timestamp")
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("expected a timezone-aware timestamp")
    return instant


def hash_value(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def request_id(value):
    if not isinstance(value, str) or not value.startswith("runner-") or len(value) != 39:
        return False
    try:
        return UUID(value[7:]).hex == value[7:]
    except ValueError:
        return False


def validate_request(request):
    fields = {
        "schema_version", "request_id", "project_id", "workflow_run_id", "stage_id", "operation", "module",
        "module_sha256", "source_revision", "target_version", "edition", "test_profile", "expected_output",
        "authorization_ref", "approval_digest", "stage_input_hash", "created_at", "expires_at", "request_digest",
    }
    optional = {"proposal_artifact_id", "proposal_artifact_digest"}
    if not isinstance(request, dict) or set(request) not in (fields, fields | optional):
        raise ValueError("unknown or missing runner request fields")
    if optional.issubset(request) and (not stable_id(request["proposal_artifact_id"])
                                       or not hash_value(request["proposal_artifact_digest"])):
        raise ValueError("invalid native QA proposal artifact reference")
    if (type(request["schema_version"]) is not int or request["schema_version"] != SCHEMA_VERSION
            or not request_id(request["request_id"]) or not hash_value(request["project_id"])
            or not all(stable_id(request[k]) for k in ("workflow_run_id", "stage_id", "authorization_ref"))
            or not all(hash_value(request[k]) for k in ("module_sha256", "approval_digest", "stage_input_hash",
                                                       "request_digest"))
            or not isinstance(request["module"], str) or not MODULE.fullmatch(request["module"])
            or request["source_revision"] != PINNED_COMMUNITY_REVISION
            or request["target_version"] != "20.0" or request["edition"] != "community"
            or not isinstance(request["test_profile"], str) or request["test_profile"] not in PROFILES
            or not isinstance(request["operation"], str) or request["operation"] not in REQUEST_OPERATIONS
            or request["expected_output"] != CONTRACT[request["operation"]]):
        raise ValueError("unsupported runner request identity, operation, or target")
    created, expires = date(request["created_at"]), date(request["expires_at"])
    if not 0 < (expires - created).total_seconds() <= 3600:
        raise ValueError("runner requests must expire within one hour")
    if digest({k: v for k, v in request.items() if k != "request_digest"}) != request["request_digest"]:
        raise ValueError("runner request digest mismatch")
    return request


def validate_result(request, result):
    validate_request(request)
    binding = ("request_id", "request_digest", "project_id", "workflow_run_id", "stage_id",
               "module", "module_sha256", "source_revision", "test_profile", "operation", "expected_output")
    required = set(binding) | {
        "schema_version", "authorization_digest", "execution", "status", "checks", "test_counts", "steps",
        "environment", "evidence", "started_at", "ended_at", "content_fingerprint", "result_digest",
    }
    if not isinstance(result, dict) or set(result) != required:
        raise ValueError("unknown or missing runner result fields")
    if (type(result["schema_version"]) is not int or result["schema_version"] != SCHEMA_VERSION
            or any(result[k] != request[k] for k in binding) or result["content_fingerprint"] != request["module_sha256"]
            or result["execution"] != "TRUSTED_LOCAL_RUNNER" or not isinstance(result["status"], str)
            or result["status"] not in OUTCOMES
            or not hash_value(result["authorization_digest"]) or not hash_value(result["result_digest"])):
        raise ValueError("runner result binding mismatch")
    started, ended = date(result["started_at"]), date(result["ended_at"])
    if not date(request["created_at"]) <= started < date(request["expires_at"]) or started > ended:
        raise ValueError("runner result timestamps are outside request scope")
    checks = result["checks"]
    if (not isinstance(checks, dict) or set(checks) != CHECKS
            or any(not isinstance(value, str) or value not in OUTCOMES for value in checks.values())):
        raise ValueError("invalid runner check statuses")
    steps = result["steps"]
    require_shape(isinstance(steps, list) and isinstance(result["test_counts"], dict),
                  "runner steps and test counts must be structured")
    for step in steps:
        if (not isinstance(step, dict) or type(step.get("exit_code")) is not int
                or not hash_value(step.get("log_sha256")) or not stable_id(step.get("operation"))):
            raise ValueError("invalid runner operation evidence")
    for name, count in result["test_counts"].items():
        if (name not in {"install", "upgrade"} or not isinstance(count, dict)
                or any(type(count.get(k)) is not int or count[k] < 0 for k in ("native_methods", "total", "failures", "errors"))
                or count["native_methods"] > count["total"]):
            raise ValueError("invalid runner test counts")
    require_shape(isinstance(result["environment"], dict) and isinstance(result["evidence"], dict),
                  "missing runner environment identity or evidence")
    if result["status"] == "PASS":
        expected = {
            "environment_preflight": {"environment_preflight"},
            "validate_module": {"module_validation"},
            "clean_install": {"clean_install"},
            "module_upgrade": {"clean_install", "module_upgrade", "run_module_tests"},
            "run_module_tests": {"clean_install", "run_module_tests"},
            "run_concurrency_tests": {"clean_install", "run_module_tests", "concurrency"},
            "verify_data_persistence": {
                "clean_install", "run_module_tests", "module_upgrade", "multi_company", "concurrency", "data_persistence",
            },
        }[request["operation"]]
        if any(checks.get(k) != "PASS" for k in expected) or any(step["exit_code"] for step in steps):
            raise ValueError("runner result lacks a successful required check")
        operations = {step["operation"] for step in steps}
        if request["operation"] in RUNTIME_OPERATIONS and (
            not result["environment"].get("runner_id") or not result["environment"].get("database")
            or "clean-install" not in operations or not result["evidence"].get("source_verification")
        ):
            raise ValueError("runner result lacks runtime environment and install proof")
        if "run_module_tests" in expected:
            names = {"install", "upgrade"} if "module_upgrade" in expected else {"install"}
            for key in names:
                counts = result["test_counts"].get(key, {})
                if not counts.get("native_methods") or counts.get("failures") or counts.get("errors"):
                    raise ValueError("runner result lacks executed, successful module tests")
        for status, operation, evidence in (
            ("module_upgrade", "module-upgrade", None),
            ("multi_company", "business-direct-orm", "business"),
            ("concurrency", "concurrency", "concurrency"),
            ("data_persistence", "snapshot-after-upgrade", "persistence"),
        ):
            if status in expected and (operation not in operations or evidence and evidence not in result["evidence"]):
                raise ValueError("runner result lacks an executed required runtime operation")
    if digest({k: v for k, v in result.items() if k != "result_digest"}) != result["result_digest"]:
        raise ValueError("runner result digest mismatch")
    return result


def find_module(project, module):
    if not isinstance(module, str) or not MODULE.fullmatch(module):
        raise ValueError("expected a technical addon name")
    paths = [project / module, project / "addons" / module]
    found = [p for p in paths if p.is_symlink() or p.is_dir()]
    if len(found) != 1 or found[0].is_symlink() or found[0].parent.is_symlink() or not found[0].resolve().is_relative_to(project):
        raise ValueError("addon must have one unambiguous, project-contained directory")
    return found[0]


def _inventory_walk(addon):
    def raise_walk_error(error):
        raise error

    if WINDOWS:
        if not windows_local(addon):
            raise ValueError("expected a local addon directory without reparse points")
        for directory, children, files in os.walk(addon, followlinks=False, onerror=raise_walk_error):
            yield directory, children, files, None
    else:
        yield from os.fwalk(addon, follow_symlinks=False, onerror=raise_walk_error)


def _entry_info(directory, name, folder_fd):
    if WINDOWS:
        path = Path(directory) / name
        if not windows_local(path):
            raise ValueError("unexpected Windows addon path")
        return path.lstat()
    return os.stat(name, dir_fd=folder_fd, follow_symlinks=False)


def inventory(addon, *, copy_to=None):
    """Hash regular files and optionally copy the same reviewed bytes into a private snapshot."""
    addon = Path(addon)
    if WINDOWS:
        addon = addon.absolute()
        if copy_to is not None:
            raise ValueError("Runner snapshot writes require the POSIX operator lock.")
    if not addon.is_dir() or addon.is_symlink():
        raise ValueError("expected a regular addon directory")
    if copy_to is not None:
        copy_to.mkdir(parents=True, mode=0o700)
    records = {}
    total = 0
    for directory, children, files, folder_fd in _inventory_walk(addon):
        children.sort()
        for name in list(children):
            if name == "__pycache__" and stat.S_ISDIR(_entry_info(directory, name, folder_fd).st_mode):
                children.remove(name)
        for name in sorted(children + files):
            path = Path(directory) / name
            rel = path.relative_to(addon).as_posix()
            info = _entry_info(directory, name, folder_fd)
            if name.startswith(".") or not SAFE_RELATIVE.fullmatch(name) or stat.S_ISLNK(info.st_mode):
                raise ValueError(f"unexpected addon entry: {rel}")
            if stat.S_ISDIR(info.st_mode):
                continue
            if path.suffix == ".pyc":
                continue
            if path.suffix.lower() in REJECTED_SUFFIXES or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"unexpected addon file: {rel}")
            if info.st_size > MAX_FILE or len(records) >= MAX_FILES or total > MAX_ADDON - info.st_size:
                raise ValueError("addon exceeds local runner content limits")
            descriptor = (open_read(path) if WINDOWS else
                          os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder_fd))
            with os.fdopen(descriptor, "rb") as handle:
                current = os.fstat(handle.fileno())
                if (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino) or not stat.S_ISREG(current.st_mode):
                    raise ValueError(f"addon changed during snapshot: {rel}")
                data = handle.read(MAX_FILE + 1)
            if len(data) > MAX_FILE or total > MAX_ADDON - len(data):
                raise ValueError("addon exceeds local runner content limits")
            total += len(data)
            records[rel] = hashlib.sha256(data).hexdigest()
            if copy_to is not None:
                destination = copy_to / rel
                destination.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
                with destination.open("xb") as handle:
                    handle.write(data)
    if "__manifest__.py" not in records or "__init__.py" not in records:
        raise ValueError("addon snapshot requires a manifest and package initializer")
    lines = "".join(f"{checksum}  {name}\n" for name, checksum in sorted(records.items()))
    return {"files": records, "sha256": hashlib.sha256(lines.encode("ascii")).hexdigest()}
