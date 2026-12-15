"""Cross-check application identity and rehearse local release recovery offline."""

import json
import tarfile
import unittest
import zipfile
from email.parser import BytesParser
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import eoc_build
from eoc.distribution import VERSION
from eoc.installer import InstallError, verify_release, version_key
from eoc.project_setup import _compatible
from scripts.build_release import build
from scripts.demonstrate_phase_11b_update import exercise


class ProductTests(unittest.TestCase):
    def test_supported_release_order(self):
        sequence = ["0.1.0", "0.1.99", "0.2.0a1", "0.2.0a2", "0.2.0a10",
                    "0.2.0b1", "0.2.0rc1", "0.2.0", "0.2.1a1", "1.0.0"]
        for earlier, later in pairwise(sequence):
            self.assertLess(version_key(earlier), version_key(later))

    def test_noncanonical_product_versions_fail_closed(self):
        for value in (None, False, 20, "20.0", "00.2.0", "0.2.0a", "0.2.0a01", "0.2.0.1",
                      "0.2.0A1", "0.2.0-alpha1", "0.2.0a၁", "0.2.0+private", "0.2.0a1\n",
                      "0.2.0a" + "9" * 65, "0.2.0a1/../wheel"):
            with self.subTest(value=value), self.assertRaises(InstallError):
                version_key(value)

    def test_project_release_bounds_are_independent_of_odoo(self):
        self.assertEqual(VERSION, "0.2.0a4")
        for spec in ("==0.2.0a4", ">=0.1.0,<1.0.0", ">0.1.0,<=0.2.0a4", "<0.2.0"):
            _compatible(spec)
        for spec in ("==0.1.0", ">=0.2.0", ">0.2.0a4", "==20.0", "==0.2.0a4,", ">=0.2.0b1"):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                _compatible(spec)

    def test_packaging_refuses_identity_drift(self):
        with patch.dict(eoc_build.META, version="0.2.0a3"), self.assertRaisesRegex(ValueError, "scaffold identity"):
            eoc_build._inventory()

    def test_release_identity(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp).resolve()
            bundle = directory / "bundle"
            build(bundle)
            record = verify_release(bundle)
            self.assertFalse(record["test_only"])
            self.assertEqual(record["version"], VERSION)
            self.assertEqual(record["odoo_target"], "20.0")
            self.assertEqual(json.loads((bundle / "sbom.json").read_bytes())["components"][0]["version"], VERSION)
            self.assertIn(VERSION, (bundle / "PRODUCT.md").read_text(encoding="utf-8"))
            stem = f"everything_odoo_code-{VERSION}"
            self.assertEqual(record["wheel"], f"{stem}-py3-none-any.whl")
            with zipfile.ZipFile(bundle / record["wheel"]) as wheel:
                info = wheel.read(f"{stem}.dist-info/METADATA")
                self.assertEqual(BytesParser().parsebytes(info)["Version"], VERSION)
                self.assertEqual(json.loads(wheel.read("eoc/_inventory.json"))["version"], VERSION)
                config = json.loads(wheel.read("eoc/_data/eoc.yaml"))
                schema = json.loads(wheel.read("eoc/_data/configurations/eoc.schema.json"))
                self.assertEqual(config["project"]["version"], VERSION)
                self.assertEqual(schema["properties"]["project"]["properties"]["version"]["const"], VERSION)
            source = eoc_build.build_sdist(directory)
            self.assertEqual(source, f"{stem}.tar.gz")
            with tarfile.open(directory / source) as archive:
                self.assertEqual(archive.extractfile(f"{stem}/PKG-INFO").read(), info)
            record["wheel"] = "everything_odoo_code-0.1.0-py3-none-any.whl"
            (bundle / "release.json").write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(InstallError):
                verify_release(bundle)

    def test_disposable_update_and_rollback(self):
        with TemporaryDirectory() as temp:
            previous, current = Path(temp) / "old", Path(temp) / "new"
            build(previous, test_version="0.1.0")
            build(current)
            with self.assertRaisesRegex(ValueError, "reviewed previous release"):
                exercise(previous, current)
            with self.assertRaisesRegex(ValueError, "in order"):
                exercise(current, previous, fixture=True)
            report = exercise(previous, current, fixture=True)
            self.assertEqual(report["previous_release"], "fixture")
            self.assertEqual(report["version_sequence"], ["0.1.0", "0.2.0a4", "0.1.0"])
            self.assertEqual(report["offline_health_checks"], 3)
            self.assertEqual(report["odoo_target"], "19.0")
            self.assertTrue(report["same_generation_restored"])
            self.assertTrue(report["user_preferences_preserved"])
            self.assertGreaterEqual(report["sqlite_files_preserved"], 2)
            self.assertEqual(report["uninstall"], "PASS")
