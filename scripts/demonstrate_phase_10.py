"""Exercise a received bundle and a controlled upgrade. No development checkout imports."""

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def size(path):
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file() and not p.is_symlink())


def prepare(project):
    addon = project / "custom-addons/purchase"
    addon.mkdir(parents=True)
    (project / "AGENTS.md").write_text("Keep the existing developer instructions.\n")
    (project / ".gitignore").write_text("local-preferences/\n")
    (addon / "__manifest__.py").write_text('{"name":"Synthetic Purchase","depends":["base"]}')
    (addon / "__init__.py").write_text("from . import order\n")
    (addon / "order.py").write_text(
        "from odoo import fields, models\nclass Purchase(models.Model):\n"
        "    _name = 'purchase.order'\n    amount_total = fields.Monetary()\n")
    (project / "lesson.json").write_text(json.dumps({
        "schema_version": 1, "type": "engineering_lesson", "scope": "project",
        "versions": ["20.0"], "editions": ["community"], "title": "Purchase approval boundary",
        "problem": "Equality may be omitted.", "resolution": "Exercise the equality case for each company.",
        "summary": "Verify purchase approval at equality.", "evidence": [{"origin": "project", "path": "AGENTS.md"}],
    }))
    return {p.relative_to(project).as_posix(): digest(p.read_bytes()) for p in project.rglob("*") if p.is_file()}


