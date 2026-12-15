"""Project-isolated file fingerprints and scoped Odoo change observations."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .platform_support import WINDOWS, git_program, open_read, windows_parts_ok
from .rules import valid_path
from .workflow_store import digest

MAX_CONTENT = 64 * 1024 * 1024
EXCLUDED = frozenset({".eoc", ".git", ".venv", "node_modules", "__pycache__", ".cache",
                      ".ruff_cache", ".pytest_cache", ".mypy_cache", ".codex"})
PRIVATE_SUFFIXES = (".sqlite", ".sqlite3", ".pem", ".key")
GIT_OBJECT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
GIT_COMMAND_TIMEOUT = 10


@dataclass(frozen=True)
class Change:
    """One observed file change in the index, working tree or snapshot."""

    path: str
    kind: str
    before_hash: str | None
    after_hash: str | None
    old_path: str | None = None
    origin: str = "workspace"


@dataclass(frozen=True)
class ChangeSet:
    project_id: str
    records: tuple[Change, ...]
    source: str
    fingerprint: str
    issues: tuple[str, ...] = ()


def project_identity(project: Path) -> str:
    return hashlib.sha256(os.fsencode(Path(project).resolve(strict=True))).hexdigest()


def visible_path(path: str) -> bool:
    if not valid_path(path) or any(0xD800 <= ord(char) <= 0xDFFF for char in path):
        return False
    parts = PurePosixPath(path).parts
    return (
        not any(part in EXCLUDED for part in parts) and not parts[-1].startswith((".env", "id_rsa", "id_ed25519"))
        and not parts[-1].endswith(PRIVATE_SUFFIXES) and parts[-1] != "eoc.local.yaml"
    )


def _git_environment() -> dict[str, str]:
    environment = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "TMPDIR") if name in os.environ}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
                       LC_ALL="C", GIT_OPTIONAL_LOCKS="0")
    return environment


def _git(project: Path, *args: str, check=True) -> bytes | None:
    try:
        command = [git_program(), "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false", *args]
        result = subprocess.run(command, cwd=project, env=_git_environment(), stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=GIT_COMMAND_TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("could not observe the project Git state") from error
    if result.returncode:
        if check:
            raise ValueError("could not read the selected project Git state")
        return None
    return result.stdout


def _git_project(project: Path) -> bool:
    try:
        executable = git_program()
    except FileNotFoundError:
        executable = None
    if not executable or shutil.which(executable) is None:
        if os.path.lexists(project / ".git"):
            raise ValueError("Git is required to read this project's index")
        return False
    return _git(project, "rev-parse", "--is-inside-work-tree", check=False) in {b"true\n", b"true\r\n"}


def _checked_content(file):
    info = os.fstat(file.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CONTENT:
        raise ValueError("validation supports regular project files up to 64 MiB")
    content = file.read(info.st_size + 1)
    after = os.fstat(file.fileno())
    if len(content) != info.st_size or (after.st_mtime_ns, after.st_ctime_ns, after.st_size) != (
        info.st_mtime_ns, info.st_ctime_ns, info.st_size
    ):
        raise ValueError("file changed while reading validation content")
    return content


def _file_bytes(project: Path, path: str) -> bytes:
    """Walk file descriptors so an intermediate symlink cannot escape the root."""
    if WINDOWS:
        if not windows_parts_ok(PurePosixPath(path).parts):
            raise ValueError("unsafe Windows project path")
        with os.fdopen(open_read(project / path), "rb") as stream:
            return _checked_content(stream)
    root = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    directory = root
    parts = PurePosixPath(path).parts
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            if directory != root:
                os.close(directory)
            directory = child
        descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(descriptor, "rb") as file:
            return _checked_content(file)
    finally:
        if directory != root:
            os.close(directory)
        os.close(root)


def _blob(project: Path, oid: str) -> bytes:
    if not GIT_OBJECT.fullmatch(oid):
        raise ValueError("invalid Git object identity")
    size = _git(project, "cat-file", "-s", oid)
    if int(size) > MAX_CONTENT:
        raise ValueError("staged file exceeds the validation size limit")
    return _git(project, "cat-file", "blob", oid)


def _index_entry(project: Path, path: str) -> str:
    entries = _git(project, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", path).split(b"\0")
    expected = os.fsencode(path)
    for entry in entries:
        metadata, _, name = entry.partition(b"\t")
        if name == expected:
            mode, oid, stage = metadata.split()
            if stage != b"0" or mode not in {b"100644", b"100755"}:
                raise ValueError("validation requires a regular, resolved staged file")
            return oid.decode("ascii")
    raise FileNotFoundError(path)


def read_content(project: Path, path: str, *, staged: bool = False) -> bytes:
    """Read scoped file content from index or worktree without following symlinks."""
    project = Path(project).resolve(strict=True)
    if not visible_path(path):
        raise ValueError("expected a visible repository-relative validation path")
    return _blob(project, _index_entry(project, path)) if staged else _file_bytes(project, path)


def _work_hash(project: Path, path: str) -> str | None:
    try:
        return hashlib.sha256(_file_bytes(project, path)).hexdigest()
    except FileNotFoundError:
        return None


def snapshot(project: Path) -> dict[str, str]:
    """Return stable content hashes for visible regular files in a workspace."""
    root = Path(project).resolve(strict=True)
    result = {}
    for directory, dirs, filenames in os.walk(root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(name for name in dirs if visible_path((base / name).relative_to(root).as_posix())
                         and not (base / name).is_symlink())
        for name in sorted(filenames):
            file = base / name
            path = file.relative_to(root).as_posix()
            if (visible_path(path) and file.is_file() and not file.is_symlink()
                    and (fingerprint := _work_hash(root, path)) is not None):
                result[path] = fingerprint
    return result


def _git_delta(project: Path, *, staged: bool) -> tuple[list[Change], list[str]]:
    origin = "staged" if staged else "unstaged"
    command = ["diff", "--raw", "-z", "--no-abbrev", "--find-renames", "--relative",
               "--no-ext-diff", "--no-textconv", "--ignore-submodules=all"]
    if staged:
        command.append("--cached")
    raw = _git(project, *command, "--", ".")
    fields = iter(raw.rstrip(b"\0").split(b"\0")) if raw else iter(())
    records, issues = [], []
    hashes = {}

    def object_hash(oid: bytes, mode: bytes) -> str | None:
        if mode == b"000000":
            return None
        if mode not in {b"100644", b"100755"}:
            raise ValueError("nonregular Git mode")
        if oid not in hashes:
            hashes[oid] = hashlib.sha256(_blob(project, oid.decode("ascii"))).hexdigest()
        return hashes[oid]

    for field in fields:
        old_mode, new_mode, old_oid, new_oid, kind = field.removeprefix(b":").split()
        source = os.fsdecode(next(fields))
        prefix = chr(kind[0])
        path = os.fsdecode(next(fields)) if prefix in {"R", "C"} else source
        if not visible_path(path) or not visible_path(source):
            continue
        change_kind = {"A": "added", "D": "deleted", "R": "renamed", "C": "copied",
                       "M": "modified", "T": "type_changed"}.get(prefix, "unverified")
        before = after = None
        try:
            before = object_hash(old_oid, old_mode)
            after = object_hash(new_oid, new_mode) if staged else _work_hash(project, path)
        except (OSError, ValueError):
            change_kind = "unverified"
            issues.append(f"{origin} content could not be verified for {path}")
        records.append(Change(path, change_kind, before, after, source if source != path else None, origin))
    if not staged:
        untracked = _git(project, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
        for path in sorted(os.fsdecode(value) for value in untracked if value):
            if visible_path(path):
                try:
                    if (after := _work_hash(project, path)) is not None:
                        records.append(Change(path, "added", None, after, origin="untracked"))
                except (OSError, ValueError):
                    records.append(Change(path, "unverified", None, None, origin="untracked"))
                    issues.append(f"untracked content could not be verified for {path}")
    return records, issues


def _renames(records: list[Change], origins: set[str]) -> list[Change]:
    """Match a working-tree delete to an untracked exact-content add when unique."""
    matches = {}
    for change in records:
        if change.origin in origins and change.kind in {"deleted", "added"}:
            fingerprint = change.before_hash if change.kind == "deleted" else change.after_hash
            if fingerprint is not None:
                matches.setdefault(fingerprint, {"deleted": [], "added": []})[change.kind].append(change)
    absorbed, renamed = set(), []
    for pair in matches.values():
        if len(pair["deleted"]) == len(pair["added"]) == 1:
            old, new = pair["deleted"][0], pair["added"][0]
            absorbed.update((old, new))
            renamed.append(Change(new.path, "renamed", old.before_hash, new.after_hash, old.path, old.origin))
    return [change for change in records if change not in absorbed] + renamed


def _snapshot_delta(project: Path, baseline: dict[str, str]) -> list[Change]:
    if any(not visible_path(path) or not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha)
           for path, sha in baseline.items()):
        raise ValueError("invalid workspace fingerprint baseline")
    current = snapshot(project)
    records = []
    for path in sorted(baseline.keys() | current.keys()):
        before = baseline.get(path)
        after = current.get(path)
        if before != after:
            records.append(Change(path, "added" if before is None else "deleted" if after is None else "modified",
                                  before, after, origin="snapshot"))
    return _renames(records, {"snapshot"})


def detect_changes(project: Path, *, staged: bool = False, baseline: dict[str, str] | None = None) -> ChangeSet:
    """Compare HEAD, Git index and worktree or compare a non-Git fingerprint baseline."""
    root = Path(project).resolve(strict=True)
    issues = []
    if baseline is not None:
        if staged:
            raise ValueError("an explicit workspace snapshot cannot select the Git index")
        source = "snapshot"
        records = _snapshot_delta(root, baseline)
    elif _git_project(root):
        source = "git-index" if staged else "git-worktree"
        records, issues = _git_delta(root, staged=True)
        if not staged:
            dirty, dirty_issues = _git_delta(root, staged=False)
            records.extend(_renames(dirty, {"unstaged", "untracked"}))
            issues.extend(dirty_issues)
    elif staged:
        raise ValueError("staged validation requires a Git worktree")
    else:
        source = "snapshot"
        records = _snapshot_delta(root, {})
    # A stable index-to-worktree order is useful when the same path has two observations.
    origin_order = {"staged": 0, "unstaged": 1, "untracked": 2, "snapshot": 0}
    result = tuple(sorted(records, key=lambda row: (row.path, origin_order[row.origin], row.kind)))
    return ChangeSet(project_identity(root), result, source, digest([(row.path, row.kind, row.before_hash,
                     row.after_hash, row.old_path, row.origin) for row in result]), tuple(sorted(issues)))


def affected_modules(project: Path, paths, *, staged=False) -> dict[str, str]:
    """Resolve the nearest visible Odoo manifest for each changed path."""
    root = Path(project).resolve(strict=True)
    modules, inspected = {}, {}
    git_project = None
    for name in paths:
        if not visible_path(name):
            continue
        for parent in PurePosixPath(name).parents:
            manifest = (parent / "__manifest__.py").as_posix()
            slug = parent.name or root.name
            if inspected.get(manifest) is False:
                continue
            if manifest not in inspected:
                try:
                    read_content(root, manifest, staged=staged)
                    inspected[manifest] = True
                except (FileNotFoundError, NotADirectoryError):
                    if git_project is None:
                        git_project = _git_project(root)
                    old = (_git(root, "rev-parse", "--verify", "--end-of-options", f"HEAD:./{manifest}", check=False)
                           if git_project else None)
                    inspected[manifest] = bool(old and GIT_OBJECT.fullmatch(old.decode("ascii").strip()))
                except (OSError, ValueError):
                    inspected[manifest] = False
            if not inspected[manifest]:
                continue
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", slug):
                relative = parent.as_posix()
                if slug in modules and modules[slug] != relative:
                    raise ValueError("multiple changed addon paths use the same module name")
                modules[slug] = relative
            break
    return dict(sorted(modules.items()))


def impact(project: Path, changes: ChangeSet, *, config=None, version=None, edition=None) -> dict:
    """Extend the scoped changed modules with conservative Phase 3 relationships."""
    from .source_analysis import graph
    from .source_index import SourceIndexError, entities, status
    from .source_project import load_project

    root = Path(project).resolve(strict=True)
    if project_identity(root) != changes.project_id:
        raise ValueError("change set belongs to a different project")
    paths = {name for item in changes.records for name in (item.path, item.old_path) if name}
    modules = affected_modules(root, paths, staged=changes.source == "git-index")
    result = {"modules": modules, "models": [], "views": [], "tests": [], "dependents": [], "evidence": []}
    if not modules:
        return {**result, "status": "NOT_APPLICABLE"}
    try:
        if changes.source == "git-index":
            matched = _git(root, "diff", "--quiet", "--no-ext-diff", "--no-textconv", "--ignore-submodules=all",
                           "--", ".", check=False) is not None
            untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
            if not matched or any(visible_path(os.fsdecode(path)) for path in untracked):
                return {**result, "status": "UNVERIFIED", "reason": "source index can include worktree-only content"}
        spec = load_project(root, config=config, version=version, edition=edition)
        if status(spec)["state"] != "CURRENT":
            return {**result, "status": "UNVERIFIED", "reason": "authorized source index is missing or stale"}
        module_rows = [row for row in entities(spec, kinds="module")
                       if row.get("evidence", {}).get("freshness") == "CURRENT"]
        if not modules.keys() <= {row["module"] for row in module_rows}:
            return {**result, "status": "UNVERIFIED", "reason": "one or more affected addon manifests lack current evidence"}
        related = {node["name"] for name in modules for node in graph(
            module_rows, f"module:{name}", depth=2, direction="reverse")["nodes"]
            if node["kind"] == "module"}
        selected = [row for module in sorted(modules.keys() | related)
                    for row in entities(spec, module=module, kinds=("module", "model", "view", "test"))
                    if row.get("evidence", {}).get("freshness") == "CURRENT"]
    except (OSError, SourceIndexError, ValueError):
        return {**result, "status": "UNVERIFIED", "reason": "authorized source relationship evidence unavailable"}
    result["dependents"] = sorted(related - modules.keys())
    result["models"] = sorted({row["model"] for row in selected if row.get("model")})
    result["views"] = sorted({row.get("xml_id") or row["name"] for row in selected if row["kind"] == "view"})
    result["tests"] = sorted({row["name"] for row in selected if row["kind"] == "test"})
    result["evidence"] = [row["evidence"] for row in selected if row["kind"] in {"module", "test"}]
    return {**result, "status": "VERIFIED_STATIC"}
