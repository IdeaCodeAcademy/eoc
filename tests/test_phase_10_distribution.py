"""Exercise actual artifacts and command routing without checkout imports in the child process."""

import json
import os
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path

import eoc_build
from eoc.distribution import NAME, VERSION

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.home = Path(work.name).resolve()
        cls.wheel = cls.home / eoc_build.build_wheel(cls.home)
        cls.source = cls.home / eoc_build.build_sdist(cls.home)
        cls.env = {"HOME": str(cls.home), "PATH": os.defpath, "PIP_CONFIG_FILE": os.devnull,
                   "PIP_NO_INDEX": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PYTHONUTF8": "1"}
        cls.bin = cls.home / "installation/bin"
        subprocess.run([Path(sys._base_executable).resolve(), "-I", "-B", "-m", "venv", "--copies", cls.bin.parent],
                       check=True, env=cls.env, timeout=120)
        cls.install(cls.wheel)

    @classmethod
    def install(cls, *args):
        subprocess.run([cls.bin / "python", "-I", "-B", "-m", "pip", "install", "--no-index",
                        "--no-deps", "--no-cache-dir", "--no-compile", "--no-build-isolation",
                        "--force-reinstall", *args], cwd=cls.home, env=cls.env, check=True,
                       stdout=subprocess.PIPE, timeout=120)

    def cli(self, *args, cwd=None, code=0, module=False):
        prefix = [self.bin / "python", "-I", "-B", "-m", "eoc"] if module else [self.bin / "eoc"]
        result = subprocess.run([*prefix, *args], cwd=cwd or self.home, env=self.env,
                                capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout[:500])
        return result.stdout if code != 2 else result.stderr

    def test_explicit_inventory(self):
        manifest = json.loads((ROOT / "distribution.json").read_bytes())
        with zipfile.ZipFile(self.wheel) as archive:
            files = {key for key in archive.namelist() if key.startswith("eoc/")}
            expected = {*manifest["modules"], *("eoc/_data/" + key for key in manifest["resources"])}
            self.assertEqual(files, expected | {"eoc/_inventory.json"})
            self.assertIsNone(archive.testzip())
        with tarfile.open(self.source) as archive:
            members = {key.split("/", 1)[1] for key in archive.getnames()}
            self.assertEqual(members, {"PKG-INFO", *manifest["build"], *manifest["modules"], *manifest["resources"]})

    def test_cli_and_optional_dependency(self):
        self.assertIn("doctor", self.cli("--help"))
        self.assertIn("complete -W", self.cli("completion", "bash"))
        self.assertEqual(self.cli("status", "--quiet"), "")
        info = json.loads(self.cli("version", "--json"))
        self.assertEqual((info["name"], info["version"]), (NAME, VERSION))
        self.assertEqual(info, json.loads(self.cli("--version", module=True)))
        data = json.loads(self.cli("doctor", "--offline", "--verbose"))
        checks = {check["check"]: check for check in data["checks"]}
        self.assertEqual(data["status"], "PASS")
        self.assertEqual(checks["mcp_sdk"]["status"], "NOT_CONFIGURED")
        self.assertEqual(checks["resources"]["detail"]["verification"], "sha256")
        self.assertEqual(checks["registries"]["detail"]["tools"], 47)
        self.assertEqual(json.loads(self.cli("rules", "validate", "--json"))["total"], 71)

    def test_source_and_editable_installation(self):
        self.addCleanup(self.install, self.wheel)
        self.install(self.source)
        data = json.loads(self.cli("doctor"))
        self.assertEqual(data["status"], "PASS")
        self.assertEqual(data["version"], VERSION)
        self.install("-e", ROOT)
        data = json.loads(self.cli("doctor", module=True))
        check = next(item for item in data["checks"] if item["check"] == "resources")
        self.assertEqual(check["detail"]["verification"], "source inventory")
        self.assertEqual(data["status"], "PASS")

    def test_doctor_does_not_repair_tampering(self):
        target, = self.bin.parent.glob("lib/python*/site-packages/eoc/_data/rules/registry.yaml")
        self.addCleanup(target.write_bytes, target.read_bytes())
        target.write_bytes(b"changed")
        self.assertEqual(json.loads(self.cli("doctor", code=1))["status"], "FAIL")
        self.assertEqual(target.read_bytes(), b"changed")
        target.unlink()
        self.assertEqual(json.loads(self.cli("doctor", code=1))["status"], "FAIL")
        self.assertFalse(target.exists())

    def test_foreign_database(self):
        project = self.home / "foreign"
        folder = project / ".eoc"
        folder.mkdir(parents=True)
        db = folder / "memory.sqlite3"
        with closing(sqlite3.connect(db)) as conn:
            conn.execute("CREATE TABLE unrelated (value TEXT)")
        before = db.read_bytes()
        report = json.loads(self.cli("doctor", "--project", project, code=1))
        self.assertIn("memory_store", [row["check"] for row in report["checks"] if row["status"] == "FAIL"])
        self.assertEqual(db.read_bytes(), before)
        self.assertEqual(list(folder.iterdir()), [db])

    def test_organization_and_project_target(self):
        project = self.home / "organization"
        nested = project / "addons"
        nested.mkdir(parents=True)
        self.cli("init", "--non-interactive", "--organization",
                 ROOT / "examples/phase-10-organization/organization.yaml", "--memory", "off", cwd=project)
        config = json.loads(self.cli("configuration", "show", "--project", project))
        self.assertEqual(config["project"]["quality_profile"], "STRICT")
        for args, cwd, expected in [
            (("rules", "select", "--version", "19.0"), project, "conflicts"),
            (("memory", "stats"), project, "disabled"),
            (("quality", "check", "--profile", "FAST", "--module", "purchase"), project, "minimum"),
            (("workflows", "list"), nested, "Nested"),
        ]:
            with self.subTest(args=args):
                self.assertIn(expected, self.cli(*args, "--json", cwd=cwd, code=2))
        listing = self.cli("workflows", "list", "--project", project, "--json", cwd=nested)
        self.assertEqual(len(json.loads(listing)), 14)
