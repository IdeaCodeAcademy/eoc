"""Bounded snapshots of the files and source evidence used by quality gates."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path, PurePosixPath

from .change_detection import (
    ChangeSet,
    _git,
    affected_modules,
    detect_changes,
    project_identity,
    read_content,
    visible_path,
)
from .source_index import SourceIndexError
from .source_index import status as source_status
from .source_parsers import PARSER_VERSION, parse_source
from .source_project import load_project
from .source_python import parse_manifest
from .versions import facts, profile
from .workflow_store import digest

EXCLUDED = {"__pycache__", "node_modules", ".eoc", ".git", ".venv"}
SCANNED = {".py", ".xml", ".csv", ".js", ".mjs", ".ts", ".jsx", ".tsx"}
MODULE = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
REVISION = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
MAX_FILES = 20000
MAX_BYTES = 128 * 1024 * 1024


class ModuleScopeError(ValueError):
    """The requested scope cannot be bound to unique visible addon manifests."""


@dataclass
class Scope:
    project: Path
    project_id: str
    paths: tuple[str, ...]
    inventory: frozenset[str]
    modules: dict[str, str]
    available_modules: dict[str, str]
    data: dict[str, bytes]
    issues: list[tuple[str, str]]
    staged: bool
    version: str
    edition: str
    revision: str | None
    source: object | None
    source_state: dict
    fingerprint: str
    module_digests: dict[str, str]
    dependencies: dict[str, list[str]]
    change_set: ChangeSet | None
    evidence: dict = field(default_factory=dict)
    _parsed: dict = field(default_factory=dict)

    def module_for(self, path):
        candidates = [(name, root) for name, root in self.modules.items()
                      if root == "." or path.startswith(root + "/")]
        return max(candidates, key=lambda item: len(item[1]), default=("", "."))[0]

    def parse(self, path):
        if path not in self._parsed:
            self._parsed[path] = parse_source(path, self.data[path], self.module_for(path))
        return self._parsed[path]


def _inventory(project: Path, staged: bool):
    if staged:
        raw = _git(project, "ls-files", "--full-name", "-z", "--cached")
        current = Path(os.fsdecode(_git(project, "rev-parse", "--show-prefix").rstrip(b"\n"))).as_posix()
        prefix = "" if current == "." else current.rstrip("/") + "/"
        paths = [os.fsdecode(item).removeprefix(prefix) for item in raw.split(b"\0")
                 if item and os.fsdecode(item).startswith(prefix)]
        for rel in paths:
            if visible_path(rel) and not rel.endswith(".pyc"):
                yield rel
        return
    for directory, children, files in os.walk(project, followlinks=False):
        folder = Path(directory)
        children[:] = sorted(name for name in children if name not in EXCLUDED and not (folder / name).is_symlink())
        for name in sorted(files):
            rel = (folder / name).relative_to(project).as_posix()
            if visible_path(rel) and not rel.endswith(".pyc"):
                yield rel


def _modules(project, inventory):
    available = {}
    for path in sorted(inventory):
        entry = PurePosixPath(path)
        if entry.name != "__manifest__.py":
            continue
        root = entry.parent.as_posix()
        name = entry.parent.name or project.name
        if not MODULE.fullmatch(name):
            continue
        if name in available and available[name] != root:
            available[name] = None
        else:
            available[name] = root
    return available


def in_module(path, module_root):
    return module_root == "." or path.startswith(module_root + "/")


def _source(project, config, version, edition):
    try:
        spec = load_project(project, config=config, version=version, edition=edition)
        try:
            result = source_status(spec)
        except (OSError, SourceIndexError, ValueError):
            result = {"state": "UNAVAILABLE"}
        return spec, result
    except (OSError, ValueError):
        if config is not None:
            raise
        return None, {"state": "UNAVAILABLE"}


def prepare_scope(project: Path, *, changes=None, changed=False, staged=False, module=None, version=None,
                  edition=None, revision=None, source_config=None, addons_only=False) -> Scope:
    project = Path(project).resolve(strict=True)
    if not project.is_dir():
        raise ValueError("quality project must be a directory")
    if revision is not None and not REVISION.fullmatch(revision):
        raise ValueError("quality source revision must be a full hexadecimal Git revision")
    if version is not None and not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}", version):
        raise ValueError("quality version must be an exact Odoo major.minor series")
    if edition is not None and edition not in {"community", "enterprise"}:
        raise ValueError("quality edition must be community or enterprise")
    identity = project_identity(project)
    if changes is None and (changed or staged) and module is None:
        changes = detect_changes(project, staged=staged)
    change_set = changes if isinstance(changes, ChangeSet) else None
    if change_set is not None:
        if change_set.project_id != identity:
            raise ValueError("quality change set belongs to a different project")
        staged = staged or change_set.source == "git-index"
        changes = change_set.records
    entries = None if changes is None else {name for item in changes
                                           for name in ((item,) if isinstance(item, str) else (item.path, item.old_path))
                                           if name is not None}
    if entries is not None and not all(visible_path(path) for path in entries):
        raise ValueError("quality scope contains a private or invalid project path")
    inventory = set()
    for name in _inventory(project, staged):
        inventory.add(name)
        if len(inventory) > MAX_FILES:
            raise ValueError("quality workspace inventory exceeds its file limit")
    available = _modules(project, inventory)
    if module is not None:
        if not MODULE.fullmatch(module) or available.get(module) is None:
            raise ModuleScopeError("selected module must have one visible __manifest__.py in the project")
        modules = {module: available[module]}
    elif entries is None:
        if any(root is None for root in available.values()):
            raise ModuleScopeError("quality workspace contains duplicate technical addon names")
        modules = dict(available)
    else:
        modules = affected_modules(project, entries, staged=staged)
    selected = set(inventory) if entries is None and module is None else set(entries or ())
    if module is not None:
        selected = {path for path in inventory if in_module(path, modules[module])}
    # Changed-file syntax uses selected paths. Related addon declarations support linking and provenance.
    supporting = {path for path in inventory if any(in_module(path, root) for root in modules.values())}
    if addons_only:
        selected &= supporting
    data, issues, size = {}, [], 0
    if change_set is not None:
        issues.extend((".", issue) for issue in change_set.issues)
    for path in sorted((selected & inventory) | supporting):
        wants_bytes = path in supporting or PurePosixPath(path).suffix.lower() in SCANNED
        if not wants_bytes:
            continue
        try:
            raw = read_content(project, path, staged=staged)
        except (OSError, ValueError):
            issues.append((path, "selected file could not be read as safe regular content"))
            continue
        size += len(raw)
        if size > MAX_BYTES:
            raise ValueError("quality scope exceeds its 128 MiB content limit")
        data[path] = raw
    dependencies, pending = {}, set(modules)
    while pending:
        if len(dependencies) >= 300:
            raise ValueError("quality dependency scope exceeds its module limit")
        name = min(pending)
        pending.remove(name)
        dep_path = (PurePosixPath(modules.get(name) or available[name]) / "__manifest__.py").as_posix()
        if dep_path not in data and dep_path in inventory:
            try:
                raw = read_content(project, dep_path, staged=staged)
            except (ValueError, OSError):
                issues.append((dep_path, "local dependency manifest could not be read safely"))
            else:
                size += len(raw)
                if size > MAX_BYTES:
                    raise ValueError("quality scope exceeds its 128 MiB content limit")
                data[dep_path] = raw
        rows, _ = parse_manifest(data[dep_path], name) if dep_path in data else ([], [])
        dependencies[name] = list(rows[0].get("depends", [])) if rows else []
        if not rows and name not in modules:
            issues.append((dep_path, "local dependency manifest does not resolve to a declaration"))
        pending.update(dep for dep in dependencies[name] if available.get(dep) is not None and dep not in dependencies)
    hashes = {path: sha256(raw).hexdigest() for path, raw in data.items()}
    module_digests = {}
    for name, root in modules.items():
        if any(path == "." or in_module(path, root) for path, _ in issues):
            continue
        lines = [f"{hashes[path]}  {PurePosixPath(path).relative_to(root).as_posix()}\n"
                 for path in sorted(supporting) if in_module(path, root)]
        module_digests[name] = sha256("".join(lines).encode()).hexdigest()
    spec, state = _source(project, source_config, version, edition)
    target = spec.report["target"] if spec is not None else {}
    targeted = bool(version or revision or target.get("confidence") == "source-match")
    version = version or target.get("version") or "20.0"
    edition = edition or target.get("edition") or "community"
    eligible = {item.get("revision") for item in (spec.report["sources"] if spec is not None else [])
                if item.get("origin") == "community" and item.get("version") == version and item.get("dirty") is False}
    observed = next(iter(eligible)) if len(eligible) == 1 else None
    revision = revision or observed
    # Keep the comparison sample separate from both a requested pin and the checkout.
    report = spec.report if spec is not None else {}
    cores = [row for row in report.get("sources", []) if row.get("origin") == "community"]
    conflict = bool(report.get("conflicts") or len(eligible) > 1 or observed and revision != observed)
    unclean = any(row.get("dirty") is True or row.get("revision") and row.get("dirty") is None for row in cores)
    observations = facts(version, edition, revision=revision) if targeted and spec and not (conflict or unclean) else []
    evidence = {fact["subject"]: fact for fact in observations if fact["status"] == "STATIC_VERIFIED"}
    state = {**state, "observed_revision": observed, "conflict": conflict, "unclean": unclean,
             "target_status": profile(version, edition)["status"] if targeted else "NOT_VERIFIED",
             "evidence_revision": observations[0]["revision"] if evidence else None}
    roots = [(str(s.path), s.name, s.type, s.branch, s.revision, s.dirty) for s in spec.sources] if spec else []
    fingerprint = digest([PARSER_VERSION, identity, sorted(selected), hashes, issues, modules, available,
                          version, edition, revision, staged, state.get("state"), observed, roots,
                          report.get("git"), report.get("conflicts"), state["evidence_revision"]])
    return Scope(project, identity, tuple(sorted(selected)), frozenset(inventory), modules, available, data,
                 issues, staged, version, edition, revision, spec, state, fingerprint, module_digests,
                 dependencies, change_set, evidence)
