"""Build offline platform kits, exercise their local releases, or inspect an untrusted receipt."""

import argparse
import hashlib
import importlib.util
import json
import math
import os
import platform
import re
import sqlite3
import struct
import subprocess
import zipfile
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
PROBE = "validate_phase_11c_platform.py"
TARGETS = {"windows-amd64": "Windows", "linux-x86_64": "Linux", "macos-intel": "Darwin"}
ARCHES = {"amd64", "x86_64"}
EXPECTED_TIMES = frozenset({
    "install", "initial_startup", "initial_doctor", "init", "scan", "memory_add", "memory_review", "memory_approve",
    "memory_activate", "workflow", "update_preview", "update", "current_startup", "current_doctor", "warm_startup",
    "platform_doctor", "current_init", "source_detect", "discovery", "skill", "agent", "context", "memory_recall",
    "repair_preview", "repair", "repaired_startup", "repaired_doctor", "rollback_preview", "rollback",
    "restored_startup", "restored_doctor", "uninstall_preview", "uninstall",
})
CHECKS = {"sqlite_contention", "atomic_replace", "lifecycle_contention", "workdir_removed"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load_module(path):
    spec = importlib.util.spec_from_file_location("platform_probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def unique(items):
    result = {}
    for key, value in items:
        require(key not in result, "Duplicate JSON field.")
        result[key] = value
    return result


def read(path):
    require(not path.is_symlink() and path.is_file(), "Invalid receipt file.")
    with path.open("rb") as stream:
        payload = stream.read(65537)
    require(len(payload) <= 65536, "Oversized receipt.")
    data = json.loads(payload, object_pairs_hook=unique)
    require(isinstance(data, dict), "Expected a JSON object.")
    return data, hashlib.sha256(payload).hexdigest()


def emit(output, record):
    payload = json.dumps(record, allow_nan=False, sort_keys=True, indent=2) + "\n"
    if output:
        with output.open("x", encoding="utf-8") as writer:
            writer.write(payload)
    print(payload, end="")


def build(previous, current, output):
    probe = load_module(ROOT / PROBE)
    files = {PROBE: (ROOT / PROBE).read_bytes(), Path(__file__).name: Path(__file__).read_bytes(),
             "README.md": (ROOT.parent / "docs/phase-11c1-platform.md").read_bytes()}
    for prefix, folder, version in (("previous", previous, probe.PREVIOUS), ("current", current, probe.CURRENT)):
        folder = folder.resolve(strict=True)
        release = probe.review(folder, version)
        for name in (*release["files"], "release.json"):
            files[f"{prefix}/{name}"] = (folder / name).read_bytes()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    archives = {}
    for target in TARGETS:
        wrapper = "validate.ps1" if target == "windows-amd64" else "validate.sh"
        members = {**files, wrapper: (ROOT / ("phase_11c1_" + wrapper)).read_bytes(),
                   "target.json": json.dumps({"target": target}).encode()}
        members["SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(payload).hexdigest()}  {name}\n"
                                          for name, payload in sorted(members.items())).encode()
        path = output / f"eoc-{probe.CURRENT}-{target}-validation.zip"
        with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as archive:
            for name, content in sorted(members.items()):
                archive.writestr(name, content)
        with zipfile.ZipFile(path) as archive:
            require(archive.testzip() is None and all(archive.read(k) == v for k, v in members.items()),
                    "Kit verification failed.")
        archives[path.name] = probe.digest(path)
    return {"status": "PASS", "scope": "Kit assembly only", "native": "NOT_RUN", "archives": archives}


def diagnostics():
    system = platform.system()
    facts = {"system": system, "machine": platform.machine().lower(), "python": platform.python_version(),
             "implementation": platform.python_implementation(), "sqlite": sqlite3.sqlite_version,
             "bits": struct.calcsize("P") * 8, "wsl": "microsoft" in platform.release().lower(),
             "container_marker": any(Path(path).exists() for path in ("/.dockerenv", "/run/.containerenv")),
             "native_cpu_hint": False}
    if system == "Windows":
        cpu = os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE", "")
        facts["native_cpu_hint"] = cpu.lower() in ARCHES
    elif system == "Darwin":
        vendor = subprocess.run(["/usr/sbin/sysctl", "-n", "machdep.cpu.vendor"], timeout=5,
                                capture_output=True, check=False)
        facts["native_cpu_hint"] = vendor.returncode == 0 and vendor.stdout.strip() == b"GenuineIntel"
    elif system == "Linux":
        with Path("/proc/cpuinfo").open("rb") as info:
            facts["native_cpu_hint"] = bool(re.search(rb"(?m)^vendor_id\s*:", info.read(8192)))
    return facts


def compatible(target, host):
    return (target in TARGETS and host.get("system") == TARGETS[target] and host.get("machine") in ARCHES
            and host.get("implementation") == "CPython" and host.get("bits") == 64
            and re.fullmatch(r"3\.(?:1[1-9]|[2-9][0-9])\.[0-9]+", str(host.get("python")))
            and re.fullmatch(r"\d+\.\d+\.\d+", str(host.get("sqlite")))
            and host.get("native_cpu_hint") is True and host.get("wsl") is False
            and host.get("container_marker") is False)


def filesystem_probe(folder, support):
    # Keep test files outside the two unpacked releases and the managed generation.
    before, after = folder / "new state", folder / "old state"
    before.write_bytes(b"new")
    after.write_bytes(b"old")
    os.replace(before, after)
    require(after.read_bytes() == b"new" and not before.exists(), "Replacement failed.")
    ledger = folder / "lock.sqlite3"
    with closing(sqlite3.connect(ledger, timeout=0)) as first, closing(sqlite3.connect(ledger, timeout=0)) as second:
        first.execute("BEGIN IMMEDIATE")
        try:
            second.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            require(exc.sqlite_errorcode == sqlite3.SQLITE_BUSY, "Unexpected SQLite error.")
        else:
            raise ValueError("A competing writer succeeded.")
        first.rollback()
        second.execute("BEGIN IMMEDIATE")
        second.rollback()
    if os.name == "nt":
        with support.windows_lock(folder):
            try:
                with support.windows_lock(folder):
                    raise ValueError("Unexpected second writer.")
            except (FileExistsError, PermissionError):
                pass
        with support.windows_lock(folder):
            pass
        require(not (folder / ".eoc-lifecycle.lock").exists(), "Lock not removed.")
    else:
        import fcntl

        with after.open("rb") as first, after.open("rb") as second:
            fcntl.flock(first, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                raise ValueError("Unexpected second writer.")
            fcntl.flock(first, fcntl.LOCK_UN)
            fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)


def run_kit(confirm):
    probe = load_module(ROOT / PROBE)
    config, _ = read(ROOT / "target.json")
    target = config["target"]
    current, previous = ROOT / "current", ROOT / "previous"
    data = probe.review(current, probe.CURRENT)
    old = probe.review(previous, probe.PREVIOUS)
    details = diagnostics()
    result = {"schema": 1, "target": target, "host": details, "confirmed_native": confirm,
              "qualification": "UNVERIFIED", "status": "BLOCKED", "previous": old["version"],
              "current": data["version"], "wheel_sha256": data["files"][data["wheel"]],
              "previous_wheel_sha256": old["files"][old["wheel"]], "probe_sha256": probe.digest(ROOT / PROBE),
              "driver_sha256": probe.digest(Path(__file__)), "checks": dict.fromkeys(CHECKS, "NOT_RUN")}
    if not confirm or not compatible(target, details):
        result["phase"] = "host"
        return result
    workspace = None
    try:
        result["phase"] = "filesystem"
        with TemporaryDirectory(prefix="eoc-") as tmp:
            workspace = Path(tmp).resolve()
            filesystem_probe(workspace, load_module(current / "platform_support.py"))
            result["checks"].update(sqlite_contention="PASS", lifecycle_contention="PASS", atomic_replace="PASS")
            result["phase"] = "lifecycle"
            result["probe"] = probe.exercise(workspace, current, previous)
            result["phase"] = "cleanup"
        result["checks"]["workdir_removed"] = "FAIL" if workspace.exists() else "PASS"
        result.update(status="PASS" if not workspace.exists() else "FAIL", phase="complete")
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError) as exc:
        result.update(status="FAIL", error=type(exc).__name__)
        if workspace is not None:
            result["checks"]["workdir_removed"] = "FAIL" if workspace.exists() else "PASS"
    return result


def inspect_receipt(path, wheel, target):
    """Validate returned evidence against a reviewed local build. Never execute imported content."""
    probe = load_module(ROOT / PROBE)
    data, receipt_digest = read(path)
    require(type(data.get("schema")) is int and data["schema"] == 1 and data.get("target") == target,
            "Invalid schema or target.")
    require(wheel.name == f"everything_odoo_code-{probe.CURRENT}-py3-none-any.whl"
            and not wheel.is_symlink() and wheel.is_file(), "Expected the reviewed candidate wheel.")
    pins = {"current": probe.CURRENT, "previous": probe.PREVIOUS, "previous_wheel_sha256": probe.PINS[probe.PREVIOUS],
            "wheel_sha256": probe.digest(wheel)}
    require(all(data.get(k) == v for k, v in pins.items()) and data.get("probe_sha256") == probe.digest(ROOT / PROBE)
            and data.get("driver_sha256") == probe.digest(Path(__file__)), "Different build or validation scripts.")
    status = data.get("status")
    require(status in ("PASS", "BLOCKED", "FAIL") and data.get("qualification") == "UNVERIFIED",
            "Invalid qualification or status.")
    if status == "PASS":
        host, result = data.get("host"), data.get("probe")
        require(isinstance(host, dict) and data.get("confirmed_native") is True and compatible(target, host),
                "Incompatible or unattested platform.")
        require(data.get("checks") == dict.fromkeys(CHECKS, "PASS") and data.get("phase") == "complete",
                "Incomplete filesystem checks or cleanup.")
        require(isinstance(result, dict) and all(result.get(k) == v for k, v in pins.items())
                and result.get("system") == host["system"] and str(result.get("architecture")).lower() == host["machine"]
                and result.get("python") == host["python"] and result.get("sqlite") == host["sqlite"],
                "Inconsistent platform observations.")
        times = result.get("ms")
        preserved = result.get("project_files_preserved")
        require(isinstance(times, dict) and set(times) == EXPECTED_TIMES
                and all(type(v) in (int, float) and 0 <= v <= 600_000 and math.isfinite(v) for v in times.values())
                and type(preserved) is int and preserved > 0 and result.get("mcp_stdio") == "NOT_RUN"
                and all(result.get(k) == "PASS" for k in ("status", "update", "rollback", "uninstall",
                                                          "memory_source_workflow", "repair")),
                "Incomplete lifecycle evidence.")
    return {"status": status, "target": target, "receipt_sha256": receipt_digest, **pins,
            "qualification": "UNVERIFIED", "scope": "Unsigned local receipt. Review the host independently."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    package = commands.add_parser("build")
    for name in ("previous", "current", "output"):
        package.add_argument("--" + name, type=Path, required=True)
    run = commands.add_parser("run")
    run.add_argument("--confirm-native", action="store_true")
    run.add_argument("--output", type=Path, required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--target", choices=tuple(TARGETS), required=True)
    inspect.add_argument("--wheel", type=Path, required=True)
    inspect.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "build":
            result = build(args.previous, args.current, args.output)
        elif args.operation == "run":
            require(not args.output.exists() and not args.output.is_symlink(), "Choose a fresh result path.")
            result = run_kit(args.confirm_native)
        else:
            result = inspect_receipt(args.receipt, args.wheel, args.target)
        emit(args.output if args.operation == "run" else None, result)
    except (KeyError, TypeError, ValueError, OSError, RecursionError, subprocess.SubprocessError) as exc:
        emit(None, {"status": "BLOCKED", "error": type(exc).__name__, "scope": "Invalid input or unavailable kit."})
        return 2
    return {"PASS": 0, "BLOCKED": 3, "FAIL": 1}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
