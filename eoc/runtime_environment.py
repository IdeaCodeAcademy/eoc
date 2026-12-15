"""A fixed matrix profile for the Phase 7 local Docker transport. No user command inputs."""

import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import stat
import sys
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import runner_runtime as runner
from .distribution import VERSION, resource_root
from .runner_contract import inventory
from .runner_runtime import RuntimeBlocked, RuntimeFailure
from .runtime_fixture import MODULE, SERIES, build, module_version
from .version_detection import detect
from .versions import profile
from .workflow_store import utc_now

RUN_ID = re.compile("[0-9a-f]{32}")
DIGEST = re.compile("[0-9a-f]{64}")

# The child inherits stdin and executes the exact staged CLI. Read the container
# high-water mark after it exits, while its cgroup still exists.
MEASURE = """
import pathlib, subprocess, sys
completed = subprocess.run([sys.executable, '/opt/community/odoo-bin', *sys.argv[1:]])
for path in ('/sys/fs/cgroup/memory.peak','/sys/fs/cgroup/memory/memory.max_usage_in_bytes'):
    try:
        print('EOC_PEAK', int(pathlib.Path(path).read_text()))
        break
    except (OSError, ValueError):
        continue
sys.exit(completed.returncode)
"""


def require(condition, reason):
    if not condition:
        raise RuntimeBlocked(reason)


def registry():
    try:
        return _registry()
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError) as exc:
        raise RuntimeBlocked("Malformed runtime registry.") from exc


def _registry():
    data = json.loads((resource_root() / "versions/runtime.json").read_bytes())
    require(data["schema"] == 1 and set(data["community"]) == set(SERIES), "Invalid runtime registry.")
    for v, row in data["community"].items():
        require(row["series"] == v and row["edition"] == "community"
                and row["revision"] == profile(v)["revision"], "Wrong source pin or edition.")
        require(isinstance(row["references"], dict)
                and row["no_demo"] == ("--without-demo" if int(v[:2]) >= 19 else "--without-demo=all")
                and re.fullmatch(r"3\.\d{1,2}", row["python_min"]) and row["postgres_min"] in range(12, 18)
                and {"requirements.txt", "odoo/release.py", "debian/control", "odoo/tools/config.py",
                     "odoo/cli/shell.py", "odoo/cli/server.py"} <= row["references"].keys()
                and all(DIGEST.fullmatch(h) for h in row["references"].values()), "Invalid version constraints.")
        if row.get("image"):
            require(re.fullmatch("odoo@sha256:[a-f0-9]{64}", row["image"])
                    and row.get("dependency_image_series", v) in SERIES, "Unpinned image.")
        if row.get("archive_sha256"):
            require(DIGEST.fullmatch(row["archive_sha256"]), "Missing archive identity.")
        for name, digest in row.get("wheels", {}).items():
            require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]+-none-any\.whl", name)
                    and DIGEST.fullmatch(digest), "Invalid pure dependency wheel pin.")
    return data["community"]


@dataclass(frozen=True)
class Limits:
    timeout: int = 300
    initialization: int = 180
    storage_mb: int = 3200
    log_mb: int = 4
    memory_mb: int = 2400
    concurrency: int = 1

    def __post_init__(self):
        for (key, value), (low, high) in zip(asdict(self).items(), (
            (10, 1800), (30, 900), (512, 8192), (1, 4), (1024, 4096), (1, 2)
        ), strict=True):
            require(type(value) is int and low <= value <= high, f"{key} must be between {low} and {high}.")
        require(self.concurrency * (self.memory_mb + 960) <= 7200, "Reduce the simultaneous memory budget.")


def private(folder, create=False):
    if create:
        folder.mkdir(mode=0o700, exist_ok=True)
    require(folder.is_dir() and folder.resolve() == folder and not folder.is_symlink(),
            "A private unredirected project directory is required.")
    if folder.name != ".eoc":
        info = folder.stat()
        require(not info.st_mode & 0o077 and info.st_uid == os.getuid(), "Expected an owner-only runtime directory.")
    return folder


