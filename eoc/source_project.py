"""Read-only project and source-root detection for Phase 3."""

import ast
import configparser
import os
import re
import stat
import subprocess
import tomllib
from dataclasses import dataclass
from hashlib import sha1, sha256
from pathlib import Path

from .input_validation import require_shape
from .platform_support import WINDOWS, git_program, open_read, windows_local
from .rules import EDITIONS, read_json, valid_series

SOURCE_TYPES = {"community", "enterprise", "custom", "oca"}
SOURCE_NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}\Z")
REVISION = re.compile(r"[a-fA-F0-9]{40,64}\Z")
SAFE_BRANCH = re.compile(r"[A-Za-z0-9._/-]{1,100}\Z")
COMPOSE_FILES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
CONFIG_FILES = ("odoo.conf", ".odoorc", "config/odoo.conf", "conf/odoo.conf")
MAX_CONFIG = 512 * 1024


@dataclass(frozen=True)
class Source:
    name: str
    type: str
    path: Path
    revision: str | None
    branch: str | None
    dirty: bool | None
    addons: tuple[Path, ...]
    optional: bool = False
    version: str | None = None


@dataclass(frozen=True)
class Project:
    root: Path
    identity: str
    version: str
    edition: str
    sources: tuple[Source, ...]
    include_tests: bool
    report: dict


def _canonical(path: Path) -> Path:
    return Path(os.path.abspath(path))


def _safe_under(root: Path, candidate: Path) -> Path | None:
    candidate = _canonical(candidate)
    try:
        if WINDOWS and not windows_local(candidate):
            return None
        return candidate if candidate.is_relative_to(root) and candidate.resolve() == candidate else None
    except (OSError, RuntimeError, ValueError):
        return None


def _text(path: Path) -> str:
    with path.open("rb") as source:
        data = source.read(MAX_CONFIG + 1)
    if len(data) > MAX_CONFIG:
        raise ValueError("configuration exceeds the supported size")
    return data.decode("utf-8-sig")


def _load_config(root: Path, name: str) -> dict:
    path = _safe_under(root, root / name)
    if path is None or not path.is_file():
        raise ValueError(f"configuration {Path(name).name} must be a regular file under the project root")
    try:
        data = read_json(_text(path))
    except (OSError, ValueError, RecursionError):
        raise ValueError(f"configuration {path.name} must be valid JSON-compatible YAML") from None
    require_shape(isinstance(data, dict), "project configuration must contain an object")
    discovery = data.get("discovery", data)
    require_shape(isinstance(discovery, dict), "discovery configuration must contain an object")
    return discovery


def _read_config(root: Path, config: str | None) -> tuple[dict, bool]:
    result = {}
    local_sources = False
    names = ("eoc.discovery.yaml", "eoc.local.yaml", config)
    for name in dict.fromkeys(candidate for candidate in names if candidate):
        if name != config and not (root / name).exists() and not (root / name).is_symlink():
            continue
        entry = _load_config(root, name)
        if "sources" in entry:
            local_sources = name == config
        for key, value in entry.items():
            if key in {"index", "behavior"} and isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = {**result[key], **value}
            else:
                result[key] = value
    if set(result) - {"enabled", "version", "edition", "sources", "index", "behavior"}:
        raise ValueError("unknown discovery configuration key")
    enabled = result.get("enabled", True)
    if type(enabled) is not bool or not enabled:
        raise ValueError("discovery is disabled or has an invalid enabled setting")
    behavior = result.get("behavior", {})
    if not isinstance(behavior, dict) or set(behavior) - {"read_only", "follow_symlinks", "include_tests"}:
        raise ValueError("invalid discovery behavior")
    if behavior.get("read_only", True) is not True or behavior.get("follow_symlinks", False) is not False:
        raise ValueError("discovery requires read_only=true and follow_symlinks=false")
    if type(behavior.get("include_tests", True)) is not bool:
        raise ValueError("include_tests must be a boolean")
    index = result.get("index", {})
    if not isinstance(index, dict) or set(index) - {"backend", "incremental"}:
        raise ValueError("invalid discovery index settings")
    if index.get("backend", "sqlite") != "sqlite" or index.get("incremental", True) is not True:
        raise ValueError("use the sqlite backend with incremental enabled; source rebuild performs a full scan")
    return result, local_sources


