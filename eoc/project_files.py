"""Project-local ownership and reversible, hash-checked edits. No global integration."""

import hashlib
import json
import os
import re
import stat
import tempfile
import tomllib
from pathlib import Path

from .change_detection import project_identity
from .platform_support import WINDOWS, open_read, private, redirected
from .rules import read_json

MANIFEST = ".eoc/project-files.json"
LIMIT = 4 * 1024 * 1024
TARGETS = {
    "init": re.compile(r"(?:\.gitignore|\.eoc/(?:project\.yaml|local\.yaml|mcp\.json|installation\.json))"),
    "codex": re.compile(
        r"(?:AGENTS\.md|\.codex/(?:config\.toml|hooks\.json|agents/[a-zA-Z0-9_.-]+\.toml)"
        r"|\.agents/skills/[a-zA-Z0-9_-]+/SKILL\.md)"
    ),
    "chatgpt": re.compile(r"\.eoc/artifacts/[a-zA-Z0-9_.-]+\.zip"),
}


def encode(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def _target(project, name):
    if not isinstance(name, str) or Path(name).is_absolute() or ".." in Path(name).parts or "\\" in name:
        raise ValueError("Project setup needs a confined relative filename.")
    leaf = project / name
    if leaf.resolve() != leaf or redirected(leaf):
        raise ValueError("Project integration cannot follow links.")
    return leaf


def read_file(project, name):
    file = _target(project, name)
    if not file.exists():
        return None
    info = file.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
        raise ValueError("Expected a small regular project file with no links.")
    with os.fdopen(open_read(file), "rb") as stream:
        body = stream.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise ValueError("Project integration file too large.")
    return body


def _validate_target(owner, name):
    if not isinstance(owner, str) or owner not in TARGETS or not isinstance(name, str) or not TARGETS[owner].fullmatch(name):
        raise ValueError("Out-of-scope integration target.")


def ownership(project):
    """Binding the ledger to the canonical root detects copied or moved project state."""
    raw = read_file(project, MANIFEST)
    if raw is None:
        return {}, None
    for path in (project / ".eoc", project / MANIFEST):
        if not private(path, path.stat(), 0o022 if path.is_dir() else 0o077):
            raise ValueError("Unsafe project ownership permissions. Verify the original operator and modes.")
    record = read_json(raw.decode("utf-8"))
    if (not isinstance(record, dict) or record.get("schema_version") != 1
            or not isinstance(record.get("files"), dict)):
        raise ValueError("Invalid integration ledger. Restore its original private copy.")
    if record.get("project_id") != project_identity(project):
        raise ValueError("Project moved or duplicated. Restore the original path or initialize a clean project.")
    for name, row in record["files"].items():
        if not isinstance(row, dict) or set(row) != {"owner", "hash", "original", "mode"}:
            raise ValueError("Invalid project ownership entry.")
        _validate_target(row["owner"], name)
        for key in ("hash", "original"):
            if key == "original" and row[key] is None:
                continue
            if not isinstance(row[key], str) or not re.fullmatch("[0-9a-f]{64}", row[key]):
                raise ValueError("Invalid ownership fingerprint.")
        if type(row["mode"]) is not int or not 0 <= row["mode"] <= 0o777:
            raise ValueError("Invalid managed file permissions.")
    return record["files"], raw


def _write(file, data, mode):
    if data is None:
        file.unlink()
        return
    fd, name = tempfile.mkstemp(dir=file.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, mode)
        os.replace(name, file)
    finally:
        Path(name).unlink(missing_ok=True)


def _commit(project, changes):
    """Recheck preimages before each replacement. Unwind completed edits on ordinary failures."""
    created, written = [], []
    try:
        for name, (before, after, mode) in changes.items():
            if read_file(project, name) != before:
                raise ValueError(f"{name} was modified during setup. Review and retry.")
            file = _target(project, name)
            for directory in reversed(file.parents):
                if directory.is_relative_to(project) and not directory.exists():
                    directory.mkdir(mode=0o700)
                    created.append(directory)
                    if WINDOWS and directory == project / ".eoc" and not private(directory, directory.lstat()):
                        raise ValueError("Use an owner-controlled project directory with a private NTFS ACL.")
            _write(file, after, mode)
            written.append(name)
    except BaseException:
        for name in reversed(written):
            before, after, mode = changes[name]
            if read_file(project, name) == after:
                _write(_target(project, name), before, mode)
        for directory in reversed(created):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
        raise


def _section(owner, name, original, body):
    start = f"BEGIN EOC {owner}"
    end = f"END EOC {owner}"
    text = (original or b"").decode("utf-8")
    if start in text or end in text or "\x00" in text:
        raise ValueError("Ambiguous managed section.")
    if name.endswith(".md"):
        start, end = f"<!-- {start} -->", f"<!-- {end} -->"
    else:
        start, end = f"# {start}", f"# {end}"
    newline = "\r\n" if "\r\n" in text else "\n"
    block = "\n".join((start, body.strip("\n"), end, "")).replace("\n", newline)
    text += (newline if text and not text.endswith("\n") else "") + block
    if name.endswith(".toml"):
        tomllib.loads(text)
    return text.encode()


def _edit(project, owner, files, sections, dry_run, detach, replace_owner=False):
    project = Path(project).resolve(strict=True)
    if not project.is_dir() or (owner is not None and owner not in TARGETS):
        raise ValueError("Invalid project or integration owner.")
    if set(files) & set(sections):
        raise ValueError("Ambiguous setup action.")
    folder = _target(project, ".eoc")
    if folder.exists() and (not folder.is_dir() or not private(folder, folder.stat(), 0o022)):
        raise ValueError("The project .eoc directory must be private to its operator.")
    ledger, raw = ownership(project)
    result = {"status": "PREVIEW" if dry_run else "PASS", "created": [], "updated": [], "unchanged": [],
              "removed": [], "restored": [], "conflicts": [], "patches": {}}
    changes = {}
    desired_names = set(files) | set(sections)
    names = desired_names.copy()
    if detach or replace_owner:
        names.update(key for key, row in ledger.items() if owner is None or row["owner"] == owner)
    for name in sorted(names):
        _validate_target(owner if owner is not None else ledger[name]["owner"], name)
        row = ledger.get(name)
        current = read_file(project, name)
        mode = stat.S_IMODE((project / name).stat().st_mode) & 0o777 if current is not None else (0o666 if WINDOWS else 0o600)
        try:
            if row:
                if (owner and owner != row["owner"]) or digest(current) != row["hash"] or mode != row["mode"]:
                    raise ValueError("Managed file changed.")
                old = row["original"]
                original = read_file(project, f".eoc/backups/{old}") if old else None
                if digest(original) != old:
                    raise ValueError("Original backup unavailable.")
            else:
                if current is not None and name not in sections:
                    raise ValueError("Unmanaged file.")
                original = current
                if name == ".gitignore" and current and any(
                        line.strip() in (b"/.eoc/", b".eoc/") for line in current.splitlines()):
                    result["unchanged"].append(name)
                    continue
            if name not in desired_names:
                desired = original
                action = "removed" if original is None else "restored"
                del ledger[name]
            else:
                desired = _section(owner, name, original, sections[name]) if name in sections else files[name]
                if current == desired:
                    result["unchanged"].append(name)
                    continue
                if not isinstance(desired, bytes) or len(desired) > LIMIT:
                    raise ValueError("Managed file exceeds limit.")
                if original is not None:
                    backup = f".eoc/backups/{digest(original)}"
                    saved = read_file(project, backup)
                    if saved is None:
                        changes[backup] = (None, original, 0o600)
                    elif saved != original:
                        raise ValueError("Mismatched backup.")
                ledger[name] = {"owner": owner, "hash": digest(desired), "original": digest(original), "mode": mode}
                action = "updated" if current is not None else "created"
            result[action].append(name)
            changes[name] = (current, desired, mode)
        except ValueError:
            result["conflicts"].append(name)
            if name in sections:
                from .mcp_contract import redact

                block = _section(owner, name, None, sections[name]).decode().splitlines()
                lines = ["+" + (line.split("=", 1)[0] + '= "<local value>"' if name.endswith(".toml")
                               and line.startswith(("args ", "command ", "cwd ")) else redact(line, (str(project),)))
                         for line in block]
                result["patches"][name] = "\n".join([f"--- a/{name}", f"+++ b/{name}", f"@@ -0,0 +1,{len(lines)} @@", *lines])
    if result["conflicts"]:
        result["status"] = "CONFLICT"
    elif changes and not dry_run:
        record = {"schema_version": 1, "project_id": project_identity(project), "files": ledger}
        changes[MANIFEST] = (raw, encode(record) if ledger else None, 0o600)
        lock = project / ".eoc-setup.lock"
        try:
            lock.mkdir(mode=0o700)
        except FileExistsError as exc:
            raise ValueError("Concurrent or interrupted setup. Inspect .eoc-setup.lock before retrying.") from exc
        try:
            if read_file(project, MANIFEST) != raw:
                raise ValueError("Concurrent project edit. Review and retry setup.")
            _commit(project, changes)
        finally:
            lock.rmdir()
    return result


def apply_files(project: Path, owner: str, files: dict[str, bytes], *, sections=None, dry_run=False, replace_owner=False):
    return _edit(project, owner, files, sections or {}, dry_run, False, replace_owner)


def detach_files(project: Path, owner: str | None = None, *, dry_run=False):
    return _edit(project, owner, {}, {}, dry_run, True)

