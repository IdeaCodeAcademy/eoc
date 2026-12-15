"""Install two reviewed EOC bundles in a disposable root and exercise local rollback."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.distribution import VERSION
from eoc.installer import LAUNCHER, verify_release, version_key

PREVIOUS = "0.1.0"
PHASE_11A_WHEEL = "1c819f9cba3131f9ac23ed980a41df9ea772c5fc82d066db3a0cfcfe4dfb5f8e"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(root):
    return {file.relative_to(root): hashlib.sha256(file.read_bytes()).hexdigest()
            for file in root.rglob("*") if file.is_file()}


def exercise(previous, current, *, fixture=False):
    """The optional fixture path is used only by the isolated offline test."""
    previous, current = previous.resolve(strict=True), current.resolve(strict=True)
    old, new = verify_release(previous), verify_release(current)
    old_hash = old["files"][old["wheel"]]
    require(old["version"] == PREVIOUS and new["version"] == VERSION and version_key(VERSION) > version_key(PREVIOUS),
            "Provide Phase 11A and current development release bundles in order.")
    require(old["test_only"] is fixture and (fixture or old_hash == PHASE_11A_WHEEL) and not new["test_only"],
            "Expected the reviewed previous release and a non-fixture candidate.")
    require(old["schemas"] == new["schemas"], "This rehearsal does not migrate data schemas.")
    with TemporaryDirectory(prefix="eoc-lifecycle-") as directory:
        work = Path(directory).resolve()
        project, app = work / "sample", work / "managed"
        addon = project / "custom-addons" / "example"
        addon.mkdir(parents=True)
        (addon / "__manifest__.py").write_text("{'name': 'Example', 'depends': []}\n", encoding="utf-8")
        (project / "notes.md").write_text("Synthetic project evidence\n", encoding="utf-8")
        env = {"HOME": str(work), "PATH": os.defpath, "PIP_CONFIG_FILE": os.devnull, "PIP_NO_INDEX": "1",
               "EOC_PYTHON": str(Path(sys._base_executable).resolve())}

        def invoke(*args):
            process = subprocess.run(args, cwd=work, env=env, timeout=240, capture_output=True, check=False)
            require(process.returncode == 0, f"Failed local {Path(args[0]).name} operation, exit {process.returncode}.")
            return json.loads(process.stdout)

        def bootstrap(bundle, action, *args):
            return invoke("sh", bundle / "install.sh", action, "--install-root", app, "--from", bundle,
                          "--offline", "--non-interactive", *args)

        def state():
            return json.loads((app / "installation.json").read_bytes())

        launcher = app / LAUNCHER
        initial = bootstrap(previous, "install")
        require(initial["version"] == PREVIOUS, "Wrong initial generation.")
        initial_state = state()
        original = initial_state["active"]
        settings = app / "preferences"
        settings.write_text("Synthetic user preference\n", encoding="utf-8")
        invoke(launcher, "init", "--project", project, "--odoo-version", "19.0",
               "--custom-addons", "custom-addons", "--non-interactive")
        invoke(launcher, "memory", "init", "--project", project)
        invoke(launcher, "source", "scan", "--project", project, "--format", "json")
        snapshot = fingerprint(project)
        stores = sum(path.suffix == ".sqlite3" for path in snapshot)
        require(stores >= 2, "Expected local memory and source indexes.")

        def verify_data():
            require(snapshot == fingerprint(project), "Project bytes changed.")
            require(settings.read_bytes() == b"Synthetic user preference\n", "User preferences changed.")

        def confirm(version, release):
            receipt = state()
            generation = receipt["generations"][receipt["active"]]
            require(receipt["install_id"] == initial["install_id"], "Application identity changed.")
            require(generation["wheel_sha256"] == release["files"][release["wheel"]], "Unexpected active bytes.")
            require(invoke(launcher, "version")["version"] == version, "Unexpected CLI identity.")
            require(invoke(launcher, "doctor", "--offline")["status"] == "PASS", "Offline health check failed.")
            require(invoke(launcher, "versions", "detect", "--project", project)["version"] == "19.0",
                    "Project target changed.")
            verify_data()

        confirm(PREVIOUS, old)
        preview = bootstrap(current, "update", "--check")
        require(preview["target"] == VERSION and state() == initial_state, "Update preview changed active state.")
        updated = bootstrap(current, "update")
        require(updated["version"] == VERSION and updated["previous_version"] == PREVIOUS, "Update failed.")
        confirm(VERSION, new)
        active = state()
        require(active["active"] != original and len(active["generations"]) == 2, "Missing retained generation.")
        preview = invoke(launcher, "rollback", "--to", PREVIOUS, "--dry-run")
        require(preview["target"] == PREVIOUS and state() == active, "Rollback preview changed active state.")
        invoke(launcher, "rollback", "--to", PREVIOUS, "--non-interactive")
        require(state()["active"] == original, "Rollback did not restore the exact prior generation.")
        confirm(PREVIOUS, old)
        invoke(launcher, "uninstall", "--yes", "--non-interactive")
        verify_data()
        require(not launcher.exists(), "Managed launcher was not removed.")
    return {"status": "PASS", "previous_release": "fixture" if fixture else "Phase 11A",
            "version_sequence": [PREVIOUS, VERSION, PREVIOUS], "stable_install_id": True,
            "previous_wheel_sha256": old_hash, "current_wheel_sha256": new["files"][new["wheel"]],
            "project_files_preserved": len(snapshot), "sqlite_files_preserved": stores, "odoo_target": "19.0",
            "user_preferences_preserved": True, "previews_preserved_receipt": True,
            "offline_health_checks": 3, "same_generation_restored": True, "uninstall": "PASS",
            "scope": "Disposable managed developer installation. No Odoo migration or production access."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, required=True, help="trusted extracted Phase 11A bundle")
    parser.add_argument("--current", type=Path, required=True, help="trusted extracted current release")
    args = parser.parse_args()
    print(json.dumps(exercise(args.previous, args.current), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
