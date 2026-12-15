"""Probe trusted, local, unpacked EOC kits in a disposable, offline project."""

import argparse
import hashlib
import json
import os
import platform
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

PREVIOUS = "0.2.0a3"
CURRENT = "0.2.0a4"
PINS = {
    "0.2.0a1": "cc778cbc5821cac46eb03b123c9a372443770c3b6f062b42c735025c66a2b1b1",
    PREVIOUS: "18c0dbebb7062c4c80cd08a7f0dfd2f2c5f46fe384ddf647aa6d86d4ebef2433",
    "0.2.0a2": "16cc0f24161db4ce740ea245ea0cf5676ba12d09e385dc4ed852f25672a7256e",
}
WINDOWS = os.name == "nt"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def review(kit, version):
    manifest = kit / "release.json"
    require(manifest.resolve() == manifest and manifest.is_file() and manifest.stat().st_size < 100_000,
            "Expected a local release manifest.")
    data = json.loads(manifest.read_bytes())
    if version is None:
        version = data["version"]
        require(version in (CURRENT, PREVIOUS), "Unsupported platform rehearsal target.")
    require(data["name"] == "everything-odoo-code" and data["version"] == version and data["test_only"] is False,
            "Expected a local non-fixture release.")
    require(data["wheel"] == f"everything_odoo_code-{version}-py3-none-any.whl", "Unexpected wheel name.")
    for name, expected in data["files"].items():
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name) and name.lower() != "release.json",
                "Invalid bundle filename.")
        path = kit / name
        require(path.resolve() == path and path.is_relative_to(kit) and path.is_file()
                and digest(path) == expected, "Release content mismatch.")
    require({"bootstrap.py", "install.ps1", data["wheel"]} <= data["files"].keys(), "Incomplete kit.")
    if version in PINS:
        require(data["files"][data["wheel"]] == PINS[version], "Unexpected historical wheel.")
    if version != "0.2.0a1":
        require("platform_support.py" in data["files"], "Missing portable bootstrap dependency.")
    return data


def prepare(project):
    addon = project / "custom-addons/purchase"
    addon.mkdir(parents=True)
    (project / "AGENTS.md").write_text("Keep synthetic project instructions.\n", encoding="utf-8")
    (project / ".gitignore").write_text("local-notes/\n", encoding="utf-8")
    (addon / "__manifest__.py").write_text('{"name":"Synthetic Purchase","depends":["base"]}', encoding="utf-8")
    (addon / "__init__.py").write_text("from . import order\n", encoding="utf-8")
    (addon / "order.py").write_text(
        "from odoo import fields, models\nclass Purchase(models.Model):\n"
        "    _name = 'purchase.order'\n    amount_total = fields.Monetary()\n", encoding="utf-8")
    (project / "lesson.json").write_text(json.dumps({
        "schema_version": 1, "type": "engineering_lesson", "scope": "project",
        "versions": ["20.0"], "editions": ["community"], "title": "Purchase approval boundary",
        "problem": "An equality case was omitted.", "resolution": "Test each company at its threshold.",
        "summary": "Verify purchase approval at equality.", "evidence": [{"origin": "project", "path": "AGENTS.md"}],
    }), encoding="utf-8")
    (project / "task.json").write_text(json.dumps({"objective": "Review purchase approval.", "task": "functional"}), encoding="utf-8")


def fingerprint(project):
    return {p.relative_to(project).as_posix(): digest(p) for p in project.rglob("*") if p.is_file()}


def logical_bytes(directory):
    return sum(p.stat().st_size for p in directory.rglob("*") if not p.is_symlink() and p.is_file())


