"""Verify a detached OpenSSH signature against a separately provisioned signer file."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from eoc.installer import verify_release

NAMESPACE = "eoc-release-v1"
PRINCIPAL = "eoc-release"


def verify(bundle, signature, signers):
    root = bundle.resolve(strict=True)
    for path in (signature, signers):
        if path.is_symlink() or not path.is_file() or path.resolve().is_relative_to(root):
            raise ValueError("Require regular external signature and trust files")
    if bundle.is_symlink() or any(p.is_symlink() or not p.is_file() for p in root.iterdir()):
        raise ValueError("Unexpected bundle entry")
    manifest = (root / "release.json").read_bytes()
    subprocess.run(
        ["ssh-keygen", "-Y", "verify", "-f", str(signers.resolve()), "-I", PRINCIPAL,
         "-n", NAMESPACE, "-s", str(signature.resolve())],
        input=manifest, capture_output=True, check=True, timeout=15,
    )
    digest = hashlib.sha256(manifest).hexdigest()
    release = verify_release(root, expected=digest)
    if release["dirty"] is not False or release["test_only"] is not False:
        raise ValueError("Require a clean non-fixture build")
    if {p.name for p in root.iterdir()} != set(release["files"]) | {"release.json"}:
        raise ValueError("Unlisted files")
    return {"signature_check": "PASS", "manifest_sha256": digest, "commit": release["commit"],
            "production_release": "BLOCKED", "scope": "Supplied allowed signers only"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--allowed-signers", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.bundle, args.signature, args.allowed_signers)))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps({"signature_check": "FAIL", "production_release": "BLOCKED",
                          "error": type(exc).__name__}))
        sys.exit(1)
