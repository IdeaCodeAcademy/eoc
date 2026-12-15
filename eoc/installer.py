"""Local EOC lifecycle manager. This file also runs standalone in a release directory."""

import argparse
import base64
import datetime
import hashlib
import importlib.util
import json
import os
import platform
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from contextlib import ExitStack, contextmanager, suppress
from email.parser import BytesParser
from functools import cache
from pathlib import Path, PurePosixPath
from uuid import uuid4

PRODUCT = "everything-odoo-code"
STATE = "installation.json"
LAUNCHER = "bin/eoc.cmd" if os.name == "nt" else "bin/eoc"
HERE = Path(__file__).resolve().parent
_NUMBER = r"(0|[1-9][0-9]*)"
VERSION = re.compile(rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}(?:(a|b|rc){_NUMBER})?")
IDENTITY = re.compile("[a-f0-9]{32}")
DIGEST = re.compile("[a-f0-9]{64}")


class InstallError(ValueError):
    """Public installation diagnostic. Do not put subprocess output into these messages."""


def require(condition, message):
    if not condition:
        raise InstallError(message)


def version_key(value):
    """Compare canonical EOC releases, including a, b and rc prereleases."""
    match = isinstance(value, str) and len(value) <= 64 and VERSION.fullmatch(value)
    require(match, "Use an EOC release such as 1.2.3 or 1.2.3a1.")
    major, minor, patch, stage, number = match.groups()
    rank = {"a": 0, "b": 1, "rc": 2, None: 3}
    return int(major), int(minor), int(patch), rank[stage], int(number or 0)


