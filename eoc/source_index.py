"""Private, incremental SQLite snapshot of authorized Odoo source declarations."""

import errno
import hashlib
import json
import os
import re
import sqlite3
import stat
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .knowledge_index import _encoded, _normalize, _supports_fts5, _words
from .platform_support import (
    NOFOLLOW,
    NONBLOCK,
    WINDOWS,
    open_read,
    private,
    redirected,
    windows_parts_ok,
)
from .source_parsers import PARSER_VERSION, parse_source

INDEX_PATH = Path(".eoc/source.sqlite3")
_APPLICATION_ID = 0x454F4353  # EOCS
_SCHEMA_VERSION = 1
_MANIFEST = "__manifest__.py"
_FILE_TYPES = frozenset({".py", ".xml", ".csv", ".js", ".mjs", ".ts", ".jsx", ".tsx"})
_EXCLUDED = frozenset({"node_modules", "__pycache__", "venv"})
_MAX_PARSE_BYTES = 8 * 1024 * 1024
_READ_CHUNK = 128 * 1024
_STOP_WORDS = frozenset(["a", "an", "and", "as", "at", "based", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"])
_SCHEMA = (
    "CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE sources (name TEXT PRIMARY KEY, origin TEXT NOT NULL, ordinal INTEGER NOT NULL,
                             revision TEXT, branch TEXT, dirty INTEGER)""",
    """CREATE TABLE files (source TEXT NOT NULL REFERENCES sources(name), path TEXT NOT NULL,
                           module TEXT NOT NULL, module_path TEXT NOT NULL, precedence INTEGER NOT NULL,
                           stamp TEXT NOT NULL, fingerprint TEXT, diagnostics TEXT NOT NULL,
                           PRIMARY KEY (source, path))""",
    """CREATE TABLE entities (id TEXT NOT NULL UNIQUE, source TEXT NOT NULL, path TEXT NOT NULL,
                              module TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
                              folded_name TEXT NOT NULL, model TEXT, payload TEXT NOT NULL, terms TEXT NOT NULL,
                              FOREIGN KEY (source, path) REFERENCES files(source, path) ON DELETE CASCADE)""",
    "CREATE INDEX entities_file ON entities(source, path)",
    "CREATE INDEX entities_kind_name ON entities(kind, folded_name)",
    "CREATE INDEX entities_name ON entities(folded_name)",
    "CREATE INDEX entities_model ON entities(model, kind)",
    "CREATE INDEX entities_module ON entities(module, kind)",
    "CREATE TABLE diagnostics (ordinal INTEGER PRIMARY KEY, payload TEXT NOT NULL)",
)


class SourceIndexError(RuntimeError):
    """A source snapshot cannot be read or updated safely."""


@dataclass(frozen=True)
class FileSpec:
    path: str
    module: str
    module_path: str
    precedence: int
    stamp: str


def _canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(value) -> str:
    return hashlib.sha256(_canonical_json(value).encode()).hexdigest()


def _workspace(project) -> str:
    return _digest(str(project.root.resolve()))


def _scope(project) -> str:
    return _digest((project.identity, project.version, project.edition, project.include_tests, [
        (source.name, source.type, str(source.path), [str(path) for path in source.addons])
        for source in project.sources
    ]))


def index_relative(version, edition):
    from .rules import EDITIONS, valid_series

    if not valid_series(version) or edition not in EDITIONS or len(version) > 32:
        raise SourceIndexError("Invalid target scope.")
    if (version, edition) == ("20.0", "community"):
        return INDEX_PATH
    return INDEX_PATH.with_name(f"source-{version}-{edition}.sqlite3")


def _index_path(project, *, create: bool) -> Path | None:
    root = project.root.resolve(strict=True)
    directory = root / INDEX_PATH.parent
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    try:
        directory_info = directory.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(directory_info.st_mode) or (WINDOWS and not private(directory, directory_info)):
        raise SourceIndexError(f"unsafe source index directory: {INDEX_PATH.parent}")
    path = root / index_relative(project.version, project.edition)
    for candidate in (path, *(path.with_name(path.name + suffix) for suffix in ("-journal", "-wal", "-shm"))):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not private(candidate, info, check_owner=False):
            raise SourceIndexError(f"unsafe source index file: {candidate.relative_to(root)}")
    if not create:
        return path if path.is_file() and path.stat().st_size else None
    descriptor = os.open(path, os.O_RDONLY | os.O_CREAT | NOFOLLOW | NONBLOCK, 0o600)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not private(path, info, check_owner=False):
            raise SourceIndexError("the source index must be a private regular file (mode 0600)")
    finally:
        os.close(descriptor)
    return path


@contextmanager
def _connect(path: Path, *, writable: bool = False):
    sqlite_mode = "rw" if writable else "ro"
    with closing(sqlite3.connect(f"{path.as_uri()}?mode={sqlite_mode}", uri=True, timeout=15)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA trusted_schema = OFF")
        connection.execute("PRAGMA foreign_keys = ON")
        if not writable:
            connection.execute("BEGIN")
        yield connection


def _settings(connection, project, *, create: bool = False) -> dict[str, str]:
    application_id, = connection.execute("PRAGMA application_id").fetchone()
    version, = connection.execute("PRAGMA user_version").fetchone()
    if application_id == _APPLICATION_ID and version == _SCHEMA_VERSION:
        values = dict(connection.execute("SELECT key, value FROM settings"))
        if values.get("workspace") != _workspace(project):
            raise SourceIndexError("the source index belongs to another project checkout")
        return values
    if not create or application_id or version or connection.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        raise SourceIndexError("unknown source index format; move the cache aside before rebuilding")
    connection.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
    connection.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
    for statement in _SCHEMA:
        connection.execute(statement)
    return {}


def _directory_entries(path: Path):
    with os.scandir(path) as entries:
        return sorted((item for item in entries if not WINDOWS or not redirected(Path(item.path))),
                      key=lambda entry: entry.name)


def _regular_file(path: Path) -> bool:
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except FileNotFoundError:
        return False


def _child_dirs(path: Path):
    return [Path(entry.path) for entry in _directory_entries(path)
            if not entry.name.startswith(".") and entry.is_dir(follow_symlinks=False)]


def _module_dirs(source):
    seen = set()
    for addons in source.addons:
        if not addons.is_relative_to(source.path) or addons.resolve(strict=True) != addons:
            raise SourceIndexError(f"source {source.name} has an unsafe addons path")
        if not addons.is_dir():
            raise SourceIndexError(f"source {source.name} addons path is unavailable")
        candidates = [addons] if _regular_file(addons / _MANIFEST) else _child_dirs(addons)
        for candidate in candidates:
            if _regular_file(candidate / _MANIFEST):
                paths = [candidate]
            elif source.type == "oca":
                paths = [path for path in _child_dirs(candidate) if _regular_file(path / _MANIFEST)]
            else:
                paths = []
            for path in paths:
                if path not in seen:
                    seen.add(path)
                    yield path


def _stamp(info: os.stat_result) -> str:
    return ":".join(map(str, (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)))


def _module_files(source, directory: Path, precedence: int, *, include_tests: bool):
    pending = [directory]
    module_path = directory.relative_to(source.path).as_posix()
    while pending:
        current = pending.pop()
        if current != directory and _regular_file(current / _MANIFEST):
            continue
        for entry in _directory_entries(current):
            if entry.name.startswith(".") or entry.name in _EXCLUDED:
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name != "tests" or include_tests:
                    pending.append(Path(entry.path))
            elif entry.is_file(follow_symlinks=False) and Path(entry.name).suffix.lower() in _FILE_TYPES:
                path = Path(entry.path).relative_to(source.path).as_posix()
                yield FileSpec(path, directory.name, module_path, precedence, _stamp(entry.stat(follow_symlinks=False)))


def _inventory(project):
    for source in project.sources:
        try:
            if not stat.S_ISDIR(source.path.lstat().st_mode) or source.path.resolve(strict=True) != source.path:
                raise SourceIndexError(f"source {source.name} root is unsafe or unavailable")
            files = {}
            for ordinal, directory in enumerate(_module_dirs(source)):
                for spec in _module_files(source, directory, ordinal, include_tests=project.include_tests):
                    files.setdefault(spec.path, spec)
            yield source, files
        except OSError as error:
            raise SourceIndexError(f"cannot enumerate authorized source {source.name}: {_io_reason(error)}") from error


def _io_reason(error: OSError) -> str:
    return errno.errorcode.get(error.errno, "I/O error")


@contextmanager
def _open_source_file(root: Path, relative: str):
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise OSError(errno.EINVAL, "invalid relative source path")
    if WINDOWS:
        if not windows_parts_ok(path.parts):
            raise OSError(errno.EINVAL, "unsafe Windows source path")
        with os.fdopen(open_read(root / path), "rb") as stream:
            yield stream, os.fstat(stream.fileno())
        return
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(root, flags)
    try:
        for part in path.parts[:-1]:
            next_descriptor = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_descriptor
        file_descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=descriptor)
        with os.fdopen(file_descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise OSError(errno.EINVAL, "source is not a regular file")
            yield stream, info
    finally:
        os.close(descriptor)


def _fingerprint(root: Path, path: str) -> tuple[str, str, bytes | None]:
    digest = hashlib.sha256()
    data = bytearray()
    size = 0
    with _open_source_file(root, path) as (stream, before):
        for chunk in iter(lambda: stream.read(_READ_CHUNK), b""):
            digest.update(chunk)
            size += len(chunk)
            if size <= _MAX_PARSE_BYTES:
                data.extend(chunk)
        stamp = _stamp(os.fstat(stream.fileno()))
        if stamp != _stamp(before):
            raise OSError(errno.EAGAIN, "source changed while reading")
    return digest.hexdigest(), stamp, bytes(data) if size <= _MAX_PARSE_BYTES else None


def _source_state(source, ordinal: int) -> tuple:
    return source.name, source.type, ordinal, source.revision, source.branch, source.dirty


def _public_source(row) -> dict:
    dirty = None if row["dirty"] is None else bool(row["dirty"])
    return {"name": row["name"], "origin": row["origin"], "revision": row["revision"],
            "branch": row["branch"], "dirty": dirty}


def _entity_terms(row: dict, spec: FileSpec) -> str:
    values = [spec.module, row["kind"], row["name"]]
    for key in ("model", "xml_id", "field_type", "view_type", "display_name", "summary", "asset_path",
                "bundle", "component", "template", "technical_name"):
        value = row.get(key)
        if isinstance(value, str):
            values.append(value)
    text = " ".join(values)
    expanded = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text.replace("_", " "))
    return " " + " ".join(map(_encoded, sorted(_words(f"{text} {expanded}")))) + " "


def _remove_file(connection, source: str, path: str, *, update_fts: bool) -> None:
    if update_fts:
        connection.execute(
            "DELETE FROM source_fts WHERE rowid IN (SELECT rowid FROM entities WHERE source=? AND path=?)",
            (source, path),
        )
    connection.execute("DELETE FROM files WHERE source=? AND path=?", (source, path))


def _insert_file(connection, source, spec: FileSpec, stamp: str, fingerprint: str | None,
                 rows: list[dict], issues: list[dict], *, update_fts: bool) -> None:
    connection.execute("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (source.name, spec.path, spec.module, spec.module_path, spec.precedence,
                        stamp, fingerprint, _canonical_json(issues)))
    values = []
    for ordinal, row in enumerate(rows):
        name = row["name"]
        key = row["kind"]
        entity_id = "SRC-" + _digest((source.name, spec.path, key, name, row.get("line_start"), ordinal))
        values.append((entity_id, source.name, spec.path, spec.module, key, name, _normalize(name),
                       row.get("model"), _canonical_json(row), _entity_terms(row, spec)))
    connection.executemany("INSERT INTO entities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", values)
    if update_fts:
        connection.execute("INSERT INTO source_fts(rowid, terms) SELECT rowid, terms FROM entities WHERE source=? AND path=?",
                           (source.name, spec.path))


def _issue(code: str, message: str, **details) -> dict:
    return {"code": code, "message": message, **details}


def _ingest(connection, source, files: dict[str, FileSpec], counters: Counter, *, reset: bool, update_fts: bool) -> None:
    stored = {row["path"]: row for row in connection.execute("SELECT * FROM files WHERE source=?", (source.name,))}
    for removed in sorted(stored.keys() - files.keys()):
        _remove_file(connection, source.name, removed, update_fts=update_fts)
        counters["deleted"] += 1
    for path, spec in sorted(files.items()):
        old = stored.get(path)
        rows, issues = [], []
        fingerprint, stamp, data = None, spec.stamp, None
        try:
            fingerprint, stamp, data = _fingerprint(source.path, path)
        except OSError as error:
            issues.append(_issue("unreadable_source", f"could not read source file ({_io_reason(error)})"))
        if (old is not None and not reset and fingerprint is not None and fingerprint == old["fingerprint"]
                and spec.module == old["module"] and spec.module_path == old["module_path"]):
            if stamp != old["stamp"] or spec.precedence != old["precedence"]:
                connection.execute("UPDATE files SET stamp=?, precedence=? WHERE source=? AND path=?",
                                   (stamp, spec.precedence, source.name, path))
            counters["unchanged"] += 1
            continue
        if data is not None:
            rows, issues = parse_source(path, data, spec.module)
            counters["parsed"] += 1
        elif fingerprint is not None:
            issues.append(_issue("source_size_limit", "source was fingerprinted but exceeds the static parser size limit"))
        if PurePosixPath(path).name == _MANIFEST and not any(record["kind"] == "module" for record in rows):
            rows.append({"kind": "module", "name": spec.module, "manifest_valid": False,
                         "installable": None, "parser": "inventory", "confidence": "unresolved"})
            issues.append(_issue("invalid_manifest", "no resolved manifest declaration was parsed"))
        if old is not None:
            _remove_file(connection, source.name, path, update_fts=update_fts)
        counters["updated" if old is not None else "inserted"] += 1
        _insert_file(connection, source, spec, stamp, fingerprint, rows, issues, update_fts=update_fts)


def _string_items(value) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, (list, tuple)) else []


def _cycle_paths(graph: dict[str, list[str]]) -> list[list[str]]:
    complete = set()
    cycles = []
    for start in sorted(graph):
        if start in complete:
            continue
        active = {start: 0}
        stack = [(start, iter(graph[start]))]
        while stack:
            node, edges = stack[-1]
            neighbor = next(edges, None)
            if neighbor is None:
                complete.add(node)
                active.pop(node)
                stack.pop()
            elif neighbor in active:
                cycles.append([member for member, _ in stack[active[neighbor]:]] + [neighbor])
            elif neighbor in graph and neighbor not in complete:
                active[neighbor] = len(stack)
                stack.append((neighbor, iter(graph[neighbor])))
    return cycles


def _declared_files(manifest: dict):
    for category in ("data", "demo"):
        for filename in _string_items(manifest.get(category)):
            yield category, filename
    assets = manifest.get("assets")
    if not isinstance(assets, dict):
        return
    name_prefix = manifest["name"] + "/"
    for declarations in assets.values():
        for asset in _string_items(declarations):
            if asset.startswith(name_prefix) and not any(char in asset for char in "*?[]"):
                yield "assets", asset[len(name_prefix):]


def _declared_file_issues(source, module_path: str, manifest: dict, evidence: dict):
    for key, filename in _declared_files(manifest):
        path = PurePosixPath(filename)
        if path.is_absolute() or ".." in path.parts or not path.parts or "\\" in filename:
            yield _issue("invalid_declared_path", f"unsafe relative path in manifest {key}", **evidence)
            continue
        try:
            with _open_source_file(source.path, (PurePosixPath(module_path) / path).as_posix()):
                pass
        except OSError as error:
            code = "missing_declared_file" if error.errno == errno.ENOENT else "unavailable_declared_file"
            yield _issue(code, f"manifest {key} file cannot be established", declared_path=filename, **evidence)


def _module_issues(connection, project) -> list[dict]:
    modules = defaultdict(list)
    rows = connection.execute("""SELECT e.id, e.name, e.source, e.path, e.payload, f.module_path, f.precedence, s.ordinal
                                 FROM entities e JOIN sources s ON s.name=e.source
                                 JOIN files f ON f.source=e.source AND f.path=e.path
                                 WHERE e.kind='module' ORDER BY s.ordinal, f.precedence, e.path""")
    for row in rows:
        modules[row["name"]].append(row)
    sources = {source.name: source for source in project.sources}
    diagnostics, dependencies = [], {}
    for name, candidates in sorted(modules.items()):
        winner = candidates[0]
        dependency_list = _string_items(json.loads(winner["payload"]).get("depends"))
        dependencies[name] = sorted(set(dependency_list))
        for index, row in enumerate(candidates):
            manifest = json.loads(row["payload"])
            evidence = {"source": row["source"], "path": row["path"], "module": name}
            unresolved = manifest.get("unresolved", {})
            if manifest.get("manifest_valid") is False and manifest.get("parser") == "inventory":
                valid = False
            elif any(key in unresolved for key in ("name", "dictionary_keys", "module_body")):
                valid = None
            else:
                valid = bool(manifest.get("display_name"))
                if not valid:
                    diagnostics.append(_issue("invalid_manifest", "manifest has no static required display name", **evidence))
            if not valid or "installable" in unresolved:
                installable = None
            else:
                default = True if (sources[row["source"]].version or project.version) == "20.0" else None
                installable = manifest.get("installable", default)
            manifest.update({
                "available": True, "installable": installable, "installed": None, "installed_status": "UNKNOWN",
                "manifest_valid": valid, "installability": {True: "DECLARED_INSTALLABLE", False: "DISABLED",
                                                               None: "UNKNOWN"}[installable],
                "shadowed": index > 0, "duplicate": len(candidates) > 1,
                "precedence": [row["ordinal"], row["precedence"]],
            })
            payload = _canonical_json(manifest)
            if payload != row["payload"]:
                connection.execute("UPDATE entities SET payload=? WHERE id=?", (payload, row["id"]))
            if index:
                diagnostics.append(_issue("shadowed_module", "another module with this name precedes this declaration",
                                          effective_source=winner["source"], effective_path=winner["path"], **evidence))
            diagnostics.extend(_declared_file_issues(sources[row["source"]], row["module_path"], manifest, evidence))
            for dependency in sorted(set(_string_items(manifest.get("depends"))) - modules.keys()):
                diagnostics.append(_issue("missing_dependency", "dependency does not resolve within the authorized inventory",
                                          dependency=dependency, **evidence))
    for cycle in _cycle_paths(dependencies):
        first = modules[cycle[0]][0]
        diagnostics.append(_issue("dependency_cycle", "manifest dependencies contain a cycle", cycle=cycle,
                                  source=first["source"], path=first["path"], module=first["name"]))
    return diagnostics


def _write_diagnostics(connection, project) -> None:
    diagnostics = _module_issues(connection, project)
    files = connection.execute("SELECT source, path, module, diagnostics FROM files ORDER BY source, path")
    for row in files:
        evidence = {"source": row["source"], "path": row["path"], "module": row["module"]}
        diagnostics.extend({**issue, **evidence} for issue in json.loads(row["diagnostics"]))
    connection.execute("DELETE FROM diagnostics")
    connection.executemany("INSERT INTO diagnostics(payload) VALUES (?)",
                           ((_canonical_json(issue),) for issue in diagnostics))


def _report(connection, path: Path | None, *, state: str, stale_reasons: list[str], scope_changed: bool = False) -> dict:
    counts, sources, diagnostics = {}, [], []
    if connection is not None:
        row_counts = dict(connection.execute("SELECT kind, count(*) FROM entities GROUP BY kind ORDER BY kind"))
        diagnostics = [json.loads(row[0]) for row in connection.execute("SELECT payload FROM diagnostics ORDER BY ordinal")]
        sources = [_public_source(row) for row in connection.execute("SELECT * FROM sources ORDER BY ordinal")]
        counts = {"files": connection.execute("SELECT count(*) FROM files").fetchone()[0],
                  "sources": len(sources), "modules": row_counts.get("module", 0),
                  "entities": sum(row_counts.values()), "by_kind": row_counts, "diagnostics": len(diagnostics)}
    relative = INDEX_PATH.parent / path.name if path else INDEX_PATH
    return {"state": state, "path": relative.as_posix(), "bytes": path.stat().st_size if path is not None else 0,
            "counts": counts, "sources": sources, "diagnostics": diagnostics, "stale_reasons": stale_reasons,
            "scope_changed": scope_changed, "runtime": "UNKNOWN"}


def scan(project, *, rebuild: bool = False) -> dict:
    """Synchronize the snapshot in one transaction and parse only new or changed bytes."""
    if project.report.get("conflicts"):
        raise SourceIndexError("Resolve the conflicting Odoo evidence before indexing.")
    path = _index_path(project, create=True)
    counters = Counter({key: 0 for key in ("inserted", "updated", "deleted", "unchanged", "parsed")})
    try:
        with _connect(path, writable=True) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            old = _settings(connection, project, create=True)
            scope = _scope(project)
            new_scope = old.get("scope") != scope
            parser_changed = old.get("parser_version") != str(PARSER_VERSION)
            use_fts = _supports_fts5(connection)
            updating_fts = use_fts and old.get("fts_ready") == "1" and not new_scope
            if new_scope:
                counters["deleted"] += connection.execute("SELECT count(*) FROM files").fetchone()[0]
                connection.execute("DELETE FROM files")
                connection.execute("DELETE FROM sources")
            for ordinal, (source, files) in enumerate(_inventory(project)):
                connection.execute("""INSERT INTO sources VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(name) DO UPDATE SET origin=excluded.origin, ordinal=excluded.ordinal,
                    revision=excluded.revision, branch=excluded.branch, dirty=excluded.dirty""",
                                   _source_state(source, ordinal))
                _ingest(connection, source, files, counters, reset=rebuild or parser_changed, update_fts=updating_fts)
            _write_diagnostics(connection, project)
            if use_fts and not updating_fts:
                connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS source_fts USING fts5(terms)")
                connection.execute("DELETE FROM source_fts")
                connection.execute("INSERT INTO source_fts(rowid, terms) SELECT rowid, terms FROM entities")
            connection.executemany("INSERT OR REPLACE INTO settings VALUES (?, ?)", (
                ("workspace", _workspace(project)), ("scope", scope), ("parser_version", str(PARSER_VERSION)),
                ("fts_ready", "1" if use_fts else "0"),
            ))
            if connection.execute("PRAGMA foreign_key_check").fetchone():
                raise SourceIndexError("source index relationship integrity check failed")
            result = _report(connection, path, state="CURRENT", stale_reasons=[])
            result.update(counters, rebuilt=rebuild, parser_changed=bool(old) and parser_changed,
                          backend="fts5" if use_fts else "sqlite")
        result["bytes"] = path.stat().st_size
        return result
    except sqlite3.DatabaseError as error:
        raise SourceIndexError("cannot update source index; check the private cache or rebuild it") from error


def _modified_sources(connection, project) -> set[str]:
    observed = {source.name: _source_state(source, ordinal) for ordinal, source in enumerate(project.sources)}
    return {row["name"] for row in connection.execute("SELECT * FROM sources")
            if tuple(row) != observed.get(row["name"])}


def status(project) -> dict:
    """Check the recorded configuration, Git observations and current file inventory."""
    path = _index_path(project, create=False)
    if path is None:
        return {**_report(None, None, state="MISSING", stale_reasons=["source scan has not run"]),
                "path": index_relative(project.version, project.edition).as_posix()}
    try:
        with _connect(path) as connection:
            settings = _settings(connection, project)
            if settings.get("scope") != _scope(project):
                return _report(None, path, state="STALE", stale_reasons=["authorized source scope changed"], scope_changed=True)
            if connection.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
                raise SourceIndexError("source index integrity check failed")
            stale = ["parser version changed"] if settings.get("parser_version") != str(PARSER_VERSION) else []
            stale.extend(f"source {name}: revision, branch, or working tree observation changed"
                         for name in sorted(_modified_sources(connection, project)))
            for source, current in _inventory(project):
                saved = dict(connection.execute("SELECT path, stamp FROM files WHERE source=?", (source.name,)))
                added, deleted = current.keys() - saved.keys(), saved.keys() - current.keys()
                changed = sum(saved[key] != current[key].stamp for key in current.keys() & saved.keys())
                if added or deleted or changed:
                    stale.append(f"source {source.name}: {len(added)} added, {changed} changed, {len(deleted)} deleted files")
            return _report(connection, path, state="STALE" if stale else "CURRENT", stale_reasons=stale)
    except sqlite3.DatabaseError as error:
        raise SourceIndexError("cannot read source index integrity; recover the private cache before retrying") from error


@contextmanager
def _snapshot(project):
    if project.report.get("conflicts"):
        raise SourceIndexError("Resolve the conflicting Odoo evidence before querying.")
    path = _index_path(project, create=False)
    if path is None:
        raise SourceIndexError("source index is missing; run source scan")
    try:
        with _connect(path) as connection:
            settings = _settings(connection, project)
            if settings.get("scope") != _scope(project):
                raise SourceIndexError("authorized source scope changed; run source scan before querying")
            yield connection, settings
    except sqlite3.DatabaseError as error:
        raise SourceIndexError("cannot query source index; recover the private cache before retrying") from error


_ENTITY_SELECT = """SELECT e.*, f.stamp, f.fingerprint, s.origin, s.revision, s.branch, s.dirty, s.ordinal, f.precedence
                    FROM entities e JOIN files f ON f.source=e.source AND f.path=e.path
                    JOIN sources s ON s.name=e.source"""
_ENTITY_ORDER = "ORDER BY s.ordinal, f.precedence, e.path, e.rowid"


def _entity_clauses(*, kinds=None, name=None, model=None, module=None, source=None) -> tuple[list[str], list]:
    clauses, values = [], []
    if kinds is not None:
        group = (kinds,) if isinstance(kinds, str) else tuple(kinds)
        clauses.append("e.kind IN (" + ",".join("?" for _ in group) + ")")
        values.extend(group)
    for column, value in (("folded_name", _normalize(name) if name is not None else None),
                          ("model", model), ("module", module), ("source", source)):
        if value is not None:
            clauses.append(f"e.{column}=?")
            values.append(value)
    return clauses, values


def _read_entities(connection, clauses: list[str], values: list, *, limit: int | None = None):
    sql = _ENTITY_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " " + _ENTITY_ORDER
    if limit is not None:
        sql += " LIMIT ?"
        values = [*values, limit]
    return connection.execute(sql, values)


def _fresh_file(source, path: str, saved: str) -> bool:
    try:
        with _open_source_file(source.path, path) as (_, info):
            return _stamp(info) == saved
    except OSError:
        return False


def _materialize(rows, connection, settings: dict, project) -> list[dict]:
    sources = {source.name: source for source in project.sources}
    stale_sources = _modified_sources(connection, project)
    stale_parser = settings.get("parser_version") != str(PARSER_VERSION)
    file_freshness = {}
    results = []
    for row in rows:
        data = json.loads(row["payload"])
        key = row["source"], row["path"]
        if key not in file_freshness:
            file_freshness[key] = (not stale_parser and row["source"] not in stale_sources
                                   and _fresh_file(sources[row["source"]], row["path"], row["stamp"]))
        confidence = data.get("confidence")
        if confidence is None:
            if data.get("analysis") == "heuristic":
                confidence = "heuristic"
            elif (not data.get("parser") or not data.get("line_start") or data.get("unresolved")
                  or (row["kind"] == "module" and not data.get("manifest_valid"))):
                confidence = "unresolved"
            else:
                confidence = "static-declaration"
        evidence = {
            "version": project.version, "edition": project.edition, "parser_version": settings["parser_version"],
            "repository_id": _digest((project.identity, str(sources[row["source"]].path))),
            "branch": row["branch"],
            "project": project.identity, "source": row["source"], "origin": row["origin"], "module": row["module"],
            "path": row["path"], "symbol": row["name"], "line_start": data.get("line_start"),
            "line_end": data.get("line_end"), "revision": row["revision"],
            "dirty": None if row["dirty"] is None else bool(row["dirty"]), "fingerprint": row["fingerprint"],
            "parser": data.get("parser"), "confidence": confidence, "analysis": data.get("analysis", "static"),
            "freshness": "CURRENT" if file_freshness[key] else "STALE",
        }
        results.append({**data, "id": row["id"], "kind": row["kind"], "name": row["name"], "model": row["model"],
                        "module": row["module"], "source": row["source"], "path": row["path"], "evidence": evidence})
    return results


def entities(project, *, kinds=None, name=None, model=None, module=None, source=None, limit=None) -> list[dict]:
    """Look up static source declarations in configured precedence order."""
    if limit is not None and limit < 0:
        raise ValueError("limit must not be negative")
    clauses, values = _entity_clauses(kinds=kinds, name=name, model=model, module=module, source=source)
    with _snapshot(project) as (connection, settings):
        return _materialize(_read_entities(connection, clauses, values, limit=limit), connection, settings, project)


def _score(row, data: dict, phrase: str, terms: set[str], *, technical: bool) -> tuple[int, list[str]]:
    names = {row["folded_name"]}
    if row["model"]:
        normalized_model = _normalize(row["model"])
        names.update({normalized_model, f"{normalized_model}.{row['folded_name']}"})
    for key in ("xml_id", "display_name", "technical_name"):
        value = data.get(key)
        if isinstance(value, str):
            names.add(_normalize(value))
    if phrase in names:
        return 1000, ["exact identifier or name"]
    if technical:
        return 0, []
    matched = sorted(term for term in terms if f" {_encoded(term)} " in row["terms"])
    named = _words(" ".join(names)) & terms
    score = (len(matched) * 100 + len(named) * 50) // len(terms)
    if phrase == _normalize(row["module"]):
        score += 200 if row["kind"] == "module" else 50
    return score, [f"matched terms: {', '.join(matched)}"] if matched else []


def search_entities(project, query: str, *, kinds=None, model=None, module=None, source=None, limit=20) -> list[dict]:
    """Rank candidate declarations using exact identifiers and lexical coverage."""
    phrase = _normalize(query)
    if not phrase:
        raise ValueError("source query must not be empty")
    if limit is not None and limit < 0:
        raise ValueError("limit must not be negative")
    terms = _words(phrase)
    terms = set(sorted(terms - _STOP_WORDS or terms)[:32])
    if not terms or limit == 0:
        return []
    encoded = sorted(map(_encoded, terms))
    technical = re.fullmatch(r"(?:[a-z_]\w*\.)+[a-z_]\w*", phrase, re.ASCII) is not None
    with _snapshot(project) as (connection, settings):
        clauses, values = _entity_clauses(kinds=kinds, model=model, module=module, source=source)
        if settings.get("fts_ready") == "1" and _supports_fts5(connection):
            clauses.append("e.rowid IN (SELECT rowid FROM source_fts WHERE source_fts MATCH ?)")
            values.append(" OR ".join(encoded))
        else:
            clauses.append("(" + " OR ".join("e.terms LIKE ?" for _ in encoded) + ")")
            values.extend(f"% {item} %" for item in encoded)
        ranked = []
        for row in _read_entities(connection, clauses, values):
            score, reasons = _score(row, json.loads(row["payload"]), phrase, terms, technical=technical)
            if score:
                ranked.append((row, score, reasons))
        ranked.sort(key=lambda match: (-match[1], match[0]["ordinal"], match[0]["precedence"], match[0]["id"]))
        selected = ranked[:limit]
        results = _materialize((row for row, _, _ in selected), connection, settings, project)
        for record, (_, score, reasons) in zip(results, selected, strict=True):
            record.update(score=score, reasons=reasons)
        return results
