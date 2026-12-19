"""Exercise local release checks with real wheels and synthetic Git metadata."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.build_release import build, eoc_build
from scripts.check_release_candidate import compare


class CandidateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a, self.b = (Path(tmp.name) / k for k in ("a", "b"))
        self.commit = "a" * 40
        with patch("scripts.build_release._git", side_effect=["", self.commit, "20.0"] * 2):
            build(self.a)
            self.manifest = build(self.b)

    def test_windows_quick_starts(self):
        read = eoc_build._read

        def windows_read(path):
            data = read(path)
            if str(path).startswith("docs/phase-11a-"):
                return data.replace(b"\n", b"\r\n")
            return data

        target = self.a.parent / "windows"
        with patch("scripts.build_release._git", side_effect=["", self.commit, "20.0"]), \
                patch.object(eoc_build, "_read", side_effect=windows_read):
            build(target)
        for name in ("VERSIONS.md", "VERSIONS-my.md"):
            self.assertEqual((target / name).read_bytes(), (self.a / name).read_bytes())

    def test_unsigned_is_never_approval(self):
        result = compare(self.a, self.b, self.commit)
        self.assertEqual(result["candidate_checks"], "PASS")
        self.assertEqual(result["production_release"], "BLOCKED")
        with self.assertRaises(ValueError):
            compare(self.a, self.a, self.commit)
        with self.assertRaises(ValueError):
            compare(self.a, self.b, "b" * 40)

    def test_unlisted_and_corrupt_payload(self):
        extra = self.b / "extra"
        extra.touch()
        with self.assertRaises(ValueError):
            compare(self.a, self.b, self.commit)
        extra.unlink()
        (self.b / self.manifest["wheel"]).write_bytes(b"broken")
        with self.assertRaises(ValueError):
            compare(self.a, self.b, self.commit)

    def test_metadata_and_provenance(self):
        for key, value in (("dirty", True), ("test_only", True), ("branch", "other")):
            (self.b / "release.json").write_text(json.dumps({**self.manifest, key: value}))
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare(self.a, self.b, self.commit)

    def test_matching_bad_sboms(self):
        for folder in (self.a, self.b):
            sbom = folder / "sbom.json"
            sbom.write_text('{"bomFormat":"CycloneDX","components":[]}')
            self.manifest["files"]["sbom.json"] = hashlib.sha256(sbom.read_bytes()).hexdigest()
            (folder / "release.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError, "SBOM"):
            compare(self.a, self.b, self.commit)