@cache
def _platform():
    if __package__:
        from . import platform_support

        return platform_support
    # Standalone installer launched with -I. Load only its adjacent reviewed companion.
    path = HERE / "platform_support.py"
    require(path.resolve() == path and _plain(path), "Missing platform support in local release.")
    spec = importlib.util.spec_from_file_location("eoc_bootstrap_platform", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _valid_name(value):
    return isinstance(value, str) and re.fullmatch("[a-z][a-z0-9_-]{0,80}", value)


def _relative(value):
    require(isinstance(value, str) and 0 < len(value) < 1024 and not re.search(r"[:\\\x00-\x1f]", value),
            "Invalid managed file path.")
    path = PurePosixPath(value)
    require(not path.is_absolute() and path.parts and ".." not in path.parts and value == str(path),
            "Unsafe path outside managed storage.")
    if os.name == "nt":
        require(_platform().windows_parts_ok(path.parts), "Invalid Windows managed path.")
    return path


def _plain(path):
    return path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1


def _local(base, name):
    child = base / _relative(name)
    require(child.resolve() == child and _plain(child), "Missing, linked or unsafe release file.")
    return child


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _json(record):
    return (json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def _pairs(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key.")
    return obj


def _read(path):
    require(_plain(path) and path.stat().st_size <= 32 * 1024 * 1024, "Invalid installation or release manifest.")
    record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_pairs)
    require(isinstance(record, dict), "Manifest must contain an object.")
    return record


def _write(path, data, mode=0o600):
    """Commit one metadata file by replacement, with temporary data on the same filesystem."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".eoc-write-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def _safe_members(archive):
    members = archive.infolist()
    require(len(members) <= 20000 and sum(m.file_size for m in members) <= 512 * 1024**2, "Oversized archive.")
    seen = set()
    for item in members:
        path = _relative(item.filename.rstrip("/"))
        require(str(path).casefold() not in seen and not stat.S_ISLNK(item.external_attr >> 16),
                "Duplicate or linked archive member.")
        seen.add(str(path).casefold())
    return members


def _wheel(wheel, version):
    with zipfile.ZipFile(wheel) as archive:
        names = {item.filename for item in _safe_members(archive)}
        meta = [name for name in names if name.endswith(".dist-info/METADATA")]
        require(len(meta) == 1 and {"eoc/__main__.py", "eoc/installer.py", "eoc/_inventory.json"} <= names,
                "Incomplete EOC wheel.")
        headers = BytesParser().parsebytes(archive.read(meta[0]))
        require(headers["Name"] == PRODUCT and headers["Version"] == version, "Wheel identity mismatch.")
        require(archive.testzip() is None, "Corrupt wheel member.")
        inventory = archive.read("eoc/_inventory.json")
        index = json.loads(inventory, object_pairs_hook=_pairs)
        files = {name.removeprefix("eoc/") for name in names if name.startswith("eoc/")} - {"_inventory.json"}
        require(index["version"] == version and files == index["hashes"].keys() and
                all(_sha(archive.read("eoc/" + name)) == sha for name, sha in index["hashes"].items()),
                "Wheel resource inventory failed.")
        return _sha(inventory)


def verify_release(directory, expected=None):
    """The optional independently supplied manifest digest is a pin, not a publisher signature."""
    directory = Path(directory).resolve()
    path = _local(directory, "release.json")
    if expected:
        require(_hash(path) == expected, "Release manifest digest differs from trusted pin.")
    release = _read(path)
    require(release["name"] == PRODUCT, "Unexpected product.")
    version_key(release["version"])
    require(release["python"] == ">=3.11" and sys.version_info >= (3, 11), "Requires Python 3.11 or newer.")
    schemas = release["schemas"]
    require(isinstance(schemas, dict) and schemas and all(_valid_name(k) and type(v) is int and v > 0
                                                          for k, v in schemas.items()), "Invalid schema versions.")
    profiles = release["profiles"]
    require(isinstance(profiles, dict) and "developer" in profiles and all(
        _valid_name(k) and isinstance(v, list) and all(_valid_name(c) for c in v)
        for k, v in profiles.items()), "Invalid component profiles.")
    files = release["files"]
    expected = f"{PRODUCT.replace('-', '_')}-{release['version']}-py3-none-any.whl"
    require(isinstance(files, dict) and release["wheel"] == expected and expected in files,
            "Expected a tracked wheel.")
    for name, sha in files.items():
        require(DIGEST.fullmatch(sha) and _hash(_local(directory, name)) == sha,
                "Release inventory mismatch. Obtain a verified copy.")
    require(files.get("resources.json") == _wheel(directory / release["wheel"], release["version"]),
            "Release resources differ from the wheel.")
    return release


def _scope_root(args):
    if args.install_root:
        root = args.install_root
    elif args.scope == "project":
        root = args.project / ".eoc" / "toolkit"
        require(args.project.is_dir() and not (args.project / ".eoc").is_symlink(), "Unsafe project location.")
    elif args.scope in {"venv", "editable"}:
        root = Path.cwd() / ".venv-eoc"
    elif (active := _prefix_root()) is not None:
        root = active
    elif os.environ.get("EOC_INSTALL_ROOT"):
        root = Path(os.environ["EOC_INSTALL_ROOT"])
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support" / "EOC"
    elif os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "EOC"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "eoc"
    root = root.expanduser()
    require(not root.is_symlink() and "\n" not in str(root) and "\r" not in str(root), "Invalid installation root.")
    if os.name == "nt":
        root = root.absolute()
        require(_platform().windows_local(root),
                "Select a local Windows directory without reparse points.")
    root = root.resolve()
    require(root.parent != root and root not in {Path.home().resolve(), Path(sys.base_prefix).resolve()},
            "Choose a dedicated application directory.")
    return root


def _destination(root):
    parent = next(p for p in (root, *root.parents) if p.exists())
    require(parent.is_dir() and parent.stat().st_mode & 0o222 and os.access(parent, os.W_OK | os.X_OK),
            "Installation destination is not writable.")
    for directory in (root, root / "bin", root / "generations"):
        require(not directory.is_symlink() and (not directory.exists() or directory.is_dir()),
                "Unsafe installation directory.")
        if directory.exists() and os.name == "nt":
            require(_platform().private(directory, directory.lstat()), "Use an operator-owned private NTFS directory.")
        if directory.exists() and os.name == "posix":
            info = directory.stat()
            require(info.st_uid == os.getuid() and not info.st_mode & 0o022, "Use a private owner-controlled root.")


@contextmanager
def _lock(root):
    require(os.name in ("posix", "nt"), "No supported lifecycle lock for this operating system.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    _destination(root)
    if os.name == "nt":
        with ExitStack() as stack:
            try:
                stack.enter_context(_platform().windows_lock(root))
            except OSError as exc:
                raise InstallError("Lifecycle root locked or unavailable. No changes applied.") from exc
            yield
        return

    import fcntl

    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise InstallError("Another installer owns this root. Retry after it exits.") from exc
        yield
    finally:
        os.close(fd)


def _interpreter(home):
    return home / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _windows_launcher(base, code):
    # ASCII bootstrap with the base interpreter path supplied in UTF-8. Never interpolate the root into CMD.
    require(not any(c in str(base) for c in '"\r\n'), "Unsafe base interpreter path.")
    code += (
        "import subprocess\n"
        "home=os.path.join(root,'generations',key)\n"
        "exe=os.path.join(home,'Scripts','python.exe')\n"
        "if os.path.realpath(exe)!=exe or not os.path.isfile(exe):sys.exit('Missing or redirected interpreter')\n"
        "args=[exe,'-I','-B','-X','utf8','-m','eoc']\n"
        # A running Windows interpreter cannot be unlinked. Use base Python for uninstall.
        "if sys.argv[1:2]==['uninstall']:\n"
        " path=os.path.join(home,'Lib','site-packages','eoc','installer.py')\n"
        " if os.path.realpath(path)!=path:sys.exit('Missing uninstaller')\n"
        " with open(path,'rb') as f: got=hashlib.sha256(f.read()).hexdigest()\n"
        " if got!=state['generations'][key]['managed_files']['Lib/site-packages/eoc/installer.py']:"
        "sys.exit('Changed uninstaller')\n"
        " args=[sys.executable,'-I','-B','-X','utf8',path]\n"
        "sys.exit(subprocess.call(args+sys.argv[1:]))\n"
    )
    encoded = base64.b64encode(code.encode()).decode("ascii")
    interpreter = str(base).replace("%", "%%")
    command = f'"{interpreter}" -I -B -X utf8 -c "import base64;exec(base64.b64decode(\'{encoded}\'))" %*'
    # The project and application names are encoded above. Only a non-ASCII interpreter
    # path requires a console code page switch. Preserve the caller's code page.
    if interpreter.isascii():
        return ("@echo off\r\nsetlocal DisableDelayedExpansion\r\n(\r\n" + command +
                "\r\ncall exit /b %%errorlevel%%\r\n)\r\n").encode("ascii")
    # Parse all lines before running so uninstall may remove this wrapper.
    return ("@echo off\r\nsetlocal DisableDelayedExpansion\r\n"
            "set \"EOC_CP=\"\r\n"
            "for /f \"tokens=2 delims=:\" %%C in ('%SystemRoot%\\System32\\chcp.com') do set \"EOC_CP=%%C\"\r\n"
            "if not defined EOC_CP exit /b 1\r\n"
            "\"%SystemRoot%\\System32\\chcp.com\" 65001 >nul || exit /b 1\r\n(\r\n" + command +
            "\r\ncall set \"EOC_RC=%%errorlevel%%\"\r\n\"%SystemRoot%\\System32\\chcp.com\" %EOC_CP% >nul\r\n"
            "call exit /b %%EOC_RC%%\r\n)\r\n").encode("utf-8")


def _launcher(root, base):
    # Keep the executable stable across activation. The active ID is always a single UUID.
    code = (
        "import hashlib,json,os,re,sys\n"
        f"root={str(root)!r}\n"
        "os.environ['EOC_INSTALL_ROOT']=root\n"
        "try:\n"
        " with open(root+'/installation.json',encoding='utf-8') as f: state=json.load(f)\n"
        " key=state['active']; seal=state.pop('state_sha256')\n"
        " raw=json.dumps(state,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\\n'\n"
        " if hashlib.sha256(raw.encode()).hexdigest()!=seal:sys.exit('Changed EOC manifest')\n"
        "except (OSError,KeyError,TypeError,ValueError):sys.exit('Invalid EOC installation manifest')\n"
        "if not re.fullmatch('[a-f0-9]{32}',key):sys.exit('Invalid EOC installation')\n"
    )
    if os.name == "nt":
        return _windows_launcher(base, code)
    code += (
        "exe=root+'/generations/'+key+'/bin/python'\n"
        "if os.path.realpath(exe)!=exe or not os.access(exe,os.X_OK):sys.exit('Missing or redirected interpreter')\n"
        "os.execv(exe,[exe,'-I','-B','-m','eoc',*sys.argv[1:]])\n"
    )
    return f'#!/bin/sh\nexec {shlex.quote(base)} -I -B -c {shlex.quote(code)} "$@"\n'.encode()


def _state(root):
    path = root / STATE
    if not path.exists() and not path.is_symlink():
        return None
    state = _read(path)
    seal = state.pop("state_sha256")
    require(_sha(_json(state)) == seal, "Installation manifest edited. Recover from an independent backup.")
    require(state["name"] == PRODUCT and state["root"] == str(root) and IDENTITY.fullmatch(state["install_id"]),
            "Moved or unrelated installation. Use its original path.")
    generations = state["generations"]
    require(isinstance(generations, dict) and state["active"] in generations and
            all(IDENTITY.fullmatch(key) for key in generations), "Invalid release history.")
    require(set(state.get("owned_directories", [])) <= {"bin", "generations", "."}, "Invalid owned directories.")
    for key, value in generations.items():
        home = root / "generations" / key
        require(home.resolve() == home and home.is_dir(), "Missing or unsafe generation.")
        require(value["python"] == str(_interpreter(home)), "Interpreter identity changed.")
    return state


def _prefix_root():
    """Direct generation interpreters and the stable launcher share the same virtual environment."""
    prefix = Path(sys.prefix).absolute()
    if prefix.parent.name == "generations" and IDENTITY.fullmatch(prefix.name):
        return prefix.parent.parent
    return None


def managed_root():
    """Require the active receipt for both launcher and direct virtual environment invocation."""
    root = _prefix_root()
    if root is None:
        return None
    home = Path(sys.prefix).absolute()
    # Before activation a new generation has no receipt. Only the two read-only
    # probes issued by _health may run in that state. No project arguments are accepted.
    if os.environ.get("EOC_STAGING_CHECK") == home.name and sys.argv[1:] in (
            ["doctor", "--offline", "--json"], ["mcp", "doctor"]):
        return None
    try:
        state = _state(root)
        require(state and state["active"] == home.name, "Inactive generation.")
        relative = Path(sys.executable).absolute().relative_to(home).as_posix()
        recorded = state["generations"][home.name]["managed_files"]
        require(_hash(_local(home, relative)) == recorded[relative] and
                _hash(_local(root, LAUNCHER)) == state["launcher_sha256"], "Invalid executable.")
        return root
    except (KeyError, TypeError, OSError, ValueError) as exc:
        raise InstallError("Inactive or damaged EOC environment. Check the active launcher and receipt.") from exc


def _run(command, cwd, operation, *, staged=False):
    env = {k: v for k, v in os.environ.items() if k in {
        "PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "LOCALAPPDATA",
        "USERPROFILE", "WINDIR", "PATHEXT", "COMSPEC"}}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_NO_INDEX="1",
               PYTHONDONTWRITEBYTECODE="1")
    if staged:
        env["EOC_STAGING_CHECK"] = cwd.name
    try:
        job = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                             check=False, timeout=240)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InstallError(f"{operation} failed to start or timed out.") from exc
    require(job.returncode == 0, f"{operation} failed. Check Python, venv support and local dependencies.")
    return job.stdout


@contextmanager
def _bundle(args):
    source = args.source or HERE.parent
    supplied = args.release or os.environ.get("EOC_RELEASE")
    with tempfile.TemporaryDirectory(prefix="eoc-release-") as workspace:
        work = Path(workspace).resolve()
        if supplied:
            path = Path(supplied).expanduser().resolve()
            if path.is_file() and path.suffix == ".zip":
                with zipfile.ZipFile(path) as archive:
                    archive.extractall(work, members=_safe_members(archive))
                options = [p for p in (work, *work.iterdir()) if (p / "release.json").is_file()]
                require(len(options) == 1, "Expected one local release in ZIP.")
                path = options[0]
            elif path.name == "release.json":
                path = path.parent
        elif (HERE / "release.json").is_file():
            path = HERE
        else:
            require(args.action == "install" and (source / "scripts/build_release.py").is_file(),
                    "Supply an extracted local release directory with --from.")
            path = work / "bundle"
            _run([sys.executable, "-B", source / "scripts/build_release.py", "--output", path],
                 source, "Source build")
        yield path, verify_release(path, args.manifest_sha256)


def _inventory(home):
    files, dirs = {}, []
    for parent, folders, names in os.walk(home, followlinks=False):
        for child in folders + names:
            path = Path(parent) / child
            relative = path.relative_to(home).as_posix()
            if os.name == "nt":
                require(not _platform().redirected(path), "Reparse points are not supported in a Windows generation.")
            if path.is_symlink():
                # Some POSIX venv builds create lib64 -> lib.
                files[relative] = "link:" + _sha(os.fsencode(os.readlink(path)))
            elif path.is_dir():
                dirs.append(relative)
            else:
                require(_plain(path), "Unexpected file or hard link in a managed installation.")
                files[relative] = _hash(path)
    return files, sorted(dirs)


def _changes(home, entry):
    files, dirs = _inventory(home)
    managed = entry["managed_files"]
    parents = {(home / _relative(name)).parent for name in [*managed, *entry["directories"]]}
    require(all(parent.resolve() == parent for parent in parents), "Managed path is redirected.")
    require(not (files.keys() - managed.keys()) and not (set(dirs) - set(entry["directories"])),
            "Unowned files in a managed environment. Move them to private storage before retrying.")
    require(all(managed[key] == value for key, value in files.items()),
            "Managed files were changed. Preserve and review edits before retrying.")
    return sorted(managed.keys() - files.keys())


def _health(home, expected, sdk, schemas):
    python = _interpreter(home)
    args = [python, "-I", "-B"]
    code = ("import importlib.metadata as m,json;from eoc.distribution import SCHEMAS,VERSION;"
            "print(json.dumps([m.version('everything-odoo-code'),VERSION,SCHEMAS]))")
    identity = json.loads(_run([*args, "-c", code], home, "Version check"))
    require(identity == [expected, expected, schemas], "Installed version or schemas differ from local release.")
    _run([*args, "-m", "eoc", "doctor", "--offline", "--json"], home, "Resource health check", staged=True)
    if sdk:
        _run([*args, "-m", "eoc", "mcp", "doctor"], home, "MCP health check", staged=True)


def _selection(args, release, state):
    profiles = release["profiles"]
    profile = args.profile or (state or {}).get("profile", "developer")
    require(profile in profiles, "Unknown installation profile.")
    if profile == "custom":
        chosen = (args.components or "").split(",") if args.components else (state or {}).get("components", [])
        require(chosen and set(chosen) <= {v for group in profiles.values() for v in group},
                "Custom installation needs --components with registered comma-separated names.")
        components = list(dict.fromkeys(("core", *chosen)))
    else:
        require(not args.components, "Component selection requires the custom profile.")
        components = profiles[profile]
    sdk = (state["mcp"] if state and args.mcp is None else
           args.mcp if args.mcp is not None else profile == "full" or (profile == "custom" and "mcp" in components))
    if sdk and "mcp" not in components:
        components = [*components, "mcp"]
    if state and args.action == "update":
        require(profile == state["profile"] and components == state["components"],
                "Update would change the installed profile or components.")
    require(not state or sdk == state["mcp"], "Choose a separate root for a different optional dependency set.")
    return profile, components, sdk


def _requirements(path, release, args, sdk):
    if not sdk:
        return None, []
    house = args.wheelhouse.resolve() if args.wheelhouse else path / "wheelhouse"
    require(house.is_dir() and any(house.glob("*.whl")),
            "Supply a compatible local --wheelhouse for MCP or install with --without-mcp.")
    name = next((key for key in ("requirements.txt", "mcp/requirements.txt") if key in release["files"]), None)
    require(name, "Optional dependency lock missing from release.")
    lines = [line.strip() for line in (path / name).read_text().splitlines() if line.strip()]
    require(lines and all(re.fullmatch(r"[a-zA-Z0-9_.-]+==[a-zA-Z0-9_.+-]+", item) for item in lines),
            "Only exact optional package pins are supported.")
    return house, lines


def _stage(home, bundle, release, args, settings):
    profile, components, sdk = settings
    house, deps = _requirements(bundle, release, args, sdk)
    wheel = release["wheel"]
    cached = home / Path(wheel).name
    shutil.copyfile(_local(bundle, wheel), cached)
    require(_hash(cached) == release["files"][wheel], "Wheel changed during staging.")
    # CPython records the launch directory as the venv home. A user-level
    # symlink can point outside the prefix containing the standard library.
    base = Path(sys._base_executable).resolve(strict=True)
    _run([base, "-I", "-B", "-m", "venv", "--copies", home], home, "Virtual environment setup")
    python = _interpreter(home)
    pip = [python, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    # Record generated .pyc bytes during installation so normal python -m eoc
    # imports do not produce unowned caches. Never compile an editable checkout.
    install = [*pip, "install", "--no-index", "--no-cache-dir", "--no-deps", "--no-input"]
    if args.scope == "editable":
        checkout = (args.source or HERE.parent).resolve()
        require((checkout / "pyproject.toml").is_file(), "Specify an EOC contributor checkout with --source.")
        _run([*install, "--no-compile", "--no-build-isolation", "-e", checkout], home, "Editable installation")
    else:
        _run([*install, "--compile", cached], home, "Wheel installation")
    if sdk:
        _run([*install, "--compile", "--only-binary=:all:", "--find-links", house.as_uri(), *deps], home,
             "MCP installation")
        _run([*pip, "check"], home, "Optional dependency validation")
    _health(home, release["version"], sdk, release["schemas"])
    files, dirs = _inventory(home)
    return {"version": release["version"], "profile": profile, "components": components,
            "mcp": sdk, "dependencies": deps, "schemas": release["schemas"], "python": str(python),
            "python_version": platform.python_version(), "installed_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "method": "editable" if args.scope == "editable" else "local-wheel",
            "wheel": cached.name, "wheel_sha256": release["files"][wheel],
            "managed_files": files, "directories": dirs,
            "resource_hashes": {k: v for k, v in files.items() if "/site-packages/eoc/" in k and not k.endswith(".py")}}


def _activate(root, state, key):
    previous = state.get("version")
    entry = state["generations"][key]
    for field in ("version", "profile", "components", "schemas", "python", "python_version", "mcp", "method",
                  "installed_at"):
        state[field] = entry[field]
    state.update(active=key, previous_version=previous, activated_at=datetime.datetime.now(datetime.UTC).isoformat())
    _write(root / STATE, _json({**state, "state_sha256": _sha(_json(state))}))


def _install(root, state, bundle, release, settings, args):
    key = uuid4().hex
    home = root / "generations" / key
    home.mkdir(mode=0o700, parents=True)
    try:
        entry = _stage(home, bundle, release, args, settings)
        if not state:
            base = str(Path(sys._base_executable).resolve(strict=True))
            script = _launcher(root, base)
            state = {"name": PRODUCT, "install_id": uuid4().hex, "root": str(root), "scope": args.scope or "user",
                     "owned_directories": args.owned_directories,
                     "platform": sys.platform, "architecture": platform.machine(), "base": base,
                     "generations": {}, "launcher_sha256": _sha(script)}
            (root / "bin").mkdir(exist_ok=True)
        state["generations"][key] = entry
        _activate(root, state, key)
    except BaseException:
        # If an interrupt races the activation commit, retain the now-active generation.
        if not (root / STATE).exists() or _read(root / STATE).get("active") != key:
            shutil.rmtree(home)
        raise
    if not state["previous_version"]:
        _write(root / LAUNCHER, script, 0o700)
    return state


def _repair(root, state, missing, apply):
    """Restore only missing EOC wheel files that match the original installed bytes."""
    entry = state["generations"][state["active"]]
    home = root / "generations" / state["active"]
    wheel = _local(home, entry["wheel"])
    require(_hash(wheel) == entry["wheel_sha256"], "Repair requires an intact cached release wheel.")
    with zipfile.ZipFile(wheel) as archive:
        repairs = {}
        for name in missing:
            relative = name.partition("site-packages/")[2]
            require(relative.startswith("eoc/") and relative in archive.namelist(),
                    "A missing environment file requires a fresh installation in a separate root.")
            data = archive.read(relative)
            require(_sha(data) == entry["managed_files"][name], "Cached repair bytes do not match the installation.")
            repairs[name] = data
        if apply:
            for name, data in repairs.items():
                path = home / _relative(name)
                require(path.resolve() == path and not path.exists(), "Repair target changed.")
                path.parent.mkdir(parents=True, exist_ok=True)
                _write(path, data)
            _health(home, state["version"], state["mcp"], state["schemas"])
            if not (root / LAUNCHER).exists():
                script = _launcher(root, state["base"])
                require(_sha(script) == state["launcher_sha256"], "Launcher template changed.")
                _write(root / LAUNCHER, script, 0o700)


def _uninstall(root, state):
    if os.name == "nt":
        require(not Path(sys.executable).resolve().is_relative_to(root),
                "Close generation processes and uninstall using install.ps1 or the stable eoc.cmd.")
    for key, entry in state["generations"].items():
        home = root / "generations" / key
        for name in entry["managed_files"]:
            (home / _relative(name)).unlink(missing_ok=True)
        for name in sorted(entry["directories"], key=len, reverse=True):
            with suppress(FileNotFoundError):
                (home / _relative(name)).rmdir()
        home.rmdir()
    (root / LAUNCHER).unlink(missing_ok=True)
    (root / STATE).unlink()
    for directory in (root / name for name in state.get("owned_directories", [])):
        with suppress(OSError):
            directory.rmdir()


def _matching(state, version):
    keys = [key for key, data in state["generations"].items() if data["version"] == version]
    require(len(keys) == 1, "Version is not retained. Supply a local release directory with --from.")
    return keys[0]


def _summary(root, state, action, preview):
    return {"status": "PASS", "action": action, "dry_run": preview, "root": str(root),
            "version": state["version"] if state else None, "launcher": str(root / LAUNCHER),
            "python_version": platform.python_version(), "platform": sys.platform,
            "architecture": platform.machine(), "offline": True, "external_writes": False}


def _existing(args, root, state, report):
    action = args.action
    preview = report["dry_run"]
    report.update(versions=[v["version"] for v in state["generations"].values()],
                  profile=state["profile"], components=state["components"], mcp=state["mcp"])
    if args.list:
        return report
    if action == "update" and not args.version:
        require(preview, "Supply --from LOCAL_RELEASE or --version RETAINED_VERSION.")
        return {**report, "available": None, "reason": "No local release selected. No online registry was queried."}
    active = state["active"]
    entry = state["generations"][active]
    missing = _changes(root / "generations" / active, entry)
    if action == "repair":
        _repair(root, state, missing, not preview)
        return {**report, "restore": len(missing) + int(report["missing_launcher"])}
    if action == "uninstall":
        for key, value in state["generations"].items():
            _changes(root / "generations" / key, value)
        if not preview:
            if not args.yes:
                require(not args.non_interactive and sys.stdin.isatty() and
                        input("Remove only this managed EOC application? [y/N] ").lower() == "y",
                        "Uninstall skipped. Confirm with --yes.")
            _uninstall(root, state)
        return {**report, "remove": ["managed generations", LAUNCHER, STATE], "project_data": "preserved"}
    version = args.to or args.version or state.get("previous_version")
    require(version, "No previous version is available.")
    key = _matching(state, version)
    target = state["generations"][key]
    require(target["schemas"] == state["schemas"], "Incompatible schemas. Preserve data and restore compatible code.")
    home = root / "generations" / key
    require(not _changes(home, target), "Selected generation is incomplete.")
    if not preview and key != active:
        _health(home, version, target["mcp"], target["schemas"])
        _activate(root, state, key)
    return {**report, "target": version, "version": state["version"], "previous_version": report["version"],
            "changed": not preview and key != active}


def _execute(args, root, state, preview):
    action = args.action
    report = _summary(root, state, action, preview)
    launcher = root / LAUNCHER
    present = launcher.exists() or launcher.is_symlink()
    if state:
        if present:
            require(_hash(_local(root, LAUNCHER)) == state["launcher_sha256"], "Managed launcher has local edits.")
        require(present or action in ("repair", "uninstall"), "Missing launcher. Run bootstrap.py repair.")
        report["missing_launcher"] = not present
    else:
        require(action == "install", "No EOC installation manifest. Specify the correct --install-root.")
        require(not present, "Existing executable is not owned by EOC. Select another installation root.")
    if action in ("uninstall", "repair", "rollback") or (
            action == "update" and not (args.release or os.environ.get("EOC_RELEASE"))):
        return _existing(args, root, state, report)
    conflict = shutil.which("eoc")
    if conflict and Path(conflict).resolve() != launcher:
        require(args.allow_command_conflict, "Another eoc is on PATH. Use --allow-command-conflict for a private root.")
        report["command_conflict"] = "kept existing executable on PATH"
    with _bundle(args) as (bundle, release):
        require(not args.version or args.version == release["version"], "Requested version differs from release.")
        if state:
            require(state["scope"] != "editable" and args.scope != "editable" or
                    state["scope"] == "editable" and action == "install",
                    "Editable checkouts use source control for upgrades.")
            require(state["schemas"] == release["schemas"], "Incompatible schemas. No data migration was attempted.")
            require(not _changes(root / "generations" / state["active"], state["generations"][state["active"]]),
                    "Installation is incomplete. Run repair first.")
        settings = _selection(args, release, state)
        profile, components, sdk = settings
        report.update(target=release["version"], profile=profile, components=components, mcp=sdk,
                      integrity="verified", publisher_signature="NOT RUN", affected=[STATE, "generations/<new>"])
        if not state:
            report["affected"].append(LAUNCHER)
        elif release["version"] == state["version"]:
            entry = state["generations"][state["active"]]
            require(entry["profile"] == profile and entry["components"] == components,
                    "Reinstallation would change the profile. Use a separate root.")
            require(entry["wheel_sha256"] == release["files"][release["wheel"]] or state["scope"] == "editable",
                    "Different build uses the same version. Review before replacing it.")
            if not preview:
                _health(root / "generations" / state["active"], state["version"], sdk, state["schemas"])
            return {**report, "affected": [], "changed": False}
        else:
            require(action == "update", "Use update --from to change the installed version.")
            require(all(release["version"] != e["version"] for e in state["generations"].values()),
                    "Already retained. Use rollback --to or update --version.")
            require(version_key(release["version"]) > version_key(state["version"]),
                    "Downgrade requires a verified retained generation.")
        _requirements(bundle, release, args, sdk)
        if preview:
            return {**report, "changed": False}
        new = _install(root, state, bundle, release, settings, args)
        return {**report, "version": new["version"], "previous_version": new["previous_version"],
                "health": "PASS", "changed": True, "install_id": new["install_id"]}


def parser():
    cli = argparse.ArgumentParser(prog="eoc", description=__doc__)
    cli.add_argument("action", nargs="?", default="install", choices=("install", "update", "rollback", "repair", "uninstall"))
    cli.add_argument("--install-root", type=Path, help="private application root")
    cli.add_argument("--scope", choices=("user", "project", "venv", "editable"))
    cli.add_argument("--project", type=Path, default=Path.cwd())
    cli.add_argument("--profile", type=str.lower, help="developer by default")
    cli.add_argument("--components", help="comma-separated selection for the custom profile")
    cli.add_argument("--from", type=Path, dest="release", help="local release directory, release.json or ZIP")
    cli.add_argument("--source", type=Path, help="contributor checkout for an editable installation")
    cli.add_argument("--manifest-sha256", help="trusted digest supplied independently of the release")
    cli.add_argument("--wheelhouse", type=Path, help="directory of compatible local MCP dependency wheels")
    extras = cli.add_mutually_exclusive_group()
    extras.add_argument("--with-mcp", action="store_true", dest="mcp")
    extras.add_argument("--without-mcp", action="store_false", dest="mcp")
    cli.set_defaults(mcp=None)
    cli.add_argument("--version", help="local release version for update or install")
    cli.add_argument("--to", help="retained rollback version")
    cli.add_argument("--list", action="store_true", help="list retained versions")
    cli.add_argument("--check", action="store_true", help="check a local update without activation")
    cli.add_argument("--dry-run", action="store_true", help="preview without writing the application root")
    cli.add_argument("--yes", action="store_true", help="confirm application uninstall")
    cli.add_argument("--offline", action="store_true", help="all installations are local-only")
    cli.add_argument("--non-interactive", action="store_true")
    cli.add_argument("--json", action="store_true", help="emit JSON (default)")
    cli.add_argument("--quiet", action="store_true")
    cli.add_argument("--verbose", action="store_true")
    cli.add_argument("--shell", action="store_true", help="print optional shell PATH setup in the report")
    cli.add_argument("--allow-command-conflict", action="store_true", help="retain a different eoc on PATH")
    return cli


def execute(args):
    require(sys.version_info >= (3, 11), "EOC requires Python 3.11 or newer.")
    require(not args.list or args.action == "rollback", "--list is only valid for rollback.")
    require(not args.to or args.action == "rollback", "--to is only valid for rollback.")
    require(not args.check or args.action == "update", "--check is only valid for update.")
    require(not args.version or args.action in ("install", "update"), "Unsupported --version option.")
    require(not args.release or args.action in ("install", "update"), "Unsupported --from option.")
    require(args.action != "rollback" or args.list or args.to or args.dry_run, "Select --list, --dry-run or --to VERSION.")
    root = _scope_root(args)
    _destination(root)
    preview = args.dry_run or args.check or args.list
    if preview:
        result = _execute(args, root, _state(root), True)
    else:
        require(args.action == "install" or root.is_dir(), "No managed installation.")
        args.owned_directories = [name for name in ("bin", "generations", ".") if not (root / name).exists()]
        with _lock(root):
            state = _state(root)
            result = _execute(args, root, state, False)
        # On Windows the lock itself prevented removal of the application directory.
        if os.name == "nt" and args.action == "uninstall" and "." in state["owned_directories"]:
            with suppress(OSError):
                root.rmdir()
    if args.shell:
        if os.name == "nt":
            escaped = str(root / "bin").replace("'", "''")
            result["shell"] = f"$env:Path = '{escaped};' + $env:Path"
        else:
            result["shell"] = f'export PATH={shlex.quote(str(root / "bin"))}:"$PATH"'

    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = execute(args)
        if not args.quiet:
            print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2 if args.verbose else None))
        return 0
    except InstallError as error:
        message, code = str(error), 3
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile, EOFError, RecursionError):
        message, code = "Invalid or inaccessible local installation, bundle or filesystem.", 1
    except KeyboardInterrupt:
        message, code = "Cancelled. Check installation state before retrying.", 130
    print(json.dumps({"status": "BLOCKED" if code == 3 else "FAIL", "message": message}), file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