def storage(project, create=False):
    require(os.name == "posix", "Runtime storage requires POSIX ownership checks.")
    root = project.resolve(strict=True)
    return private(private(root / ".eoc", create) / "runtime", create)


def save(path, value):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            json.dump(value, file, sort_keys=True, allow_nan=False, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def read(path):
    info = path.lstat()
    require(os.name == "posix" and info.st_uid == os.getuid()
            and stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not info.st_mode & 0o077
            and info.st_size <= 16 * 1024**2, "Unsafe runtime evidence file.")
    return json.loads(path.read_bytes())


def names(identifier):
    require(isinstance(identifier, str) and RUN_ID.fullmatch(identifier), "Invalid matrix run ID.")
    project = "eoc11c_" + identifier
    return project, project + "_db"


def _key(project):
    return hashlib.sha256(str(project.resolve()).encode()).hexdigest()


def history(project):
    if not (project / ".eoc/runtime").exists():
        return []
    folder = storage(project)
    rows = []
    for path in sorted(folder.glob("*.json")):
        names(path.stem)
        entry = read(path)
        require(entry["id"] == path.stem and entry["project"] == _key(project), "Foreign runtime evidence.")
        rows.append(entry)
    return sorted(rows, key=lambda row: (row["started"], row["id"]))


@contextmanager
def lease(folder, identifier):
    require(os.name == "posix", "Runtime leases require POSIX support.")
    import fcntl

    names(identifier)
    fd = os.open(folder / (identifier + ".lock"), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeBlocked("The matrix run is still active.") from exc
        yield
    finally:
        os.close(fd)


def images(row):
    require(sys.platform in ("darwin", "linux"), "Matrix execution requires a local POSIX Docker host.")
    require(row.get("image"), "No reviewed image for this series.")
    docker = runner._docker()
    server = runner._probe(docker + ["version", "--format", "{{.Server.Version}}"]).decode().strip()
    compose = runner._probe(docker + ["compose", "version", "--short"]).decode().strip()
    result = {"docker": server, "compose": compose, "host_cpu": platform.machine(), "host_os": platform.system(),
              "host_python": platform.python_version(), "runner": "local-docker-v1", "build": VERSION,
              "dependency_image_series": row.get("dependency_image_series", row["series"])}
    for label, image in (("odoo", row["image"]), ("postgres", runner.POSTGRES_IMAGE)):
        output = runner._probe(docker + ["image", "inspect", image, "--format", "{{.Id}} {{.Os}} {{.Architecture}}"])
        image_id, system, arch = output.decode().strip().split()
        require(re.fullmatch("sha256:[a-f0-9]{64}", image_id) and system == "linux", "Invalid image identity.")
        result[label] = {"image": image, "id": image_id, "os": system, "architecture": arch}
    host = {"aarch64": "arm64", "x86_64": "amd64"}.get(platform.machine(), platform.machine())
    result["cpu_mode"] = "native ISA in Docker" if host == result["odoo"]["architecture"] else "cross-architecture"
    return result


def _size(directory):
    return sum(f.stat().st_size for f in directory.rglob("*") if f.is_file() and not f.is_symlink())


def source_archive(sources, row):
    require(sources and row.get("archive_sha256"), "An approved Community archive is required.")
    path = sources.resolve(strict=True) / row["series"] / "community.tar.gz"
    require(path.is_file() and path.resolve() == path and path.stat().st_size < 520_000_000,
            "Provide a regular pinned Community archive for this version.")
    return path


def dependencies(sources, row, work=None):
    result = {}
    for name, digest in row.get("wheels", {}).items():
        path = sources.resolve(strict=True) / "wheels" / name
        require(path.resolve() == path and path.is_file() and path.stat().st_size < 8_000_000,
                "Provide the reviewed dependency wheel under SOURCES/wheels.")
        content = path.read_bytes()
        require(hashlib.sha256(content).hexdigest() == digest, "Dependency digest mismatch.")
        if work:
            (work / "wheels").mkdir(exist_ok=True)
            (work / "wheels" / name).write_bytes(content)
        result[name] = digest
    return result


def inspect_source(source, row):
    observed = detect(source)
    require(observed["status"] == "RESOLVED" and observed["detected_source"] == [row["series"]]
            and observed["edition"] == "community" and not observed["enterprise_source"],
            "Staged Community discovery disagrees with the registry.")
    results = {key: observed[key] for key in ("status", "detected_source", "confidence_basis",
                                              "source_layout", "edition", "enterprise_source")}
    for catalog, section in (("sources", "sources"), ("migration-samples", "samples")):
        data = json.loads((resource_root() / "versions" / (catalog + ".json")).read_bytes())
        sample = data[section][row["series"]]
        require(sample["revision"] == row["revision"] and sample["files"], "Wrong source sample pin.")
        for name, expected in sample["files"].items():
            path = source / name
            require(path.resolve().is_relative_to(source) and path.is_file()
                    and hashlib.sha256(path.read_bytes()).hexdigest() == expected, "Source sample mismatch.")
        results[catalog] = len(sample["files"])
    return results


def stage_archive(sources, row, work, limits):
    path = source_archive(sources, row)
    require(shutil.disk_usage(work).free > (limits.storage_mb + 256) * 1024**2, "Insufficient staging space.")
    staged = work / "input.tar.gz"
    shutil.copyfile(path, staged)
    with staged.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    require(actual == row["archive_sha256"], "Archive digest differs from the reviewed revision.")
    require(row.get("source_bytes", 1_400_000_000) + staged.stat().st_size <= limits.storage_mb * 1024**2,
            "Source exceeds staging budget.")
    source = work / "source"
    source.mkdir()
    prefix = "odoo-" + row["revision"] + "/"
    runner._probe([runner._command("tar"), "-xzf", str(staged), "-C", str(source), "--strip-components", "1",
                   *(prefix + name for name in ("odoo", "addons", "odoo-bin", "requirements.txt", "debian/control"))],
                  timeout=limits.initialization)
    staged.unlink()
    for name in ("odoo/release.py", "requirements.txt", "debian/control", "odoo/tools/config.py",
                 "odoo/cli/shell.py", "odoo/cli/server.py"):
        require(hashlib.sha256((source / name).read_bytes()).hexdigest() == row["references"][name],
                "Archive and independently reviewed source do not agree.")
    require(not (source / "addons" / MODULE).exists(), "Collision with the evaluation addon.")
    total = _size(source)
    require(total <= limits.storage_mb * 1024**2, "Staged source exceeds disk budget.")
    return {"archive_sha256": actual, "source_bytes": total, "archive_bytes": path.stat().st_size,
            "staging_peak_payload_bytes": total + path.stat().st_size, "revision": row["revision"],
            "discovery": inspect_source(source, row),
            "requirements_sha256": row["references"]["requirements.txt"], "origin": "verified public archive"}


def configuration(row, owner, database, password, limits, browser=False):
    labels = {"eoc.runner.owner": owner}
    base = {"labels": labels, "pull_policy": "never", "networks": ["private"],
            "logging": {"driver": "json-file", "options": {"max-size": f"{limits.log_mb}m", "max-file": "1"}}}
    db = {**base, "image": runner.POSTGRES_IMAGE, "mem_limit": "960m",
          "environment": {"POSTGRES_USER": "eoc_qa", "POSTGRES_PASSWORD": password, "POSTGRES_DB": "postgres"},
          "healthcheck": {"test": ["CMD", "pg_isready", "-U", "eoc_qa", "-d", "postgres"],
                          "interval": "1s", "timeout": "3s", "retries": 40},
          "volumes": ["database:/var/lib/postgresql/data"]}
    odoo = {**base, "image": row["image"], "mem_limit": f"{limits.memory_mb}m", "cpus": 2, "pids_limit": 256,
            "cap_drop": ["ALL"], "security_opt": ["no-new-privileges:true"], "read_only": True,
            "tmpfs": ["/tmp:size=384m"], "environment": {"PYTHONDONTWRITEBYTECODE": "1"},
            "entrypoint": ["/usr/bin/python3", "/opt/community/odoo-bin"],
            "volumes": ["./source:/opt/community:ro", "./empty:/usr/lib/python3/dist-packages/odoo:ro",
                        "./addons:/mnt/extra-addons:ro", "./odoo.conf:/etc/eoc.conf:ro", "filestore:/var/lib/odoo"]}
    if browser:
        odoo.update(command=["-c", "/etc/eoc.conf", "-d", database])
    if row.get("wheels"):
        odoo["volumes"].append("./wheels:/opt/wheels:ro")
        odoo["environment"]["PYTHONPATH"] = ":".join("/opt/wheels/" + name for name in row["wheels"])
    return {"services": {"db": db, "odoo": odoo}, "networks": {"private": {"internal": True, "labels": labels}},
            "volumes": {key: {"labels": labels} for key in ("database", "filestore")}}


def cleanup(project, identifier, *, authorized):
    require(authorized is True, "Explicit disposable cleanup authorization is required.")
    name, db = names(identifier)
    folder = storage(project)
    with lease(folder, identifier):
        receipt = folder / (identifier + ".json")
        data = read(receipt)
        require(data["id"] == identifier and data["project"] == _key(project) and data["database"] == db,
                "Run identity or project mismatch.")
        return _cleanup(folder, data, name)


def _cleanup(folder, data, name):
    started = time.monotonic()
    identifier = data["id"]
    require(name == data["compose_project"] == names(identifier)[0] and data["owner"] == "matrix-" + identifier
            and type(data.get("docker_authorized", False)) is bool,
            "Refusing an inconsistent owner identity.")
    work = folder / identifier
    if work.exists() or work.is_symlink():
        private(work)
        require(read(work / "owned.json") == {"owner": data["owner"], "project": data["project"]},
                "Missing workspace ownership marker.")
    before, after = {}, {}
    if data.get("docker_authorized"):
        docker = runner._docker()
        owner = data["owner"]
        before = runner._read_owned(docker, name, owner)
        for kind, ls, remove in (("containers", ["ps", "-a"], ["rm", "-f"]),
                                 ("networks", ["network", "ls"], ["network", "rm"]),
                                 ("volumes", ["volume", "ls"], ["volume", "rm"])):
            flags = ["--no-trunc"] if kind != "volumes" else []
            query = docker + [*ls, "-q", *flags, "--filter", f"label=com.docker.compose.project={name}"]
            ids = runner._probe(query).decode().split()
            owned = runner._probe(query + ["--filter", f"label=eoc.runner.owner={owner}"]).decode().split()
            require(set(ids) == set(owned) and len(ids) == before[kind]
                    and all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", item) for item in ids),
                    "Resource owner changed during cleanup.")
            for item in ids:
                runner._probe(docker + remove + [item], timeout=40)
        after = runner._read_owned(docker, name, owner)
        require(not any(after.values()), "Incomplete cleanup. Keep the run receipt for recovery.")
    if work.exists() or work.is_symlink():
        private(work)
        require(read(work / "owned.json") == {"owner": data["owner"], "project": data["project"]},
                "Missing workspace ownership marker.")
        shutil.rmtree(work)
    data["cleanup"] = {"status": "PASS", "before": before, "after": after, "workspace_removed": not work.exists(),
                       "seconds": round(time.monotonic() - started, 3)}
    if data["status"] == "RUNNING":
        data["status"] = "INTERRUPTED"
    save(folder / (identifier + ".json"), data)
    return data["cleanup"]


class Environment:
    """One synthetic database. Only this module builds the Compose operations."""

    def __init__(self, project, row, limits, browser):
        self.folder = storage(project, create=True)
        identifier = secrets.token_hex(16)
        self.name, database = names(identifier)
        self.version = row["series"]
        self.row = row
        self.limits = limits
        self.browser = browser
        self.password = secrets.token_hex(28)
        self.work = self.folder / identifier
        self.receipt = self.folder / (identifier + ".json")
        self.data = {"project": _key(project), "id": identifier, "owner": "matrix-" + identifier,
                     "database": database, "compose_project": self.name, "edition": "community", "product": VERSION,
                     "version": self.version, "expected_revision": row["revision"], "revision": None,
                     "started": utc_now(), "status": "RUNNING", "limits": asdict(limits), "steps": [],
                     "stages": {}, "authorization": "explicit disposable matrix only", "cleanup": {"status": "NOT_RUN"}}
        self.compose_hash = None

    def persist(self):
        save(self.receipt, self.data)

    def run(self, label, args, *, stdin=None, timeout=None):
        require(hashlib.sha256((self.work / "compose.json").read_bytes()).hexdigest() == self.compose_hash,
                "The generated Compose profile changed.")
        require(not (self.work / ".env").exists(), "Unexpected environment file.")
        cmd = runner._compose(self.work, self.name) + args
        try:
            output = runner._step(self.work, self.data["steps"], self.password, label, cmd,
                                  stdin=stdin, timeout=timeout or self.limits.timeout,
                                  log_limit=self.limits.log_mb * 1024**2)
        finally:
            self.persist()
        require(len(output.encode()) <= self.limits.log_mb * 1024**2, "Log exceeds the configured evidence limit.")
        return output

    def prepare(self, sources):
        self.data["identity"] = images(self.row)
        self.data["image_id"] = self.data["identity"]["odoo"]["id"]
        require(not any(runner._read_owned(runner._docker(), self.name, self.data["owner"]).values()),
                "Matrix namespace already exists.")
        self.work.mkdir(mode=0o700)
        save(self.work / "owned.json", {"owner": self.data["owner"], "project": self.data["project"]})
        self.data["source"] = stage_archive(sources, self.row, self.work, self.limits)
        self.data["identity"]["dependency_wheels"] = dependencies(sources, self.row, self.work)
        self.data["revision"] = self.row["revision"]
        (self.work / "empty").mkdir()
        self.data["fixtures"] = {}
        for number in (1, 2):
            addon = build(self.work / f"v{number}", self.version, number)
            self.data["fixtures"][str(number)] = {
                "module": MODULE, "version": module_version(self.version, number),
                **runner._validate_addon(addon), **inventory(addon)}
        self.activate(1)
        db = self.data["database"]
        config = ("[options]\ndb_host = db\ndb_user = eoc_qa\ndb_port = 5432\n"
                  f"db_password = {self.password}\nadmin_passwd = {secrets.token_hex(32)}\n"
                  "addons_path = /opt/community/odoo/addons,/opt/community/addons,/mnt/extra-addons\n"
                  "data_dir = /var/lib/odoo\nmax_cron_threads = 0\nlist_db = False\n"
                  f"dbfilter = ^{db}$\n")
        path = self.work / "odoo.conf"
        path.write_text(config)
        path.chmod(0o644)
        compose = self.work / "compose.json"
        save(compose, configuration(self.row, self.data["owner"], db, self.password, self.limits, self.browser))
        self.compose_hash = hashlib.sha256(compose.read_bytes()).hexdigest()
        self.data["docker_authorized"] = True
        self.persist()

    def activate(self, number):
        current = self.work / "addons"
        if current.exists():
            current.rename(self.work / "previous")
        (self.work / f"v{number}").rename(current)
        self.verify(number)

    def verify(self, number):
        require(inventory(self.work / "addons" / MODULE)["sha256"] == self.data["fixtures"][str(number)]["sha256"],
                "Fixture bytes changed after review.")

    def database(self):
        require(names(self.data["id"]) == (self.name, self.data["database"]), "Invalid test database identity.")
        self.run("database-up", ["up", "-d", "--wait", "--wait-timeout", str(self.limits.initialization), "db"],
                 timeout=self.limits.initialization)
        query = ["exec", "-T", "db", "psql", "-U", "eoc_qa", "-d", "postgres", "-At", "-v", "ON_ERROR_STOP=1", "-c"]
        version = self.run("pg-version", query + ["SHOW server_version"], timeout=25).strip()
        require(int(version.split(".")[0]) >= self.row["postgres_min"], "PostgreSQL is below the reviewed minimum.")
        db = self.data["database"]
        count = self.run("empty-db", query + [f"SELECT count(*) FROM pg_database WHERE datname = '{db}'"])
        require(count.strip() == "0", "The test database name was already present.")
        self.run("create-db", ["exec", "-T", "db", "createdb", "-U", "eoc_qa", "-T", "template0", db])
        self.data["identity"]["postgres_version"] = version
        return {"status": "PASS", "version": version, "fresh": True}

    def runtime_identity(self):
        script = """import hashlib,json,sys,platform,subprocess,importlib.util,shutil
sys.path.insert(0,'/opt/community')
import odoo.release
p=odoo.release.__file__
modules = ['psycopg2','lxml.etree','werkzeug','babel','PIL','pytz','dateutil','requests']
for name in modules: importlib.import_module(name)
overlays = {name: importlib.import_module(name).__file__ for name in ('werkzeug', 'decorator')
            if importlib.util.find_spec(name)}
libs = subprocess.check_output(['dpkg-query','-W',
    'libpq5','libxml2','libxslt1.1','python3-psycopg2','python3-lxml','python3-werkzeug']).decode().splitlines()
print('EOC_ID '+json.dumps(dict(release=p, version=odoo.release.series, python=platform.python_version(),
    imports=modules, libraries=libs, overlays=overlays, wkhtmltopdf=bool(shutil.which('wkhtmltopdf')),
    architecture=platform.machine(), digest=hashlib.sha256(open(p,'rb').read()).hexdigest())))
"""
        raw = self.run("runtime-proof", ["run", "--rm", "--no-deps", "-T", "--entrypoint", "/usr/bin/python3",
                                         "odoo", "-"], stdin=script.encode())
        identity = marker(raw, "EOC_ID ")
        for wheel in self.row.get("wheels", {}):
            module = wheel.split("-", 1)[0].lower()
            require(identity["overlays"][module].startswith("/opt/wheels/" + wheel + "/"),
                    "Runtime selected another dependency.")
        require(identity["release"] == "/opt/community/odoo/release.py" and identity["version"] == self.version
                and identity["digest"] == self.row["references"]["odoo/release.py"], "Runtime source mismatch.")
        require(tuple(map(int, identity["python"].split(".")[:2])) >= tuple(map(int, self.row["python_min"].split("."))),
                "Python version is below the target minimum.")
        self.data["identity"].update(identity)
        return {"status": "PASS", **identity}

    def odoo(self, label, args, *, shell=None):
        require(names(self.data["id"]) == (self.name, self.data["database"]), "Invalid test database identity.")
        options = ["-c", "/etc/eoc.conf", "-d", self.data["database"], "--no-http", self.row["no_demo"]]
        raw = self.run(label, ["run", "--rm", "--no-deps", "-T", "--entrypoint", "/usr/bin/python3", "odoo",
                               "-c", MEASURE, *(["shell"] if shell else []), *options, *args],
                       stdin=shell.encode() if shell else None)
        peak = re.findall(r"^EOC_PEAK (\d+)$", raw, re.MULTILINE)
        if peak:
            self.data["steps"][-1]["peak_memory_bytes"] = int(peak[-1])
        return raw

    def finish(self):
        return _cleanup(self.folder, self.data, self.name)


def marker(text, prefix="EOC_PROBE "):
    matches = [line[len(prefix):] for line in text.splitlines() if line.startswith(prefix)]
    if len(matches) != 1:
        raise RuntimeFailure("Expected exactly one structured observation.")
    try:
        result = json.loads(matches[0])
    except ValueError as exc:
        raise RuntimeFailure("Malformed runtime evidence.") from exc
    if not isinstance(result, dict):
        raise RuntimeFailure("Missing result fields.")
    return result
