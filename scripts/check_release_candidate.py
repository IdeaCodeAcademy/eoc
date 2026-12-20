"""Compare two local EOC bundles without installing them or granting release authority."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eoc.installer import verify_release


def inspect_bundle(folder, commit, *, manifest_sha256=None):
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Expected full revision")
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Expected a local directory")
    files = list(folder.iterdir())
    if any(f.is_symlink() or not f.is_file() or f.stat().st_nlink != 1 for f in files):
        raise ValueError("Expected regular unlinked files")
    release = verify_release(folder, expected=manifest_sha256)
    allowed = {
        "BENCHMARK.md", "LICENSE", "PLATFORM.md", "PRODUCT.md", "QUICKSTART-my.md",
        "QUICKSTART.md", "RUNTIME-my.md", "RUNTIME.md", "VERSIONS-my.md", "VERSIONS.md",
        "bootstrap.py", "install.ps1", "install.sh", "platform_support.py", "requirements.txt",
        "resources.json", "sbom.json", release["wheel"],
    }
    if set(release["files"]) != allowed:
        raise ValueError("Review changes to the distribution file list")
    if {f.name for f in files} != set(release["files"]) | {"release.json"}:
        raise ValueError("Unexpected bundle contents")
    if release["commit"] != commit or release["dirty"] is not False or release["test_only"] is not False:
        raise ValueError("Require clean non-fixture builds at the selected commit")
    sbom = json.loads((folder / "sbom.json").read_bytes())
    expected = [("application", release["name"], release["version"], "required")]
    dependencies = (folder / "requirements.txt").read_text().splitlines()
    if dependencies != release["optional_mcp"] or release["core_requirements"]:
        raise ValueError("Dependency inventory mismatch")
    expected.extend(("library", *line.split("=="), "optional") for line in dependencies)
    actual = [(c["type"], c["name"], c["version"], c["scope"]) for c in sbom["components"]]
    if sbom["bomFormat"] != "CycloneDX" or sorted(expected) != sorted(actual):
        raise ValueError("SBOM components differ from declared packages")
    release.pop("built_at")
    return release


def compare(first, repeat, commit):
    if not re.fullmatch("[0-9a-f]{40}", commit) or first.resolve() == repeat.resolve():
        raise ValueError("Supply two distinct builds and a full revision")
    manifest = inspect_bundle(first, commit)
    if manifest != inspect_bundle(repeat, commit):
        raise ValueError("Build manifests differ beyond their timestamp")
    return {
        "candidate_checks": "PASS", "commit": commit, "version": manifest["version"],
        "wheel_sha256": manifest["files"][manifest["wheel"]],
        "manifest_sha256": [hashlib.sha256((p / "release.json").read_bytes()).hexdigest()
                            for p in (first, repeat)],
        "payload_files": len(manifest["files"]), "signature_label": manifest["signature"],
        "production_release": "BLOCKED", "authority": "Local consistency only",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("repeat", type=Path)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.first, args.repeat, args.commit), indent=2))
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        print(json.dumps({"candidate_checks": "FAIL", "production_release": "BLOCKED",
                          "error": type(exc).__name__}))
        sys.exit(1)
