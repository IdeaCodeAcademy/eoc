"""Assemble an unsigned, inventory-checked local installation bundle from the reviewed checkout."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import eoc_build
from eoc.distribution import NAME, PROFILES, SCHEMAS, VERSION
from eoc.versions import series


def _git(*args):
    if not (ROOT / ".git").exists():
        return None
    try:
        return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT, timeout=10,
                                       stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _dump(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def build(directory, *, test_version=None):
    if VERSION != eoc_build.META["version"]:
        raise ValueError("Checkout metadata differs from the active product version.")
    version = VERSION if test_version is None else test_version
    if directory.is_symlink():
        raise ValueError("Output directory must not be a symlink.")
    directory = directory.resolve()
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("Choose a new or empty output directory.")
    directory.parent.mkdir(parents=True, exist_ok=True)
    status = _git("status", "--porcelain")
    with TemporaryDirectory(dir=directory.parent) as temp:
        base = Path(temp)
        wheel = eoc_build._wheel(base, version)
        with zipfile.ZipFile(base / wheel) as archive:
            payload = eoc_build._payload(version)
            if (archive.testzip() or {key for key in archive.namelist() if key.startswith("eoc/")} != payload.keys()
                    or any(archive.read(key) != value for key, value in payload.items())):
                raise ValueError("Wheel differs from the reviewed manifest.")
            inventory = archive.read("eoc/_inventory.json")
        (base / "resources.json").write_bytes(inventory)
        for name, path in {
            "bootstrap.py": "eoc/installer.py", "install.sh": "install.sh", "install.ps1": "install.ps1",
            "requirements.txt": "mcp/requirements.txt", "LICENSE": "LICENSE",
            "PRODUCT.md": "docs/phase-11b-product.md",
            "BENCHMARK.md": "docs/phase-12a.md",
            "PLATFORM.md": "docs/phase-11c-platform.md",
            "RUNTIME.md": "docs/phase-11c-quick-start.md",
            "RUNTIME-my.md": "docs/phase-11c-quick-start-my.md",
            "platform_support.py": "eoc/platform_support.py",
            "VERSIONS.md": "docs/phase-11a-cli.md", "VERSIONS-my.md": "docs/phase-11a-quick-start-my.md",
            "QUICKSTART.md": "docs/phase-10-quick-start.md", "QUICKSTART-my.md": "docs/phase-10-quick-start-my.md",
        }.items():
            content = eoc_build._read(path)
            if name == "PLATFORM.md":
                content = (content.replace(b"EOC 0.2.0a2", f"EOC {version}".encode())
                           .replace(b"REVIEWED_11C_KIT", b"CURRENT_KIT")
                           .replace(b"REVIEWED_11B_KIT", b"PREVIOUS_0_2_0A3_KIT")
                           .replace(b"Phase 11B wheel digest", b"0.2.0a3 wheel digest"))
            if name == "RUNTIME.md":
                content = (f"# EOC {version} local build\n\n"
                           "For repeated validation, add --stability to a serial --browser run. "
                           "Use a new disposable project and preserve every attempt. "
                           "See docs/phase-11c1-runtime.md in the repository for the full procedure.\n\n"
                           .encode() + content)
            if name == "PRODUCT.md":
                # The Phase 11B report remains an immutable account of the previous release.
                content = (f"# EOC {version} local build\n\nSee PLATFORM.md and RUNTIME.md for this release. "
                           "The following historical instructions refer to the previous alpha.\n\n".encode() + content)
            if name == "QUICKSTART.md":
                content = content.replace(b"Windows activation remains unverified and blocked.",
                                          b"Windows activation is implemented and awaits native validation. See PLATFORM.md.")
            if name in ("VERSIONS.md", "VERSIONS-my.md"):
                # Keep previous evidence untouched. Reuse its CLI recipes under the current release identity.
                heading, _, examples = content.replace(b"\r\n", b"\n").partition(b"\n\n")
                _, marker, commands = examples.partition(b"\n\n")
                if not marker or not commands.startswith(b"```sh"):
                    raise ValueError("Review the version-specific quick start.")
                content = (heading + f"\n\nEOC {version} · PRODUCT.md\n\n".encode() +
                           commands.replace(b"eoc-phase-11a", f"eoc-{version}".encode()))
            (base / name).write_bytes(content)
        (base / "install.sh").chmod(0o755)
        dependencies = (base / "requirements.txt").read_text().splitlines()
        packages = [(NAME, version, "application"), *((*line.split("=="), "library") for line in dependencies)]
        sbom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1, "components": [
            {"type": kind, "name": name, "version": rev, "purl": f"pkg:pypi/{name}@{rev}",
             "scope": "required" if kind == "application" else "optional"} for name, rev, kind in packages]}
        (base / "sbom.json").write_bytes(_dump(sbom))
        hashes = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in base.iterdir()}
        release = {"name": NAME, "version": version, "test_only": bool(test_version), "python": ">=3.11",
                   "commit": _git("rev-parse", "HEAD"), "dirty": None if status is None else bool(status),
                   "branch": _git("branch", "--show-current"), "odoo_target": "20.0",
                   "odoo_profiles": list(series()),
                   "built_at": datetime.now(UTC).isoformat(), "wheel": wheel, "files": hashes,
                   "schemas": SCHEMAS, "profiles": PROFILES, "core_requirements": [],
                   "optional_mcp": dependencies, "signature": "UNSIGNED",
                   "platforms": {"macOS-arm64": "primary", "macOS-x86_64": "target", "Linux": "target",
                                 "Linux-arm64": "target", "Linux-x86_64": "target", "Windows": "unverified",
                                 "Windows-WSL2": "unverified"},
                   "migration": "No schema changes. Reject incompatible generations."}
        (base / "release.json").write_bytes(_dump(release))
        # Publish only a completed staging tree into the requested empty destination.
        if directory.exists():
            directory.rmdir()
        os.replace(base, directory)
    return release


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--test-version", help="build an isolated local version fixture for rollback tests")
    args = parser.parse_args()
    record = build(args.output, test_version=args.test_version)
    print(json.dumps({"version": record["version"], "wheel": record["wheel"], "signature": record["signature"]}))


if __name__ == "__main__":
    main()