def demo(folder, base, update, house):
    project, app = folder / "Odoo project", folder / "EOC app"
    original = prepare(project)
    env = {"PATH": os.defpath, "HOME": str(folder), "EOC_PYTHON": sys.executable, "LC_ALL": "C.UTF-8",
           "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull, "PYTHONNOUSERSITE": "1"}
    executable = app / "bin/eoc"
    events, elapsed = [], {}

    def call(label, *args, bootstrap=False):
        cmd = [str(base / "install.sh" if bootstrap else executable), *map(str, args), "--json"]
        started = perf_counter()
        job = subprocess.run(cmd, env=env, cwd=project, capture_output=True, timeout=240, check=False)
        elapsed[label] = round((perf_counter() - started) * 1000, 3)
        if job.returncode:
            raise RuntimeError(f"{label} exited {job.returncode}. Check local dependencies and configuration.")
        data = json.loads(job.stdout)
        public = []
        for word in cmd:
            for path, token in ((base, "$BUNDLE"), (app, "$APP"), (project, "$PROJECT"),
                                (house, "$WHEELS"), (update, "$UPDATE")):
                word = word.replace(str(path), token)
            public.append(word)
        selected = ("version", "status", "changed", "state", "profile", "primary", "workflow", "tools", "protocol",
                    "blocking", "target", "index_state", "project_id", "id", "external_writes", "health")
        fields = {key: data[key] for key in selected if key in data and isinstance(data[key], (str, bool, int))}
        events.append({"step": label, "argv": public, "exit": job.returncode, "ms": elapsed[label],
                       "stdout_sha256": digest(job.stdout), "summary": fields})
        return data

    install = ("--install-root", app, "--profile", "full", "--wheelhouse", house, "--offline", "--non-interactive")
    first = call("install", *install, bootstrap=True)
    require(first["health"] == "PASS" and os.access(executable, os.X_OK), "Missing healthy installed CLI")
    current = call("cold_cli", "version")["version"]
    for i in range(5):
        require(call(f"warm_cli_{i}", "version")["version"] == current, "Unstable CLI identity")
    manifest = json.loads((app / "installation.json").read_text())
    python = Path(manifest["python"])
    require(python.is_relative_to(app), "Installed Python outside the managed application")
    probe = subprocess.check_output([python, "-I", "-B", "-c",
                                     "import eoc;print(eoc.__file__)"], cwd=project, env=env, text=True)
    require(Path(probe.strip()).resolve().is_relative_to(app), "Unexpected source tree import")
    installed_bytes = size(app)
    doctor = call("doctor", "doctor", "--offline")
    require(doctor["status"] == "PASS", "Health failure")
    options = ("init", "--profile", "full", "--mcp", "local", "--git", "ignore", "--non-interactive")
    settings = call("init", *options)
    require("custom" in settings["source_types"], "No detected custom addons")
    detected = call("detect", "source", "detect")
    require(detected["sources"], "No detected project sources")
    require(call("index", "scan")["state"] == "CURRENT", "Missing fresh index")
    find = call("discover", "discover", "purchase approval")
    require(find["knowledge"] and find["candidates"], "No purchase feature evidence")
    events[-1]["summary"].update(candidates=len(find["candidates"]), knowledge=len(find["knowledge"]))
    skill = call("skill", "skills", "select", "purchase approval", "--skill", "odoo-source-discovery",
                 "--task", "discovery")
    require(skill["primary"] == "odoo-source-discovery", "Unexpected skill")
    role = call("agent", "agents", "select", "Implement Python ORM model for purchase.order approval",
                "--task", "backend")
    require(role["primary"] == "odoo-backend-developer", "Unexpected role")
    packet = call("context", "context", "build", "--task", "discovery", "--query", "purchase approval",
                  "--include-source", "--include-skills", "--budget", "16000")
    require(packet["source_evidence"] and packet["mandatory_rules"], "Missing scoped context")
    events[-1]["summary"]["source_evidence"] = True
    session = call("mcp", "mcp", "test", "--transport", "stdio")
    require(session["calls"].get("eoc_knowledge_search") == "PASS" and session["tools"] > 4, "SDK probe failed")
    quality = call("quality", "quality", "check", "--profile", "FAST", "--module", "purchase")
    require(not quality["blocking"], "Unexpected blocking finding")
    events[-1]["summary"]["warnings"] = [r["check_id"] for r in quality["results"] if r["status"] == "WARNING"]
    require(call("plan", "workflows", "plan", "purchase approval")["status"] == "PLANNED", "No plan")
    uid = call("memory_add", "memory", "add", "--input", "lesson.json")["id"]
    for action in ("review", "approve", "activate"):
        call("memory_" + action, "memory", action, uid, "--actor", "fixture-reviewer", "--reason", "Synthetic test")
    found = call("memory_recall", "memory", "search", "purchase")
    require([item["id"] for item in found["selected"]] == [uid], "Unexpected memory recall")
    events[-1]["summary"]["selected"] = [uid]
    before = {name: digest((project / name).read_bytes()) for name in (".eoc/project.yaml", ".eoc/local.yaml",
              ".eoc/memory.sqlite3", ".eoc/source.sqlite3", ".eoc/quality.sqlite3", ".gitignore")}
    require(not call("reinstall", *install, bootstrap=True)["changed"], "Repeated installation changed state")
    call("repeat_init", *options)
    call("update_preview", "update", "--dry-run", "--from", update, "--wheelhouse", house)
    upgraded = call("update", "update", "--from", update, "--wheelhouse", house, "--non-interactive")
    require(upgraded["previous_version"] == current and upgraded["version"] != current, "Upgrade did not activate")
    require(call("upgraded_cli", "version")["version"] == upgraded["version"], "Incorrect upgraded version")
    call("rollback_preview", "rollback", "--dry-run")
    require(call("rollback", "rollback", "--to", current)["version"] == current, "Rollback did not activate")
    require(call("restored_cli", "version")["version"] == current, "Incorrect restored version")
    require(all(digest((project / name).read_bytes()) == sha for name, sha in before.items()), "Project changed")
    final_doctor = call("final_doctor", "doctor", "--offline")
    require(final_doctor["status"] == "PASS", "Unexpected project health failure")
    call("detach", "project", "detach", "--non-interactive")
    call("uninstall_preview", "uninstall", "--dry-run")
    call("uninstall", "uninstall", "--yes")
    require(not executable.exists() and not (project / ".eoc/project.yaml").exists(), "Incomplete removal")
    for name, sha in {**original, **{n: v for n, v in before.items() if n.endswith(".sqlite3")}}.items():
        require(digest((project / name).read_bytes()) == sha, "Developer files or private evidence changed")
    metrics = {k: v for k, v in elapsed.items() if k in ("install", "cold_cli", "doctor", "init", "index",
                                                         "update", "rollback", "uninstall", "mcp")}
    metrics["warm_cli_median"] = statistics.median(elapsed[f"warm_cli_{i}"] for i in range(5))
    metrics["mcp_ready"] = round(session["timing"]["ready_ms"], 3)
    return {"status": "PASS", "scope": "Synthetic project and local release files, no development tree import",
            "interpreter": platform.python_version(), "os": platform.system(), "architecture": platform.machine(),
            "bundle_manifest_sha256": digest((base / "release.json").read_bytes()),
            "upgrade_manifest_sha256": digest((update / "release.json").read_bytes()),
            "installed_bytes": installed_bytes, "ms": metrics, "doctor": final_doctor,
            "max_child_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss *
            (1 if sys.platform == "darwin" else 1024), "project_original_hashes_preserved": original,
            "update_and_rollback_hashes_preserved": before, "project_databases_retained": True,
            "uninstalled": True, "calls": events}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("bundle", "upgrade", "wheelhouse"):
        parser.add_argument("--" + option, required=True, type=Path)
    opts = parser.parse_args()
    with TemporaryDirectory() as tmp:
        outcome = demo(Path(tmp).resolve(), opts.bundle.resolve(), opts.upgrade.resolve(), opts.wheelhouse.resolve())
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
