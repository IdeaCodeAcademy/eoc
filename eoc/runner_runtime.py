"""Fixed local diagnostics and Docker execution for the public Odoo 20.0 test pin."""

import ast
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path

from .runner_contract import CHECKS, PINNED_COMMUNITY_REVISION, inventory
from .workflow_store import utc_now

ODOO_IMAGE = "odoo@sha256:d6055b1c76fab523e9e441c8ce89d8392c634a18f28f604ad4b4d89c9dcff11b"
POSTGRES_IMAGE = "postgres@sha256:a0aa83bb6b608d6d3471e79745b6be0fd25f09d1ae6a2ad87bb4b0074816ffbf"
IMAGE_REFS = {"odoo_image": ODOO_IMAGE, "postgres_image": POSTGRES_IMAGE}
NATIVE_MODULE = "eoc_demo_asset_register"
NATIVE_SNAPSHOT = "bca1d628f7fc4199849daceb1e15aae8d676479011862876dd24a73676536d1c"
ORACLES = {
    "oracle.py": "faa8e4463170b45e2a7f581419a51acacd0ffa61326f5d90090c26c1f3fe29a0",
    "concurrency.py": "cad53f7d081bc9778a8a8aab5f835dae5962b29a4d18630eda4d613154b8b10e",
}
HOST_PATH = "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"
LOG_LIMIT = 4 * 1024 * 1024
PINNED_TREE_SHA256 = "4ba1604a19705fc9c283d6a42d45ab30e12cfbffdecece1d3b54b258eca76dc1"


class RuntimeBlocked(ValueError):
    """The local target could not be proven safe and available."""


class RuntimeFailure(ValueError):
    """A fixed local runtime step failed or lacked the required observation."""

    def __init__(self, message, *, check=None, test=None):
        super().__init__(message)
        self.check = check
        self.test = test


def outcome(status, reason=None):
    return {
        "status": status, "checks": dict.fromkeys(sorted(CHECKS), "NOT_RUN"), "test_counts": {}, "steps": [],
        "environment": {"runner_id": "local-docker-v1"}, "evidence": {"reason": reason} if reason else {},
    }


def _command(executable):
    for directory in HOST_PATH.split(":"):
        candidate = Path(directory) / executable
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    raise RuntimeBlocked(f"Local {executable} executable is unavailable")


