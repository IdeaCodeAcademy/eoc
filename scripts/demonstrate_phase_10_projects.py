"""Exercise one installed CLI across three disposable, synthetic Odoo project boundaries."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

DATABASES = ("source.sqlite3", "workflows.sqlite3", "memory.sqlite3")
SETTINGS = ("project.yaml", "local.yaml", "installation.json", "project-files.json")
VERSIONS = {"A": "20.0", "B": "20.0", "C": "19.0"}


def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(project, names):
    folder = project / ".eoc"
    def path(key):
        if key == "source.sqlite3" and not (folder / key).exists():
            match, = folder.glob("source-*.sqlite3")
            return match
        return folder / key

    return {key: sha(path(key).read_bytes()) for key in names}


def write(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")


def fixture(home, key, version):
    project = home / f"Project {key}"
    project.mkdir()
    core = home / "separate community" if key == "B" else project / "odoo"
    write(core, "odoo/release.py", f"version_info = ({version.split('.')[0]}, 0, 0)\n")
    name = "sample_" + key.lower()
    base = project / "custom-addons" if key == "A" else core / "addons"
    write(base, f"{name}/__manifest__.py", {"name": name, "depends": ["base"]})
    write(base, f"{name}/fixture.py", "from odoo import models\nclass Fixture(models.Model):\n"
          f"    _name = 'sample.{key.lower()}'\n")
    write(project, "AGENTS.md", f"Local guidelines for fixture {key}.\n")
    write(project, "task.json", {"objective": f"Review purchase approval for fixture {key}.", "task": "functional"})
    write(project, "lesson.json", {
        "schema_version": 1, "scope": "project", "type": "engineering_lesson", "versions": [version],
        "editions": ["community"], "title": f"Purchase approval in fixture {key}", "summary": "Synthetic boundary test.",
        "problem": "Keep project histories separate.", "resolution": "Check the active project before recall.",
        "evidence": [{"origin": "project", "path": "task.json"}],
    })
    return project, core


class Exercise:
    def __init__(self, home, release, upgrade):
        self.home = home
        self.app = home / "shared application"
        self.release = release
        self.upgrade = upgrade
        self.launcher = self.app / "bin/eoc"
        self.calls = 0
        self.projects = {}
        self.rows = {}

    def call(self, *args, project=None, bootstrap=False, expected=0):
        command = ([sys.executable, "-I", "-B", self.release / "bootstrap.py"] if bootstrap else [self.launcher])
        command.extend(args)
        if project:
            command.extend(["--project", project])
        command.append("--json")
        env = {"PATH": os.defpath, "HOME": str(self.home), "PIP_NO_INDEX": "1", "LC_ALL": "C.UTF-8"}
        self.calls += 1
        result = subprocess.run(command, env=env, cwd=self.home, capture_output=True, timeout=120, check=False)
        check(result.returncode == expected, f"Unexpected exit {result.returncode} on {args[0]} (step {self.calls}).")
        return json.loads(result.stdout or result.stderr)

    def initialize(self, key):
        project = self.projects[key]
        extra = ("--community", self.home / "separate community") if key == "B" else ()
        init = self.call("init", "--non-interactive", *extra, project=project)
        check(init["target"] == {"version": VERSIONS[key], "edition": "community"}, "Incorrect project target.")
        check(key != "A" or "custom" in init["source_types"], "Missing custom addons.")
        scan = self.call("scan", project=project)
        check(scan["state"] == "CURRENT", "Source index failed.")
        record = self.call("memory", "add", "--input", project / "lesson.json", project=project)
        for action in ("review", "approve", "activate"):
            self.call("memory", action, record["id"], "--actor", "fixture-reviewer",
                      "--reason", "Isolated sample review.", project=project)
        run = self.call("workflows", "run", "existing-feature-discovery", "--mode", "plan", "--input",
                        project / "task.json", project=project)
        check(run["state"] == "PLANNED" and run["project_id"] == record["project_id"] == init["project_id"],
              "Project identity differs across ledgers.")
        self.rows[key] = {"version": VERSIONS[key], "edition": init["target"]["edition"],
                          "source_types": init["source_types"], "project_id": init["project_id"],
                          "separate_community_source": key == "B", "modules": scan["counts"]["modules"],
                          "memory_id": record["id"], "run_id": run["run_id"], "workflow": run["state"]}

    def verify(self, key, other):
        project = self.projects[key]
        row = self.rows[key]
        status = self.call("status", project=project)
        check(status["managed"] and status["project"]["project_id"] == row["project_id"], "Wrong application root.")
        model = self.call("source", "model", "sample." + key.lower(), project=project)
        foreign = self.call("source", "model", "sample." + other.lower(), project=project)
        check(model["declarations"] and not foreign["declarations"], "Source crossed a project boundary.")
        memory = self.call("memory", "search", "purchase", project=project)
        check([m["id"] for m in memory["selected"]] == [row["memory_id"]], "Memory isolation failed.")
        audit = self.call("memory", "audit", project=project)
        check({event["id"] for event in audit} == {row["memory_id"]}, "Wrong audit ownership.")
        history = self.call("workflows", "history", row["run_id"], project=project)
        check(history["run_id"] == row["run_id"] and history["events"], "Missing workflow history.")
        self.call("memory", "show", self.rows[other]["memory_id"], project=project, expected=2)
        self.call("workflows", "history", self.rows[other]["run_id"], project=project, expected=2)
        self.call("source", "status", "--version", "18.0", project=project, expected=2)
        row.update(memory_events=len(audit), workflow_events=len(history["events"]),
                   hashes=snapshot(project, DATABASES + SETTINGS), foreign_access="DENIED", wrong_version="DENIED")

    def run(self):
        installed = self.call("install", "--from", self.release, "--install-root", self.app, "--offline",
                              "--non-interactive", "--profile", "developer", bootstrap=True)
        for key, version in VERSIONS.items():
            project, _ = fixture(self.home, key, version)
            self.projects[key] = project

        def originals():
            return {file.relative_to(self.home).as_posix(): sha(file.read_bytes())
                    for root in (*self.projects.values(), self.home / "separate community")
                    for file in root.rglob("*") if file.is_file() and ".eoc" not in file.parts}

        before = originals()
        for key in VERSIONS:
            self.initialize(key)
        for key, other in (("A", "B"), ("B", "C"), ("C", "A")):
            self.verify(key, other)
        for field in ("memory_id", "project_id", "run_id"):
            check(len({row[field] for row in self.rows.values()}) == len(VERSIONS), f"Duplicate {field}.")
        update = self.call("update", "--from", self.upgrade)
        check(update["changed"] and update["version"] != installed["version"], "Test version did not activate.")
        for key, project in self.projects.items():
            status = self.call("status", project=project)
            check(status["version"] == update["version"] and status["project"]["version"] == VERSIONS[key],
                  "Project scope changed at update.")
            check(snapshot(project, DATABASES + SETTINGS) == self.rows[key]["hashes"], "Update changed project data.")
        detached = self.call("project", "detach", "--non-interactive", project=self.projects["B"])
        check(detached["status"] == "PASS" and not self.call("status", project=self.projects["B"])["initialized"],
              "Project detach did not complete.")
        for key, project in self.projects.items():
            compared = DATABASES if key == "B" else DATABASES + SETTINGS
            check(snapshot(project, compared) == {k: self.rows[key]["hashes"][k] for k in compared},
                  "Detach altered retained records.")
        check(before == originals(), "Sample source or developer instructions changed.")
        self.call("uninstall", "--yes")
        check(not self.launcher.exists(), "Shared application remains installed.")
        return {"status": "PASS", "projects": self.rows, "initial_version": installed["version"],
                "controlled_update": update["version"], "sharing": "One managed developer installation.",
                "checks": {"unchanged_on_update": True, "detached": "B", "all_databases_preserved": True,
                           "unchanged_sources": True, "unrelated_project_files_preserved": True, "uninstalled": True},
                "invocations": self.calls, "scope": "Synthetic projects only. Static parser declarations and persisted "
                "planning history do not certify an older Odoo runtime. No live review or external operations."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True, help="reviewed, extracted local release directory")
    parser.add_argument("--update", type=Path, required=True, help="extracted versioned test release directory")
    args = parser.parse_args()
    upgrade = args.update.resolve(strict=True)
    check(json.loads((upgrade / "release.json").read_text())["test_only"] is True, "Use a test update only.")
    with tempfile.TemporaryDirectory(prefix="eoc-multi-") as private:
        exercise = Exercise(Path(private).resolve(), args.release.resolve(strict=True), upgrade)
        print(json.dumps(exercise.run(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