def _git(path: Path, *args: str) -> str | None:
    # No project config can trigger a filesystem monitor, hooks or recursive Git operations.
    environment = {
        "PATH": os.defpath + ":/opt/homebrew/bin:/usr/local/bin",
        "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1",
    }
    if WINDOWS:
        environment["PATH"] = os.path.join(os.environ["SystemRoot"], "System32")
        environment["SYSTEMROOT"] = os.environ["SystemRoot"]
    try:
        result = subprocess.run(
            [git_program(), "--no-optional-locks", "-c", "core.fsmonitor=false", "-c",
             f"core.hooksPath={os.devnull}", "-c", "core.untrackedCache=false",
             "-c", "submodule.recurse=false", "-C", str(path),
             f"--git-dir={path / '.git'}", f"--work-tree={path}", *args],
            env=environment, capture_output=True, text=True, encoding="utf-8",
            errors="replace", check=False, timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def _dirty(repo: Path, revision: str | None) -> bool | None:
    if revision is None:
        return None
    staged = _git(repo, "diff-index", "--cached", "--name-only", "--no-ext-diff", "--no-textconv", "HEAD", "--")
    names = _git(repo, "ls-files", "-t", "--stage", "-z")
    untracked = _git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    if staged is None or names is None or untracked is None:
        return None
    if staged or untracked:
        return True
    has_unknown = False
    digest = sha1 if len(revision) == 40 else sha256
    # Compare raw Git blob identities to avoid executing configured clean or
    # process filters. CRLF/smudge transformations may conservatively show dirty.
    for entry in names.split("\x00"):
        if not entry:
            continue
        header, sep, relative = entry.partition("\t")
        columns = header.split()
        if not sep or len(columns) != 4:
            return None
        flag, mode, blob, stage = columns
        if stage != "0":
            return True
        if flag.upper() == "S" or mode == "160000":
            continue
        path = _canonical(repo / relative)
        if not path.is_relative_to(repo) or _safe_under(repo, path.parent) is None:
            has_unknown = True
            continue
        try:
            details = path.lstat()
            if mode == "120000":
                if not stat.S_ISLNK(details.st_mode):
                    return True
                target = os.fsencode(os.readlink(path))
                checksum = digest(f"blob {len(target)}\0".encode() + target)
            else:
                if not stat.S_ISREG(details.st_mode):
                    return True
                if not WINDOWS and (mode == "100755") != bool(details.st_mode & stat.S_IXUSR):
                    return True
                file_descriptor = open_read(path)
                with os.fdopen(file_descriptor, "rb") as working:
                    checksum = digest(f"blob {details.st_size}\0".encode())
                    for chunk in iter(lambda: working.read(1024 * 1024), b""):
                        checksum.update(chunk)
        except FileNotFoundError:
            return True
        except OSError:
            has_unknown = True
            continue
        if checksum.hexdigest() != blob:
            return True
    return None if has_unknown else False


def _git_info(project: Path, source: Path) -> tuple[str | None, str | None, bool | None]:
    boundary = project if source.is_relative_to(project) else source
    current = source
    while not (current / ".git").exists() and current != boundary:
        current = current.parent
    # A .git symlink or worktree metadata outside the authorized tree is not followed.
    marker = current / ".git"
    if _safe_under(boundary, marker) is None or not marker.exists():
        return None, None, None
    # Git worktree metadata is an explicit pointer, including commondir. Do not
    # use it when discovering a repository inside a confined source root.
    if not marker.is_dir() or any((marker / name).is_symlink() for name in ("config", "index", "objects", "refs", "HEAD")):
        return None, None, None
    head = _git(current, "rev-parse", "--verify", "HEAD")
    revision = head if head and REVISION.fullmatch(head) else None
    branch = _git(current, "symbolic-ref", "--quiet", "--short", "HEAD")
    branch = branch if branch and SAFE_BRANCH.fullmatch(branch) else None
    return revision, branch, _dirty(current, revision)


def _version(path: Path) -> tuple[str | None, str | None]:
    for name in ("odoo/release.py", "release.py"):
        file = _safe_under(path, path / name)
        if file is None or not file.is_file():
            continue
        try:
            nodes = ast.parse(_text(file)).body
        except (OSError, ValueError, SyntaxError, RecursionError):
            continue
        for node in nodes:
            if not isinstance(node, ast.Assign) or not isinstance(node.value, (ast.Tuple, ast.List)):
                continue
            if not any(isinstance(target, ast.Name) and target.id == "version_info" for target in node.targets):
                continue
            parts = node.value.elts[:2]
            if len(parts) == 2 and all(isinstance(part, ast.Constant) and type(part.value) is int for part in parts):
                value = ".".join(str(part.value) for part in parts)
                if valid_series(value):
                    return value, name
    return None, None


def _directories(path: Path) -> list[Path]:
    try:
        return sorted(
            directory for directory in path.iterdir()
            if not directory.name.startswith(".") and not directory.is_symlink() and directory.is_dir()
        )
    except OSError:
        return []


def _manifest(directory: Path) -> bool:
    path = directory / "__manifest__.py"
    return not path.is_symlink() and path.is_file()


def _addon_paths(path: Path, kind: str) -> tuple[Path, ...]:
    candidates = [path / "odoo/addons", path / "addons"] if kind == "community" else []
    if not candidates and (path / "addons").is_dir():
        candidates.append(path / "addons")
    if _manifest(path) or not candidates or any(_manifest(directory) for directory in _directories(path)):
        candidates.append(path)
    if kind == "oca":
        for child in _directories(path):
            if not _manifest(child) and any(_manifest(directory) for directory in _directories(child)):
                candidates.append(child)
    return tuple(dict.fromkeys(candidate for candidate in candidates
                               if _safe_under(path, candidate) is not None and candidate.is_dir()))


def _ini(project: Path, mounts: dict[str, Path]) -> tuple[list[dict], list[Path]]:
    observations = []
    configured = []
    for name in CONFIG_FILES:
        path = _safe_under(project, project / name)
        if path is None or not path.is_file():
            continue
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read_string(_text(path))
            values = parser.get("options", "addons_path", fallback="")
        except (OSError, ValueError, configparser.Error):
            observations.append({"path": name, "status": "unresolved"})
            continue
        parts = [value.strip() for value in values.split(",") if value.strip()]
        local = []
        for value in parts:
            if any(marker in value for marker in "$~%"):
                continue
            mount = next((target for target in sorted(mounts, key=len, reverse=True)
                          if value == target or value.startswith(target + "/")), None)
            local.append(mounts[mount] / value[len(mount):].lstrip("/") if mount else path.parent / value)
        configured.extend(local)
        observations.append({"path": name, "status": "parsed", "addons_path_entries": len(parts)})
    return observations, configured


def _compose(project: Path) -> tuple[list[dict], dict[str, Path]]:
    from .version_detection import IMAGE

    observations = []
    candidates = {}
    for name in COMPOSE_FILES:
        path = _safe_under(project, project / name)
        if path is None or not path.is_file():
            continue
        try:
            text = _text(path)
        except (OSError, ValueError):
            observations.append({"path": name, "status": "unresolved"})
            continue
        # Detect literal hints only. Never expand variables, return env values,
        # resolve volumes or run Compose. Inline/multiline YAML can be unresolved.
        services = re.search(r"^services:[ \t]*(?:#.*)?$", text, flags=re.MULTILINE)
        odoo = re.search(r"^\s+image:\s*[\"']?odoo(?=[:@\s\"']|$)", text, flags=re.MULTILINE)
        mount_count = 0
        for match in re.finditer(
            r"^\s*-\s*[\"']?(\.{1,2}/[^\s:\"']+):(/[^\s:\"']+?)(?=:[\w,]+[\s\"']|[\s\"']|$)",
            text, flags=re.MULTILINE,
        ):
            raw, container = match.groups()
            host = _safe_under(project, project / raw)
            if host is not None and host.is_dir() and "${" not in raw + container:
                candidates.setdefault(container.rstrip("/"), set()).add(host)
                mount_count += 1
        observations.append({
            "path": name, "status": "literal-hints", "services_key": bool(services),
            "odoo_image_hint": bool(odoo),
            "image_versions": sorted({major + "." + (minor or "0") for major, minor in IMAGE.findall(text)}),
            "variable_substitution": "${" in text,
            "local_bind_hints": mount_count,
        })
    return observations, {target: next(iter(hosts)) for target, hosts in candidates.items() if len(hosts) == 1}


def _python(project: Path) -> list[dict]:
    facts = []
    for name in ("pyproject.toml", "setup.cfg", "requirements.txt"):
        path = _safe_under(project, project / name)
        if path is None or not path.is_file():
            continue
        info = {"path": name, "status": "present"}
        if name == "pyproject.toml":
            try:
                parsed = tomllib.loads(_text(path))
                info["project_table"] = isinstance(parsed.get("project"), dict)
                info["build_system_table"] = isinstance(parsed.get("build-system"), dict)
            except (OSError, ValueError, RecursionError):
                info["status"] = "unresolved"
        facts.append(info)
    return facts


def _automatic(root: Path) -> list[dict]:
    if _version(root)[0] is not None:
        return [{"name": "community", "type": "community", "path": "."}]
    entries = []
    for name, kind in (("odoo", "community"), ("custom-addons", "custom"), ("addons", "custom"), ("oca", "oca")):
        candidate = _safe_under(root, root / name)
        if candidate is not None and candidate.is_dir():
            if kind == "community" and not _version(candidate)[0]:
                continue
            entries.append({"name": name, "type": kind, "path": name})
    if not entries and (_manifest(root) or any(_manifest(item) for item in _directories(root))):
        entries.append({"name": "custom", "type": "custom", "path": "."})
    return entries


def _source_entries(root: Path, declarations, ini_paths: list[Path], local_sources: bool):
    require_shape(isinstance(declarations, list), "discovery sources must be an ordered list")
    sources = []
    missing = []
    seen = set()
    ini_honored = set()
    for declaration in declarations:
        if not isinstance(declaration, dict) or set(declaration) - {"name", "type", "path", "optional", "addons"}:
            raise ValueError("invalid source declaration")
        name, kind, value = (declaration.get(field) for field in ("name", "type", "path"))
        optional = declaration.get("optional", False)
        if not isinstance(name, str) or not SOURCE_NAME.fullmatch(name) or name in seen:
            raise ValueError("source names must be unique portable identifiers")
        if not isinstance(kind, str) or kind not in SOURCE_TYPES or type(optional) is not bool:
            raise ValueError(f"invalid type or optional flag for source {name}")
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            raise ValueError(f"invalid path for source {name}")
        seen.add(name)
        raw = Path(value)
        if raw.is_absolute():
            if not local_sources:
                raise ValueError("absolute source paths require explicitly selecting a local configuration with --config")
            path = _canonical(raw)
            if (WINDOWS and not windows_local(path)) or path.resolve() != path:
                raise ValueError(f"source {name} traverses a symlink; use its canonical path")
        else:
            path = _safe_under(root, root / raw)
            if path is None:
                raise ValueError(f"source {name} must stay within the project and avoid symlinks")
        if not path.is_dir():
            missing.append({"source": name, "origin": kind, "optional": optional, "reason": "source root unavailable"})
            continue
        explicit = declaration.get("addons")
        if explicit is not None:
            if not isinstance(explicit, list) or not explicit or any(
                not isinstance(item, str) or not item.strip() or "\x00" in item for item in explicit
            ):
                raise ValueError(f"source {name} addons must be a nonempty ordered path list")
            addons = []
            for item in explicit:
                relative = Path(item)
                candidate = None if relative.is_absolute() else _safe_under(path, path / relative)
                if candidate is None or not candidate.is_dir():
                    raise ValueError(f"source {name} has an unavailable or unauthorized addon path")
                addons.append(candidate)
        else:
            discovered = _addon_paths(path, kind)
            effective = [candidate for raw in ini_paths
                         if (candidate := _safe_under(path, raw)) is not None and candidate.is_dir()]
            ini_honored.update(effective)
            addons = [*effective, *discovered]
        revision, branch, dirty = _git_info(root, path)
        detected, _ = _version(path)
        sources.append(Source(name, kind, path, revision, branch, dirty, tuple(dict.fromkeys(addons)), optional, detected))
    return tuple(sources), missing, ini_honored


def load_project(path: Path, *, config: str | None = None, version: str | None = None,
                 edition: str | None = None) -> Project:
    """Resolve an explicitly supplied project directory without opening runtime connections."""
    root = path.resolve()
    if not root.is_dir():
        raise ValueError("project must be an existing directory")
    settings, local_sources = _read_config(root, config)
    compose, mounts = _compose(root)
    ini, ini_paths = _ini(root, mounts)
    decl = settings["sources"] if "sources" in settings else _automatic(root)
    sources, missing, honored = _source_entries(root, decl, ini_paths, local_sources)
    observed = {item.version for item in sources if item.version}
    target = version or settings.get("version") or (next(iter(observed)) if len(observed) == 1 else "20.0")
    target_edition = edition or settings.get("edition") or "community"
    if not valid_series(target) or target_edition not in EDITIONS:
        raise ValueError("use an exact major.minor series and community or enterprise edition")
    identity = sha256(os.fsencode(root)).hexdigest()
    for kind in ("community", "enterprise", "custom"):
        if not any(source.type == kind for source in sources) and not any(item["origin"] == kind for item in missing):
            missing.append({"origin": kind, "optional": kind != "community", "reason": "no authorized source detected"})
    if {_canonical(item) for item in ini_paths} - honored:
        missing.append({"reason": "some Odoo configuration addon paths were unresolved or outside authorized order"})
    conflicts = []
    if observed - {target}:
        conflicts.append({"target": target, "observed_versions": sorted(observed), "reason": "source series differs from target"})
    source_report = []
    for item in sources:
        _, version_path = _version(item.path) if item.version else (None, None)
        source_report.append({
            "name": item.name, "origin": item.type, "revision": item.revision, "branch": item.branch,
            "dirty": item.dirty, "version": item.version,
            "version_evidence": {"path": version_path, "symbol": "version_info", "confidence": "static"} if version_path else None,
            "addons_paths": [candidate.relative_to(item.path).as_posix() for candidate in item.addons],
            "installed_modules": "unknown",
        })
    native = next((item for item in sources if item.path == root), None)
    revision, branch, dirty = (
        (native.revision, native.branch, native.dirty) if native else _git_info(root, root)
    )
    report = {
        "project": identity, "target": {"version": target, "edition": target_edition,
            "confidence": "source-match" if observed == {target} else "configured-or-provisional"},
        "git": {"revision": revision, "branch": branch, "dirty": dirty},
        "sources": source_report, "missing": missing, "conflicts": conflicts,
        "compose": compose, "odoo_configuration": ini, "python_configuration": _python(root),
        "environment": "compose-declared" if compose else "local-source",
        "analysis": "static", "runtime": "not-run",
    }
    from .version_detection import hints

    branches, images = hints(report)
    if version and settings.get("version") and version != settings["version"]:
        conflicts.append({"reason": "configured and requested series differ"})
    if edition and settings.get("edition") and edition != settings["edition"]:
        conflicts.append({"reason": "configured and requested editions differ"})
    for label, values in (("Git branch", branches), ("Docker image", images)):
        if values - {target} and (observed or version or settings.get("version")):
            conflicts.append({"reason": f"{label} series differs from target", "observed_versions": sorted(values)})
    return Project(root, identity, target, target_edition, sources, settings.get("behavior", {}).get("include_tests", True), report)