def _environment():
    return {"PATH": HOST_PATH, "HOME": str(Path.home()), "LANG": "C", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0"}


def _probe(argv, *, timeout=12):
    try:
        result = subprocess.run(argv, capture_output=True, env=_environment(), timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeBlocked("Local infrastructure did not answer its fixed preflight probe") from error
    if result.returncode:
        raise RuntimeBlocked("Local infrastructure did not satisfy a fixed preflight probe")
    return result.stdout


def _docker():
    executable = _command("docker")
    for socket in (Path.home() / ".docker" / "run" / "docker.sock", Path("/var/run/docker.sock")):
        if socket.is_socket():
            return [executable, "--host", f"unix://{socket}"]
    raise RuntimeBlocked("An expected local Unix Docker socket is unavailable")


def preflight():
    docker = _docker()
    server = _probe(docker + ["version", "--format", "{{.Server.Version}}"]).decode().strip()
    compose = _probe(docker + ["compose", "version", "--short"]).decode().strip()
    for version in (server, compose):
        if not re.fullmatch(r"v?\d+\.\d+\.\d+[-+._a-zA-Z0-9]*", version):
            raise RuntimeBlocked("Docker daemon or Compose version could not be identified")
    for image in IMAGE_REFS.values():
        image_id = _probe(docker + ["image", "inspect", image, "--format", "{{.Id}}"]).decode().strip()
        if not re.fullmatch("sha256:[a-f0-9]{64}", image_id):
            raise RuntimeBlocked("Image cache does not resolve a required pinned image")
    return {"runner_id": "local-docker-v1", "docker_server": server, "docker_compose": compose,
            "transport": "local-unix", "source_revision": PINNED_COMMUNITY_REVISION, **IMAGE_REFS}


def _source_entries(git_checkout):
    pin = PINNED_COMMUNITY_REVISION
    argv = [_command("git"), "-C", str(git_checkout)]
    resolved = _probe(argv + ["rev-parse", "--verify", f"{pin}^{{commit}}"]).decode().strip()
    if resolved != pin:
        raise RuntimeBlocked("The reviewed public Odoo commit is unavailable in the local Git cache")
    content = _probe(argv + ["ls-tree", "-rz", pin, "--", "odoo", "addons", "odoo-bin"], timeout=30)
    if hashlib.sha256(content).hexdigest() != PINNED_TREE_SHA256:
        raise RuntimeBlocked("Public Git inventory digest differs from the reviewed source pin")
    entries = {}
    for line in content.rstrip(b"\0").split(b"\0"):
        parts, raw_path = line.split(b"\t", 1)
        mode, kind, sha = parts.decode("ascii").split()
        path = Path(os.fsdecode(raw_path))
        if (kind != "blob" or mode not in {"100644", "100755", "120000"} or not re.fullmatch(r"[0-9a-f]{40}", sha)
                or path.is_absolute() or ".." in path.parts or path.parts[0] not in {"odoo", "addons", "odoo-bin"}):
            raise RuntimeBlocked("Unexpected object in the pinned public source tree")
        entries[path] = (mode, sha)
    if Path("odoo-bin") not in entries or len(entries) != 51_140:
        raise RuntimeBlocked("Pinned source blob inventory is incomplete")
    return entries


def stage_source(source, checkout, staged):
    """Stage only verified bytes from the explicitly approved public source."""
    if source.is_symlink() or not source.is_dir():
        raise RuntimeBlocked("Reviewed public source path is unavailable")
    expected = _source_entries(checkout)
    staged.mkdir(mode=0o755)
    for relative, (mode, expected_sha) in expected.items():
        origin = source / relative
        if any(parent.is_symlink() for parent in origin.parents if parent.is_relative_to(source)):
            raise RuntimeBlocked("Pinned source contains a redirected parent directory")
        info = origin.lstat()
        destination = staged / relative
        if mode == "120000":
            if not stat.S_ISLNK(info.st_mode):
                raise RuntimeBlocked("Source symlink mode differs from pinned Git")
            link = origin.readlink()
            if link.is_absolute() or not (destination.parent / link).resolve().is_relative_to(staged):
                raise RuntimeBlocked("Source symlink leaves the pinned source snapshot")
            data = os.fsencode(link)
        else:
            if not stat.S_ISREG(info.st_mode) or bool(info.st_mode & 0o111) != (mode == "100755"):
                raise RuntimeBlocked("Source file mode differs from pinned Git")
            descriptor = os.open(origin, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(descriptor, "rb") as handle:
                current = os.fstat(handle.fileno())
                if (info.st_dev, info.st_ino) != (current.st_dev, current.st_ino) or not stat.S_ISREG(current.st_mode):
                    raise RuntimeBlocked("Source file changed while checking Git identity")
                data = handle.read(64 * 1024 * 1024 + 1)
        git_hash = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if git_hash != expected_sha:
            raise RuntimeBlocked("Source contents differ from the approved public Git commit")
        destination.parent.mkdir(parents=True, exist_ok=True)
        if mode == "120000":
            destination.symlink_to(link)
        else:
            with destination.open("xb") as handle:
                handle.write(data)
            destination.chmod(0o755 if mode == "100755" else 0o644)
    return {"status": "PASS", "source_revision": PINNED_COMMUNITY_REVISION,
            "git_blobs_and_modes": len(expected), "tree_inventory_sha256": PINNED_TREE_SHA256, "tree_roots": ["addons", "odoo", "odoo-bin"]}


def _validate_addon(path):
    try:
        manifest = ast.literal_eval((path / "__manifest__.py").read_text())
        for file in path.rglob("*.py"):
            ast.parse(file.read_bytes(), filename=file.relative_to(path).as_posix())
    except (OSError, SyntaxError, ValueError, MemoryError, RecursionError) as error:
        raise RuntimeFailure("Addon manifest or Python syntax did not validate") from error
    if not isinstance(manifest, dict) or manifest.get("installable", True) is not True:
        raise RuntimeFailure("Addon manifest must declare an installable dictionary")
    if not isinstance(manifest.get("name"), str) or not manifest["name"].strip():
        raise RuntimeFailure("Addon manifest does not declare a name")
    return {"manifest": "literal-dictionary", "python_files": len(list(path.rglob("*.py"))),
            "file_count": len(inventory(path)["files"])}


def _read_owned(docker, project, request_id):
    commands = {"containers": ["ps", "-a"], "networks": ["network", "ls"], "volumes": ["volume", "ls"]}
    by_owner = {}
    for kind, command in commands.items():
        direct = set(_probe(docker + command + ["-q", "--filter", f"name={project}"]).decode().split())
        base = docker + command + ["-q", "--filter", f"label=com.docker.compose.project={project}"]
        listing = set(_probe(base).decode().split())
        owned = set(_probe(base + ["--filter", f"label=eoc.runner.owner={request_id}"]).decode().split())
        if listing != owned or not direct.issubset(owned):
            raise RuntimeBlocked("Refusing to mutate a Compose project with resources that the runner does not own")
        by_owner[kind] = len(owned)
    return by_owner


def _names(request, authorization):
    suffix = authorization.get("namespace", request["request_id"][7:])
    if not isinstance(suffix, str) or not re.fullmatch(r"[a-f0-9]{32}", suffix):
        raise RuntimeBlocked("Unrecognized runner-owned namespace")
    return f"eoc7_{suffix}", f"eoc7_{suffix}_db"


def _compose(directory, project):
    return _docker() + ["compose", "--project-directory", str(directory), "--file", str(directory / "compose.json"),
                        "--env-file", os.devnull, "--project-name", project]


def _write_configuration(directory, request, password):
    labels = {"eoc.runner.owner": request["request_id"]}
    (directory / "no-packaged-odoo").mkdir(mode=0o755)
    options = directory / "odoo.conf"
    options.write_text(
        "[options]\n"
        f"db_host = db\ndb_port = 5432\ndb_user = eoc_qa\ndb_password = {password}\n"
        "addons_path = /opt/community/odoo/addons,/opt/community/addons,/mnt/native-addons\n"
        "data_dir = /var/lib/odoo\nhttp_enable = False\nmax_cron_threads = 0\nlist_db = False\n"
    )
    options.chmod(0o644)
    config = {
        "services": {
            "db": {
                "image": POSTGRES_IMAGE, "pull_policy": "never", "labels": labels, "mem_limit": "960m",
                "environment": {"POSTGRES_USER": "eoc_qa", "POSTGRES_PASSWORD": password, "POSTGRES_DB": "postgres"},
                "healthcheck": {"test": ["CMD", "pg_isready", "-U", "eoc_qa", "-d", "postgres"],
                                "interval": "1s", "timeout": "3s", "retries": 30},
                "volumes": ["database:/var/lib/postgresql/data"], "networks": ["isolated"],
            },
            "odoo": {
                "image": ODOO_IMAGE, "pull_policy": "never", "labels": labels, "cap_drop": ["ALL"],
                "security_opt": ["no-new-privileges:true"], "mem_limit": "2400m", "pids_limit": 256,
                "entrypoint": ["/opt/community/odoo-bin"], "read_only": True, "tmpfs": ["/tmp"],
                "environment": {"PYTHONDONTWRITEBYTECODE": "1"},
                "volumes": [
                    "./source:/opt/community:ro", "./no-packaged-odoo:/usr/lib/python3/dist-packages/odoo:ro",
                    "./addons:/mnt/native-addons:ro", "./odoo.conf:/etc/eoc-odoo.conf:ro", "filestore:/var/lib/odoo",
                ],
                "networks": ["isolated"],
            },
        },
        "networks": {"isolated": {"internal": True, "labels": labels}},
        "volumes": {"database": {"labels": labels}, "filestore": {"labels": labels}},
    }
    compose = directory / "compose.json"
    with compose.open("x") as handle:
        json.dump(config, handle)
    compose.chmod(0o600)


def discard_snapshot(directory):
    for name in ("source", "addons", "no-packaged-odoo"):
        path = directory / name
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
    for name in ("odoo.conf", "compose.json"):
        (directory / name).unlink(missing_ok=True)


def cleanup(directory, request, authorization):
    """Reconcile from the trusted claim and the daemon's ownership labels."""
    marker = directory / "compose.owned"
    if not marker.is_file() or marker.read_text() != request["request_digest"]:
        discard_snapshot(directory)
        return {"status": "NOT_RUN", "reason": "No Docker ownership claim was registered"}
    try:
        docker = _docker()
        project, _ = _names(request, authorization)
        before = _read_owned(docker, project, request["request_id"])
        if any(before.values()):
            _probe(_compose(directory, project) + ["down", "--volumes", "--remove-orphans", "--timeout", "5"], timeout=50)
        remaining = _read_owned(docker, project, request["request_id"])
        if not any(remaining.values()):
            discard_snapshot(directory)
            return {"status": "PASS", "before": before, "resources_remaining": 0}
    except (OSError, ValueError):
        return {"status": "BLOCKED", "reason": "Unable to verify and reconcile all owned Docker resources"}
    return {"status": "FAIL", "resources_remaining": sum(remaining.values())}


def _test_observation(log, module):
    counts = re.findall(r"(\d+) failed, (\d+) error\(s\) of (\d+) tests", log)
    methods = sorted(set(re.findall(
        rf"(?<!\S)odoo\.addons\.{re.escape(module)}\.tests(?:\.\w+)*: Starting ([^\.\s]+\.[a-zA-Z0-9_]+)", log
    )))
    failures, errors, total = (max([int(row[index]) for row in counts], default=0) for index in range(3))
    failed_methods = sorted(set(re.findall(r"(?:^|: )(?:FAIL|ERROR): ([a-zA-Z0-9_.]+)", log, flags=re.MULTILINE)))
    return {"native_methods": len(methods), "total": max(total, len(methods)), "failures": failures,
            "errors": errors, "named_methods": methods, "failed_methods": failed_methods,
            "summary_observed": bool(counts and total >= len(methods))}


def _summary(log, module):
    observed = _test_observation(log, module)
    if not observed["summary_observed"] or not observed["native_methods"]:
        raise RuntimeFailure("Successful process did not prove execution of named native addon tests", test=observed)
    if observed["failures"] or observed["errors"] or observed["failed_methods"]:
        raise RuntimeFailure("Native addon test evidence did not finish cleanly", test=observed)
    return observed


def _step(directory, steps, password, label, argv, *, stdin=None, timeout=270, test_module=None, log_limit=LOG_LIMIT):
    if not 1 <= log_limit <= LOG_LIMIT:
        raise RuntimeBlocked("Invalid local log limit.")
    started = utc_now()
    beginning = time.monotonic()
    # Drain continuously so a verbose child cannot fill the staging volume.
    buffer = bytearray()
    read_fd, write_fd = os.pipe()

    def collect():
        with os.fdopen(read_fd, "rb") as stream:
            while chunk := stream.read(65536):
                if len(buffer) <= log_limit:
                    buffer.extend(chunk[:log_limit + 1 - len(buffer)])

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    try:
        try:
            process = subprocess.run(argv, input=stdin, stdout=write_fd, stderr=subprocess.STDOUT, cwd=directory,
                                     env=_environment(), timeout=timeout, check=False)
            code = process.returncode
        except subprocess.TimeoutExpired:
            code = 124
    finally:
        os.close(write_fd)
        reader.join(timeout=3)
    if reader.is_alive():
        raise RuntimeFailure("Local log collector did not finish.")
    output = bytes(buffer)
    if len(output) > log_limit:
        output = output[:log_limit]
        code = code or 125
    scrubbed = output.replace(password.encode(), b"<disposable-db-password>").replace(
        os.fsencode(directory), b"<private-runner-directory>")
    log = directory / f"{label}.log"
    with log.open("xb") as handle:
        handle.write(scrubbed)
    steps.append({"operation": label, "exit_code": code, "log_sha256": hashlib.sha256(scrubbed).hexdigest(),
                  "started_at": started, "duration_seconds": round(time.monotonic() - beginning, 3)})
    decoded = scrubbed.decode("utf-8", errors="replace")
    if code:
        observed = _test_observation(decoded, test_module) if test_module else None
        raise RuntimeFailure(f"Fixed operation {label} exited with status {code}", test=observed)
    return decoded


def _oracle_scripts(root, database):
    paths = root / "examples" / "phase-6-1-native-qa"
    snippets = {}
    for name, expected in ORACLES.items():
        content = (paths / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise RuntimeBlocked("Registered synthetic database oracle changed since review")
        snippets[name] = content.replace(b"eoc_p61f_asset_", database.encode("ascii"))
    return snippets


def _assert_populated_snapshot(before):
    if type(before.get("asset_count")) is not int or before["asset_count"] <= 0 or not before.get("snapshot"):
        raise RuntimeFailure("Native persistence oracle did not load nonempty pre-upgrade data")


def _compare_upgrade_snapshots(before, after):
    if before["snapshot"] != after.get("snapshot") or before["asset_count"] != after.get("asset_count"):
        raise RuntimeFailure("Post-upgrade data differed from the nonempty synthetic snapshot")
    canonical = json.dumps(before["snapshot"], sort_keys=True, separators=(",", ":")).encode()
    return {"asset_count": before["asset_count"], "snapshot_sha256": hashlib.sha256(canonical).hexdigest()}


def _native(root, directory, request, authorization, result, confirm):
    checks, evidence, counts = result["checks"], result["evidence"], result["test_counts"]
    module, operation = request["module"], request["operation"]
    if operation in {"run_concurrency_tests", "verify_data_persistence"} and (
        module != NATIVE_MODULE or request["module_sha256"] != NATIVE_SNAPSHOT
    ):
        raise RuntimeBlocked("The selected operation requires the registered reviewed native QA addon snapshot")
    source, checkout = (Path(item["path"]) for item in authorization["source"])
    evidence["source_verification"] = stage_source(source, checkout, directory / "source")
    if any((directory / "source" / base / module).exists() for base in ("addons", "odoo/addons")):
        raise RuntimeBlocked("Candidate addon name collides with a module in the verified public source")
    project, database = _names(request, authorization)
    result["environment"] = {**preflight(), "compose_project": project, "database": database, "host_ports": [],
                             "network": "isolated-internal", "edition": "community", "version": "20.0"}
    checks["environment_preflight"] = "PASS"
    owner = request["request_id"]
    if any(_read_owned(_docker(), project, owner).values()):
        raise RuntimeBlocked("Disposable Compose project name already has local resources")
    scripts = _oracle_scripts(root, database) if operation in {"run_concurrency_tests", "verify_data_persistence"} else {}
    if scripts:
        evidence["oracle_scripts"] = {name: hashlib.sha256(content).hexdigest() for name, content in scripts.items()}
    password = secrets.token_urlsafe(32)
    _write_configuration(directory, request, password)
    confirm()
    (directory / "compose.owned").write_text(request["request_digest"])
    compose = _compose(directory, project)

    def run(label, arguments, **options):
        return _step(directory, result["steps"], password, label, compose + arguments, **options)

    options = ["-c", "/etc/eoc-odoo.conf", "--no-http", "--max-cron-threads=0", "--without-demo", "-d", database]
    container = ["run", "--rm", "--no-deps", "-T"]

    def shell(label, script, mode, marker):
        log = run(label, container + ["-e", f"EOC_QA_OPER={mode}", "-e", f"EOC_QA_DB_NAME={database}", "odoo",
                   "shell", *options], stdin=scripts[script], timeout=155)
        matches = [line[len(marker) + 1:] for line in log.splitlines() if line.startswith(marker + "=")]
        if len(matches) != 1:
            raise RuntimeFailure(f"{label} did not emit a unique structured observation")
        details = json.loads(matches[0])
        if not isinstance(details, dict):
            raise RuntimeFailure(f"{label} did not emit observation fields")
        return details

    run("database-service", ["up", "-d", "--wait", "db"], timeout=45)
    query = ["exec", "-T", "db", "psql", "-X", "-tA", "-U", "eoc_qa", "-d", "postgres",
             "--no-password", "-v", "ON_ERROR_STOP=1", "-c"]
    result["environment"]["postgres_version"] = run("database-version", query + ["SHOW server_version"],
                                                    timeout=25).strip()
    fresh = run("assert-empty-database", query + [f"SELECT count(*) FROM pg_database WHERE datname = '{database}'"],
                timeout=25).strip()
    if fresh != "0":
        raise RuntimeFailure("Disposable database was not empty before installation")
    args = ["--stop-after-init", "-i", module]
    if operation != "clean_install":
        args.extend(["--test-tags", f"/{module}"])
    try:
        log = run("clean-install", container + ["odoo", *options, *args],
                  test_module=module if operation != "clean_install" else None)
        if f"odoo.modules.loading: Module {module} loaded " not in log:
            raise RuntimeFailure("Successful process did not prove installation of the requested candidate")
        checks["clean_install"] = "PASS"
        if operation == "clean_install":
            return
        counts["install"] = _summary(log, module)
        checks["run_module_tests"] = "PASS"
    except RuntimeFailure as error:
        if error.test is not None:
            counts["install"] = error.test
        error.check = "run_module_tests" if error.test else "clean_install"
        raise
    if operation == "verify_data_persistence":
        business = shell("business-direct-orm", "oracle.py", "business", "EOC_QA_EVIDENCE")
        if business.get("status") != "PASS" or "company_isolated_search" not in business.get("allowed", []):
            raise RuntimeFailure("Native business oracle did not verify ordinary-user company isolation")
        evidence["business"] = business
        checks["multi_company"] = "PASS"
    if operation in {"run_concurrency_tests", "verify_data_persistence"}:
        concurrency = shell("concurrency", "concurrency.py", "concurrency", "EOC_CONCURRENCY_EVIDENCE")
        if concurrency.get("status") != "PASS":
            raise RuntimeFailure("Native concurrency oracle did not pass")
        evidence["concurrency"] = concurrency
        checks["concurrency"] = "PASS"
    before = None
    if operation == "verify_data_persistence":
        before = shell("snapshot-before-upgrade", "oracle.py", "seed", "EOC_QA_EVIDENCE")
        _assert_populated_snapshot(before)
    if operation in {"module_upgrade", "verify_data_persistence"}:
        try:
            log = run("module-upgrade", container + ["odoo", *options, "--stop-after-init", "-u", module,
                                                      "--test-tags", f"/{module}"], test_module=module)
            if f"odoo.modules.loading: Module {module} loaded " not in log:
                raise RuntimeFailure("Successful process did not prove upgrade of the requested candidate")
            counts["upgrade"] = _summary(log, module)
            checks["module_upgrade"] = "PASS"
        except RuntimeFailure as error:
            if error.test is not None:
                counts["upgrade"] = error.test
            error.check = "module_upgrade"
            raise
    if before:
        after = shell("snapshot-after-upgrade", "oracle.py", "after", "EOC_QA_EVIDENCE")
        evidence["persistence"] = _compare_upgrade_snapshots(before, after)
        checks["data_persistence"] = "PASS"


def execute(root, directory, request, authorization, *, confirm=lambda: None):
    result = outcome("BLOCKED")
    operation = request["operation"]
    try:
        addon = directory / "addons" / request["module"]
        result["evidence"]["module_validation"] = _validate_addon(addon)
        result["checks"]["module_validation"] = "PASS"
        if operation == "environment_preflight":
            result["environment"] = preflight()
            result["checks"]["environment_preflight"] = "PASS"
        elif operation != "validate_module":
            _native(root, directory, request, authorization, result, confirm)
        if inventory(addon)["sha256"] != request["module_sha256"]:
            raise RuntimeFailure("Runtime addon snapshot changed during validation")
        result["status"] = "PASS"
    except RuntimeFailure as error:
        result.update(status="FAIL")
        if error.check:
            result["checks"][error.check] = "FAIL"
        result["evidence"]["reason"] = str(error)
    except (RuntimeBlocked, OSError, ValueError) as error:
        result["evidence"]["reason"] = str(error) if isinstance(error, RuntimeBlocked) else "Local runtime evidence unavailable"
    finally:
        if operation not in {"validate_module", "environment_preflight"}:
            try:
                owned = cleanup(directory, request, authorization)
            except OSError:
                owned = {"status": "BLOCKED", "reason": "Unable to dispose of the private source snapshot"}
            result["evidence"]["cleanup"] = owned
            if owned["status"] != "PASS" and result["status"] == "PASS":
                result["status"] = "FAIL"
        else:
            try:
                discard_snapshot(directory)
            except OSError:
                result["status"] = "BLOCKED"
                result["evidence"]["reason"] = "Unable to dispose of the private addon snapshot"
    return result
