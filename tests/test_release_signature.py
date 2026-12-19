"""Use ephemeral test keys only. No release authority or user key is involved."""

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
        self.sig = root / "detached.sig"
        with self.sig.open("wb") as stream:
            subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", NAMESPACE],
                           input=self.manifest.read_bytes(), stdout=stream, check=True)

    def test_signature_and_payload_are_both_required(self):
        result = verify(self.bundle, self.sig, self.trust)
        self.assertEqual(result["signature_check"], "PASS")
        self.assertEqual(result["production_release"], "BLOCKED")
        (self.bundle / "install.sh").write_text("changed")
        with self.assertRaises(ValueError):
            verify(self.bundle, self.sig, self.trust)

    def test_manifest_changed(self):
        self.manifest.write_bytes(self.manifest.read_bytes() + b" ")
        with self.assertRaises(subprocess.CalledProcessError):
            verify(self.bundle, self.sig, self.trust)

    def test_wrong_principal(self):
        self.trust.write_text(self.trust.read_text().replace(PRINCIPAL, "someone-else", 1))
        with self.assertRaises(subprocess.CalledProcessError):
            verify(self.bundle, self.sig, self.trust)