def child_peak_bytes():
    if platform.system() not in {"Darwin", "Linux"}:
        return None
    import resource

    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def exercise(folder, current, previous=None, wheelhouse=None):
    started = perf_counter()
    new = review(current, None)
    version = new["version"]
    predecessor = PREVIOUS if version == CURRENT else "0.2.0a2"
    old = review(previous, predecessor) if previous else None
    require(not old or old["schemas"] == new["schemas"], "Migration is outside this probe.")
    home = folder / "EOC \u1019"
    project, app = home / "Odoo project", home / "Managed app"
    prepare(project)
    interpreter = str(Path(sys._base_executable).resolve())
    env = {"HOME": str(home), "USERPROFILE": str(home), "PATH": os.defpath, "PYTHONUTF8": "1",
           "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull, "PYTHONNOUSERSITE": "1",
           "EOC_PYTHON": interpreter, "TEMP": str(home), "TMP": str(home), "TMPDIR": str(home)}
    if WINDOWS:
        for key in ("SystemRoot", "WINDIR", "PATHEXT", "COMSPEC"):
            if key in os.environ:
                env[key] = os.environ[key]
        system = Path(env["SystemRoot"]) / "System32"
        env.update(PATH=str(system), LOCALAPPDATA=str(home), APPDATA=str(home))
    launcher = app / ("bin/eoc.cmd" if WINDOWS else "bin/eoc")
    receipt = app / "installation.json"
    elapsed = {}

    def call(label, *args, bootstrap=None):
        command = [launcher]
        if bootstrap:
            if WINDOWS:
                command = [system / "WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-NonInteractive",
                           "-File", bootstrap / "install.ps1"]
            else:
                command = [interpreter, "-I", "-B", "-X", "utf8", bootstrap / "bootstrap.py"]
            args = (*args, "--from", bootstrap, "--install-root", app, "--offline", "--non-interactive")
            if wheelhouse:
                args = (*args, "--wheelhouse", wheelhouse)
        start = perf_counter()
        proc = subprocess.run([*command, *args, "--json"], cwd=project, env=env, capture_output=True, timeout=300,
                              check=False)
        elapsed[label] = round(1000 * (perf_counter() - start), 3)
        require(proc.returncode == 0, f"Local operation {label} failed with exit {proc.returncode}.")
        return json.loads(proc.stdout)

    def state():
        return json.loads(receipt.read_bytes())

    def confirm(label, kit):
        installed = state()
        entry = installed["generations"][installed["active"]]
        require(installed["install_id"] == initial["install_id"] and entry["wheel_sha256"] == kit["files"][kit["wheel"]],
                "Incorrect managed identity.")
        require(call(label + "_startup", "version")["version"] == kit["version"], "Unexpected active CLI.")
        require(call(label + "_doctor", "doctor", "--offline")["status"] == "PASS", "Unhealthy installation.")

    profile = "full" if wheelhouse else "developer"
    initial = call("install", "install", "--profile", profile, bootstrap=previous or current)
    require(initial["health"] == "PASS", "Installation failed.")
    original = state()
    confirm("initial", old or new)
    prefs = app / "preferences"
    prefs.write_bytes(b"Preserve private user settings.\n")
    options = ("init", "--profile", profile, "--git", "ignore", "--non-interactive")
    if wheelhouse:
        options = (*options, "--mcp", "local")
    init = call("init", *options)
    require("custom" in init["source_types"], "Missing synthetic addon root.")
    require(call("scan", "scan")["state"] == "CURRENT", "Source indexing failed.")
    lesson = call("memory_add", "memory", "add", "--input", "lesson.json")
    for action in ("review", "approve", "activate"):
        call("memory_" + action, "memory", action, lesson["id"], "--actor", "fixture-reviewer",
             "--reason", "Synthetic local test")
    workflow = call("workflow", "workflows", "run", "existing-feature-discovery", "--mode", "plan",
                    "--input", "task.json")
    require(workflow["state"] == "PLANNED" and workflow["project_id"] == lesson["project_id"] == init["project_id"],
            "Mismatched project identity.")
    before = fingerprint(project)
    for name, table in (("workflows", "events"), ("memory", "memories")):
        url = (project / ".eoc" / f"{name}.sqlite3").as_uri()
        with closing(sqlite3.connect(url + "?mode=ro&immutable=1", uri=True)) as db:
            require(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0, "Empty local ledger.")
    require(".eoc/source.sqlite3" in before, "Missing source index.")

    def preserved():
        require(prefs.read_bytes() == b"Preserve private user settings.\n", "User settings changed.")
        require(before == fingerprint(project), "Project files changed.")

    if old:
        preview = call("update_preview", "update", "--check", bootstrap=current)
        require(preview["target"] == version and state() == original, "Unexpected update preview.")
        change = call("update", "update", bootstrap=current)
        require(change["previous_version"] == predecessor and state()["active"] != original["active"], "No upgrade.")
        preserved()
    confirm("current", new)
    active = state()
    active_bytes = logical_bytes(app / "generations" / active["active"])
    managed_bytes = logical_bytes(app)
    require(call("warm_startup", "version")["version"] == version, "Unstable CLI version.")
    require(call("platform_doctor", "platform", "doctor")["status"] == "PASS", "Platform diagnostics failed.")
    require(call("current_init", *options)["project_id"] == init["project_id"], "Project identity changed.")
    require(call("source_detect", "source", "detect")["sources"], "Missing source.")
    found = call("discovery", "discover", "purchase approval")
    require(found["candidates"] and found["knowledge"], "No source or knowledge evidence.")
    skill = call("skill", "skills", "select", "purchase approval", "--skill", "odoo-source-discovery",
                 "--task", "discovery")
    require(skill["primary"] == "odoo-source-discovery", "Unexpected skill.")
    role = call("agent", "agents", "select", "Implement Python ORM model for purchase.order approval",
                "--task", "backend")
    require(role["primary"] == "odoo-backend-developer", "Unexpected agent.")
    packet = call("context", "context", "build", "--task", "discovery", "--query", "purchase approval",
                  "--include-source", "--include-skills", "--budget", "16000")
    require(packet["source_evidence"] and packet["mandatory_rules"], "Missing active rules or evidence.")
    recalled = call("memory_recall", "memory", "search", "purchase")
    require([m["id"] for m in recalled["selected"]] == [lesson["id"]], "Missing activated lesson.")
    if wheelhouse:
        session = call("mcp_stdio", "mcp", "test", "--transport", "stdio")
        require(session["calls"].get("eoc_knowledge_search") == "PASS", "MCP round trip failed.")
    preserved()
    sampled_bytes = logical_bytes(folder)
    entry = active["generations"][active["active"]]
    name = next(n for n in entry["managed_files"] if "/eoc/_data/rules/" in n and n.endswith(".md"))
    resource = app / "generations" / active["active"] / name
    resource.unlink()
    require(call("repair_preview", "repair", "--dry-run")["restore"] == 1 and not resource.exists(),
            "Repair preview failed.")
    call("repair", "repair", "--non-interactive")
    require(digest(resource) == entry["managed_files"][name] and state() == active, "Repair restored incorrect bytes.")
    confirm("repaired", new)
    preserved()
    if old:
        call("rollback_preview", "rollback", "--to", predecessor, "--dry-run")
        require(state() == active, "Rollback preview wrote state.")
        call("rollback", "rollback", "--to", predecessor)
        require(state()["active"] == original["active"], "Wrong generation after rollback.")
        confirm("restored", old)
        preserved()
    call("uninstall_preview", "uninstall", "--dry-run")
    require(receipt.exists() and launcher.exists(), "Uninstall preview removed the application.")
    call("uninstall", "uninstall", "--yes", "--non-interactive")
    require(not receipt.exists() and not launcher.exists() and not (app / "generations").exists(),
            "Incomplete application removal.")
    preserved()
    return {"status": "PASS", "scope": "Executed probes only, disposable local kit and synthetic project",
            "system": platform.system(), "architecture": platform.machine(), "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version, "ms": elapsed, "current": version, "previous": predecessor if old else None,
            "previous_wheel_sha256": old["files"][old["wheel"]] if old else None,
            "active_generation_bytes": active_bytes, "managed_bytes_including_retained": managed_bytes,
            "sampled_temp_bytes_before_repair": sampled_bytes, "max_child_rss_bytes": child_peak_bytes(),
            "elapsed_seconds": round(perf_counter() - started, 3),
            "wheel_sha256": new["files"][new["wheel"]], "project_files_preserved": len(before),
            "memory_source_workflow": "PASS", "repair": "PASS", "uninstall": "PASS",
            "update": "PASS" if old else "NOT_RUN", "rollback": "PASS" if old else "NOT_RUN",
            "mcp_stdio": "PASS" if wheelhouse else "NOT_RUN"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", type=Path, required=True, help="Reviewed current bundle (a3 or archived a2)")
    parser.add_argument("--previous", type=Path, help="Immediate predecessor for upgrade and rollback")
    parser.add_argument("--wheelhouse", type=Path, help="Reviewed local SDK wheels for the probe platform")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="eoc11c-") as directory:
        result = exercise(Path(directory).resolve(), args.current.resolve(strict=True),
                          args.previous and args.previous.resolve(strict=True),
                          args.wheelhouse and args.wheelhouse.resolve(strict=True))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
