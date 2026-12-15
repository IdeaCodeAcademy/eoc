"""Synthetic receipt and local filesystem checks only. No native qualification."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import phase_11c1_platform_kit as kits
from scripts import validate_phase_11c_platform as probe


class PlatformKitTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.work = Path(area.name).resolve()
        self.wheel = self.work / f"everything_odoo_code-{probe.CURRENT}-py3-none-any.whl"
        self.wheel.write_bytes(b"candidate fixture")
        self.path = self.work / "result.json"

    def receipt(self, target="windows-amd64"):
        host = {"system": kits.TARGETS[target], "machine": "amd64", "bits": 64, "implementation": "CPython",
                "python": "3.13.6", "sqlite": "3.50.4", "wsl": False, "container_marker": False,
                "native_cpu_hint": True}
        pins = {"wheel_sha256": probe.digest(self.wheel), "previous_wheel_sha256": probe.PINS[probe.PREVIOUS],
                "previous": probe.PREVIOUS, "current": probe.CURRENT}
        result = {"status": "PASS", **pins, "memory_source_workflow": "PASS", "update": "PASS", "repair": "PASS",
                  "rollback": "PASS", "uninstall": "PASS", "project_files_preserved": 16, "mcp_stdio": "NOT_RUN",
                  "system": host["system"], "architecture": "AMD64", "python": host["python"], "sqlite": host["sqlite"],
                  "ms": dict.fromkeys(kits.EXPECTED_TIMES, 1.0)}
        return {"host": host, **pins, "schema": 1, "target": target, "confirmed_native": True,
                "qualification": "UNVERIFIED", "status": "PASS", "phase": "complete", "probe": result,
                "checks": dict.fromkeys(kits.CHECKS, "PASS"), "driver_sha256": probe.digest(Path(kits.__file__)),
                "probe_sha256": probe.digest(Path(probe.__file__))}

    def inspect(self, payload, target="windows-amd64"):
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        return kits.inspect_receipt(self.path, self.wheel, target)

    def test_checked_observations_do_not_promote_unsigned_host_results(self):
        for target in kits.TARGETS:
            data = self.receipt(target)
            data["note"] = "untrusted note"
            checked = self.inspect(data, target)
            self.assertEqual(checked["qualification"], "UNVERIFIED")
            self.assertEqual(checked["receipt_sha256"], probe.digest(self.path))
            self.assertNotIn("untrusted", json.dumps(checked))

    def test_blockers_and_failed_attempts_remain_visible(self):
        for status in ("BLOCKED", "FAIL"):
            data = self.receipt()
            data.pop("probe")
            data.update(status=status, phase="host" if status == "BLOCKED" else "lifecycle")
            self.assertEqual(self.inspect(data)["status"], status)

    def test_changed_wheels_or_scripts_block_import(self):
        for field in ("previous", "current", "wheel_sha256", "previous_wheel_sha256", "probe_sha256", "driver_sha256"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.inspect({**self.receipt(), field: "different"})
        receipt = self.receipt()
        self.wheel.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.inspect(receipt)

    def test_wrong_machines_and_unconfirmed_claims(self):
        for field, value in (("machine", "arm64"), ("system", "Linux"), ("bits", 32), ("implementation", "PyPy"),
                             ("python", "3.10.1"), ("wsl", True), ("container_marker", True), ("native_cpu_hint", False)):
            data = self.receipt()
            data["host"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.inspect(data)
        with self.assertRaises(ValueError):
            self.inspect({**self.receipt(), "confirmed_native": False})
        with self.assertRaises(ValueError):
            self.inspect(self.receipt(), "macos-intel")

    def test_preservation_and_lifecycle_proof_required(self):
        for field, value in (("rollback", "FAIL"), ("repair", "NOT_RUN"), ("uninstall", "BLOCKED"),
                             ("project_files_preserved", True), ("project_files_preserved", 0),
                             ("memory_source_workflow", "UNVERIFIED"), ("architecture", "arm64")):
            data = self.receipt()
            data["probe"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.inspect(data)
        for field in kits.CHECKS:
            data = self.receipt()
            del data["checks"][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.inspect(data)

    def test_incomplete_or_invalid_measurements(self):
        for value in (-1, True, float("inf"), float("nan"), None, "2"):
            data = self.receipt()
            data["probe"]["ms"]["update"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.inspect(data)
        data = self.receipt()
        del data["probe"]["ms"]["restored_doctor"]
        with self.assertRaises(ValueError):
            self.inspect(data)

    def test_untrusted_receipt_is_bounded_and_unambiguous(self):
        for raw in (b'{"schema":1,"schema":1}', b" " * 65537, b"[]", b"null"):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                kits.read(self.path)
        with self.assertRaises(FileExistsError):
            kits.emit(self.path, {"status": "FAIL"})
        self.assertEqual(self.path.read_bytes(), b"null")

    def test_local_contention_without_managed_install_or_real_project(self):
        support = kits.load_module(kits.ROOT.parent / "eoc" / "platform_support.py")
        kits.filesystem_probe(self.work, support)
        self.assertFalse((self.work / ".eoc-lifecycle.lock").exists())

    def test_review_rejects_changed_or_wrong_historical_wheel(self):
        bundle = self.work / "previous"
        bundle.mkdir()
        name = f"everything_odoo_code-{probe.PREVIOUS}-py3-none-any.whl"
        for item in ("bootstrap.py", "platform_support.py", "install.ps1", name):
            (bundle / item).write_bytes(b"test")
        manifest = {"name": "everything-odoo-code", "test_only": False, "version": probe.PREVIOUS,
                    "wheel": name, "files": {p.name: probe.digest(p) for p in bundle.iterdir()}}
        (bundle / "release.json").write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "historical wheel"):
            probe.review(bundle, probe.PREVIOUS)
        (bundle / name).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "content mismatch"):
            probe.review(bundle, probe.PREVIOUS)

    def test_kit_payload_allowlist_and_distinct_launchers(self):
        def fixture(version):
            directory = self.work / version
            directory.mkdir()
            (directory / "release.json").write_bytes(b"{}")
            (directory / "resource").write_bytes(b"public")
            (directory / ".private").write_bytes(b"never copy")
            return directory

        output = self.work / "kits"
        with patch.object(kits, "load_module", return_value=probe), patch.object(
            probe, "review", return_value={"files": {"resource": "fixture"}}
        ):
            result = kits.build(fixture("older"), fixture("newer"), output)
        self.assertEqual(len(result["archives"]), 3)
        self.assertEqual(result["native"], "NOT_RUN")
        for file in output.iterdir():
            with zipfile.ZipFile(file) as kit:
                self.assertTrue(all(".private" not in name for name in kit.namelist()))
                target = json.loads(kit.read("target.json"))["target"]
                self.assertEqual("validate.ps1" in kit.namelist(), target == "windows-amd64")
                self.assertEqual("validate.sh" in kit.namelist(), target != "windows-amd64")
                self.assertIn("current/resource", kit.namelist())
                self.assertIn("previous/resource", kit.namelist())

