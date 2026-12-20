"""Use ephemeral test keys only. No release authority or user key is involved."""

import hashlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.build_release import build
from scripts.verify_release_signature import NAMESPACE, PRINCIPAL, verify


@unittest.skipUnless(shutil.which("ssh-keygen"), "OpenSSH required for detached signature tests")
class SignatureChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.bundle = root / "release"
        with patch("scripts.build_release._git", side_effect=["", "a" * 40, "20.0"]):
            build(self.bundle)
        key = root / "fixture"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
        self.trust = root / "signers"
        self.trust.write_text(PRINCIPAL + " " + key.with_suffix(".pub").read_text())
        self.manifest = self.bundle / "release.json"
        self.digest = hashlib.sha256(self.manifest.read_bytes()).hexdigest()
        self.sig = root / "detached.sig"
        with self.sig.open("wb") as stream:
            subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
                           input=self.manifest.read_bytes(), stdout=stream, check=True)

    def check_signature(self, commit="a" * 40, digest=None):
        return verify(self.bundle, self.sig, self.trust, commit=commit,
                      manifest_sha256=self.digest if digest is None else digest)

    def test_signed_but_unapproved_candidate(self):
        for commit in ("b" * 40, "a" * 7):
            with self.subTest(commit=commit), self.assertRaises(ValueError):
                self.check_signature(commit=commit)
        for digest in ("0" * 64, ""):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                self.check_signature(digest=digest)

    def test_signed_bundle_with_external_hardlink(self):
        (self.bundle.parent / "alias").hardlink_to(self.bundle / "install.sh")
        with self.assertRaises(ValueError):
            self.check_signature()

    def test_signature_and_payload_are_both_required(self):
        result = self.check_signature()
        self.assertEqual(result["signature_check"], "PASS")
        self.assertEqual(result["production_release"], "BLOCKED")
        (self.bundle / "install.sh").write_text("changed")
        with self.assertRaises(ValueError):
            self.check_signature()

    def test_manifest_changed(self):
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        with self.assertRaises(subprocess.CalledProcessError):
            self.check_signature()

    def test_wrong_principal(self):
        self.trust.write_text(self.trust.read_text().replace(PRINCIPAL, "someone-else", 1))
        with self.assertRaises(subprocess.CalledProcessError):
            self.check_signature()
