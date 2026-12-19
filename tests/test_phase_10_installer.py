"""Lifecycle tests run only in fresh private roots against locally built wheels."""

import json
import os
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc import installer as app
from scripts.build_release import build


class InstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.workspace = Path(temp.name).resolve()
        cls.one = cls.workspace / "first"
        cls.two = cls.workspace / "second"
        cls.original = build(cls.one, test_version="0.1.0")
        build(cls.two, test_version="0.1.1")

    def setUp(self):
        temp = TemporaryDirectory(dir=self.workspace)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.root = self.work / "tool kit မြန်မာ"
        self.launcher = self.root / app.LAUNCHER
        # Keep the actual developer's command search path and install root out of every test.
        env = patch.dict(os.environ, {"PATH": os.defpath, "EOC_INSTALL_ROOT": "", "EOC_RELEASE": ""})
        env.start()
        self.addCleanup(env.stop)

    def call(self, *argv):
        args = [*argv, "--install-root", str(self.root), "--non-interactive"]
        if not argv or argv[0].startswith("-"):
            args += ["--from", str(self.one)]
        return app.execute(app.parser().parse_args(args))

    def test_unsupported_python(self):
        with patch.object(sys, "version_info", (3, 10)), self.assertRaisesRegex(app.InstallError, "3.11"):
            self.call("--dry-run")
        self.assertFalse(self.root.exists())

    def test_missing_wheelhouse(self):
        with self.assertRaisesRegex(app.InstallError, "wheelhouse"):
            self.call("--profile", "full", "--dry-run")
        self.assertFalse(self.root.exists())

    def test_read_only_root(self):
        self.root.mkdir(mode=0o500)
        self.addCleanup(self.root.chmod, 0o700)
        with self.assertRaisesRegex(app.InstallError, "not writable"):
            self.call()
        self.assertFalse(list(self.root.iterdir()))

    def test_shell_and_profiles(self):
        for profile in self.original["profiles"]:
            with self.subTest(profile=profile):
                extras = ["--components", "source,skills"] if profile == "custom" else []
                report = self.call("--profile", profile, "--shell", "--dry-run", "--without-mcp", *extras)
                self.assertIn("core", report["components"])
                self.assertEqual(report["profile"], profile)
                self.assertIn("export PATH=", report["shell"])
        self.assertFalse(self.root.exists())
        with self.assertRaisesRegex(app.InstallError, "component"):
            self.call("--profile", "custom", "--components", "unknown", "--dry-run")

    def test_conflict(self):
        cmd = self.work / "eoc"
        cmd.write_text("existing")
        cmd.chmod(0o700)
        with patch.dict(os.environ, {"PATH": str(self.work)}), self.assertRaisesRegex(app.InstallError, "PATH"):
            self.call("--dry-run")
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_text("unrelated")
        with self.assertRaisesRegex(app.InstallError, "not owned"):
            self.call()
        self.assertEqual(self.launcher.read_text(), "unrelated")

    def test_release_integrity(self):
        self.assertEqual(app.verify_release(self.one)["version"], self.original["version"])
        with self.assertRaisesRegex(app.InstallError, "pin"):
            app.verify_release(self.one, "0" * 64)
        (self.work / "release.json").write_bytes((self.one / "release.json").read_bytes())
        for name in self.original["files"]:
            (self.work / name).write_bytes((self.one / name).read_bytes())
        wheel = self.work / self.original["wheel"]
        self.assertTrue(wheel.is_file())
        with wheel.open("ab") as stream:
            stream.write(b"modified")
        with self.assertRaisesRegex(app.InstallError, "inventory"):
            app.verify_release(self.work)
        with zipfile.ZipFile(self.one / wheel.name) as source, zipfile.ZipFile(wheel, "w") as rebuilt:
            omit = next(n for n in source.namelist() if n.startswith("eoc/_data/rules/"))
            for name in source.namelist():
                if name != omit:
                    rebuilt.writestr(name, source.read(name))
        data = json.loads((self.work / "release.json").read_text())
        data["files"][wheel.name] = app._hash(wheel)
        (self.work / "release.json").write_text(json.dumps(data))
        with self.assertRaisesRegex(app.InstallError, "resource"):
            app.verify_release(self.work)

    def test_archive_path(self):
        path = self.work / "release.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("../escaped", b"invalid")
        with self.assertRaises(app.InstallError):
            self.call("install", "--from", str(path))
        self.assertFalse((self.root / app.STATE).exists())

    @unittest.skipUnless(os.name == "posix", "POSIX activation lock")
    def test_interrupted_install(self):
        with patch.object(app, "_stage", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.call()
        self.assertFalse((self.root / app.STATE).exists())
        self.assertFalse(list((self.root / "generations").iterdir()))
        self.assertFalse(self.launcher.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX activation lock")
    def test_update_recovery(self):
        self.call()
        state = self.root / app.STATE
        before = state.read_bytes()
        args = ["update", "--from", str(self.two)]
        with patch.object(app, "_stage", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.call(*args)
        self.assertEqual(state.read_bytes(), before)
        with patch.object(app, "_health", side_effect=app.InstallError("unhealthy")), self.assertRaisesRegex(
                app.InstallError, "unhealthy"):
            self.call(*args)
        self.assertEqual(state.read_bytes(), before)
        self.assertEqual(len(list((self.root / "generations").iterdir())), 1)
        release = app.verify_release(self.two)
        release["schemas"]["memory"] += 1
        with patch.object(app, "verify_release", return_value=release), self.assertRaisesRegex(
                app.InstallError, "Incompatible"):
            self.call(*args)
        self.assertEqual(state.read_bytes(), before)

    def test_offline_lifecycle(self):
        unrelated = self.root / "preferences"
        preserved = [unrelated]
        if os.name == "nt":
            # Hosted Windows administrators may create directories owned by the group.
            # Provision user-owned directories before exercising the real installer checks.
            system = Path(os.environ["SystemRoot"]) / "System32"
            identity = subprocess.check_output(
                [system / "whoami.exe", "/user", "/fo", "csv", "/nh"], text=True
            ).strip().split(",")[-1].strip('"')
            for folder in (self.root, self.root / "bin", self.root / "generations"):
                folder.mkdir()
                subprocess.run([system / "icacls.exe", folder, "/inheritance:r", "/grant:r",
                                "*" + identity + ":(OI)(CI)F"], check=True)
                subprocess.run([system / "icacls.exe", folder, "/setowner", "*" + identity], check=True)
                if not app._platform().private(folder, folder.lstat()):
                    subprocess.run([system / "icacls.exe", folder], check=True)
                    self.fail("Windows test directory failed the private ACL precondition")
                if folder != self.root:
                    preserved.append(folder)
        self.assertTrue(self.call("--offline")["changed"])
        self.assertTrue(os.access(self.launcher, os.X_OK))
        unrelated.write_text("developer-owned")
        original = app._state(self.root)
        self.assertGreater(len(original["generations"][original["active"]]["resource_hashes"]), 100)
        self.assertFalse(self.call("--offline")["changed"])
        self.assertEqual(app._state(self.root), original)
        self.assertEqual(self.call("update", "--from", str(self.two), "--dry-run")["target"], "0.1.1")
        self.assertEqual(self.call("update", "--from", str(self.two))["version"], "0.1.1")
        old_cli = subprocess.run([original["python"], "-m", "eoc", "rules", "validate"], cwd=self.work,
                                 capture_output=True, check=False, timeout=30)
        self.assertNotEqual(old_cli.returncode, 0)
        self.assertEqual(len(self.call("rollback", "--list")["versions"]), 2)
        self.assertEqual(self.call("rollback", "--dry-run")["target"], original["version"])
        state = app._state(self.root)
        old = state["generations"][original["active"]]
        old["schemas"]["memory"] += 1
        with patch.object(app, "_state", return_value=state), self.assertRaisesRegex(app.InstallError, "Incompatible"):
            self.call("rollback", "--to", original["version"])
        self.assertEqual(self.call("rollback", "--to", original["version"])["version"], original["version"])
        self.assertEqual(app._state(self.root)["install_id"], original["install_id"])
        entry = original["generations"][original["active"]]
        name = next(name for name in entry["resource_hashes"] if "/_data/rules/" in name)
        resource = self.root / "generations" / original["active"] / name
        content = resource.read_bytes()
        resource.unlink()
        self.assertEqual(self.call("repair", "--dry-run")["restore"], 1)
        self.assertFalse(resource.exists())
        self.call("repair")
        self.assertEqual(resource.read_bytes(), content)
        subprocess.run([self.launcher, "rules", "validate"], cwd=self.work, capture_output=True, check=True, timeout=30)
        resource.write_text("local edit")
        with self.assertRaisesRegex(app.InstallError, "changed"):
            self.call("uninstall", "--yes")
        self.assertEqual(resource.read_text(), "local edit")
        resource.write_bytes(content)
        self.assertTrue(self.call("uninstall", "--dry-run")["dry_run"])
        self.assertTrue(self.launcher.exists())
        self.call("uninstall", "--yes")
        self.assertFalse(self.launcher.exists())
        self.assertCountEqual(self.root.iterdir(), preserved)
        for folder in preserved[1:]:
            self.assertFalse(list(folder.iterdir()))
        self.assertEqual(unrelated.read_text(), "developer-owned")

    @unittest.skipUnless(os.name == "posix", "POSIX activation lock")
    def test_direct_python_scope_and_cache(self):
        alias = self.work / "python-link"
        alias.symlink_to(sys._base_executable)
        with patch.object(sys, "_base_executable", str(alias)):
            self.call("--profile", "minimal")
        alias.unlink()
        original = app._state(self.root)
        self.assertEqual(original["base"], str(Path(sys._base_executable).resolve()))
        python = original["python"]
        env = {"PATH": os.defpath, "HOME": str(self.work)}

        def direct(*args):
            return subprocess.run([python, "-m", "eoc", *args], env=env, cwd=self.work,
                                  capture_output=True, check=False, timeout=30)

        status = direct("status")
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertEqual(json.loads(status.stdout)["installation_profile"], "minimal")
        self.assertNotEqual(direct("agents", "list").returncode, 0)
        self.assertEqual(direct("rules", "validate").returncode, 0)
        self.assertEqual(direct("repair", "--dry-run").returncode, 0)
        generation = self.root / "generations" / original["active"]
        cache = next(generation.glob("lib/python*/site-packages/eoc/__pycache__"))
        unexpected = cache / "untracked.pyc"
        unexpected.write_bytes(b"developer owned")
        self.assertNotEqual(direct("uninstall", "--yes").returncode, 0)
        self.assertEqual(unexpected.read_bytes(), b"developer owned")
        unexpected.unlink()
        self.assertEqual(direct("uninstall", "--yes").returncode, 0)
        self.assertFalse(self.launcher.exists())

