"""Bind public file samples and platform reports to the exact reviewed inputs."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.distribution import VERSION
from eoc.runtime_environment import RuntimeBlocked, dependencies, inspect_source
from scripts.assemble_phase_11c import platform_rows


class BindingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.receipt = self.root / "probe.json"
        self.wheel = self.root / "fixture.whl"
        self.wheel.write_bytes(b"synthetic")
        self.raw = {
            "current": VERSION, "previous": "0.2.0a3", "system": "Linux", "architecture": "aarch64",
            "wheel_sha256": hashlib.sha256(self.wheel.read_bytes()).hexdigest(), "status": "PASS",
            "network": "none", "execution": "Fixture", "cleanup": "PASS",
            "update": "PASS", "rollback": "PASS", "mcp_stdio": "PASS", "uninstall": "PASS", "repair": "PASS",
            "memory_source_workflow": "PASS", "project_files_preserved": 1,
            "ms": dict.fromkeys(("current_startup", "current_init", "current_doctor", "discovery", "skill",
                                 "agent", "context", "scan", "memory_recall", "workflow", "repair", "uninstall",
                                 "update", "mcp_stdio", "rollback"), 1.25),
        }
        self.receipt.write_text(json.dumps(self.raw))

    def test_only_explicit_platform_covered(self):
        rows = platform_rows([self.receipt], self.wheel)
        self.assertEqual([r["name"] for r in rows if r["status"] == "PASS"], ["Linux · aarch64"])
        self.assertEqual(sum(r["status"] == "NOT_RUN" for r in rows), 5)

    def test_mismatched_wheel_and_duplicate_receipts(self):
        with self.assertRaises(ValueError):
            platform_rows([self.receipt, self.receipt], self.wheel)
        self.wheel.write_bytes(b"replaced")
        with self.assertRaises(ValueError):
            platform_rows([self.receipt], self.wheel)

    def test_dependency_wheel_must_match_before_staging(self):
        row = {"wheels": {"fixture-py3-none-any.whl": hashlib.sha256(b"synthetic").hexdigest()}}
        cache = self.root / "wheels"
        work = self.root / "isolated"
        work.mkdir()
        cache.mkdir()
        wheel = cache / "fixture-py3-none-any.whl"
        with self.assertRaises(RuntimeBlocked):
            dependencies(self.root, row, work)
        wheel.write_bytes(b"wrong")
        with self.assertRaises(RuntimeBlocked):
            dependencies(self.root, row, work)
        self.assertEqual(list(work.iterdir()), [])
        wheel.write_bytes(b"synthetic")
        self.assertEqual(dependencies(self.root, row, work), row["wheels"])
        wheel.write_bytes(b"replaced")
        self.assertEqual((work / "wheels" / wheel.name).read_bytes(), b"synthetic")

    def test_partial_platform_does_not_prove_full_lifecycle(self):
        for key in ("update", "mcp_stdio", "rollback", "cleanup", "repair"):
            with self.subTest(missing=key):
                self.receipt.write_text(json.dumps({**self.raw, key: "NOT_RUN"}))
                self.assertEqual(platform_rows([self.receipt], self.wheel)[0]["status"], "PARTIAL")

    def test_no_preservation_proof_or_negative_time(self):
        for claim in ({"project_files_preserved": 0}, {"ms": {**self.raw["ms"], "update": -1}}):
            self.receipt.write_text(json.dumps({**self.raw, **claim}))
            with self.assertRaises(ValueError):
                platform_rows([self.receipt], self.wheel)

    def test_staged_detection_requires_community_and_exact_series(self):
        for observations in ({"status": "UNKNOWN"}, {"status": "RESOLVED", "detected_source": ["16.0"]},
                             {"status": "RESOLVED", "detected_source": ["20.0"], "edition": "enterprise"}):
            with (patch("eoc.runtime_environment.detect", return_value=observations),
                  self.assertRaises(RuntimeBlocked)):
                inspect_source(self.root, {"series": "20.0"})

    def test_both_historical_source_samples_are_required(self):
        row = {"series": "20.0", "revision": "a" * 40}
        discovery = {"status": "RESOLVED", "detected_source": ["20.0"], "edition": "community",
                     "enterprise_source": False, "confidence_basis": "release", "source_layout": "community"}
        (self.root / "versions").mkdir()
        for section, name in (("samples", "migration-samples"), ("sources", "sources")):
            source = self.root / section
            source.write_bytes(section.encode())
            entry = {"revision": row["revision"], "files": {section: hashlib.sha256(source.read_bytes()).hexdigest()}}
            path = self.root / "versions" / (name + ".json")
            path.write_text(json.dumps({section: {"20.0": entry}}))
        with (patch("eoc.runtime_environment.detect", return_value=discovery),
              patch("eoc.runtime_environment.resource_root", return_value=self.root)):
            report = inspect_source(self.root, row)
            self.assertEqual((report["sources"], report["migration-samples"]), (1, 1))
            (self.root / "samples").write_bytes(b"unreviewed")
            with self.assertRaises(RuntimeBlocked):
                inspect_source(self.root, row)
