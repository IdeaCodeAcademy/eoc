"""Exercise host primitives and isolated Windows branches. Simulations are not OS qualification."""

import base64
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import closing
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eoc import git_hooks, installer, runner_contract
from eoc import platform_support as support
from eoc.migration_snapshot import _store


class HostPlatformTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="eoc-platform-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Private \u1019 Project"
        self.root.mkdir(mode=0o700)

    def test_detection_is_local_and_bounds_evidence(self):
        with patch("subprocess.run", side_effect=AssertionError("unexpected subprocess")):
            observed = support.run(Namespace(action="detect"))
            self.assertEqual(observed["launcher"], installer.LAUNCHER)
            self.assertEqual(observed["emulation"], "UNVERIFIED")
            self.assertEqual(observed["status"], "OBSERVED")
            doctor = support.run(Namespace(action="doctor"))
            self.assertEqual(doctor["native_windows_qualification"], "NOT_RUN")
            self.assertEqual(doctor["production"], "BLOCKED")
            self.assertIn("lifecycle_lock", doctor["checks"])
            with self.assertRaises(ValueError):
                support.run(Namespace(action="install"))

    def test_wsl_indicator_does_not_assert_native_windows(self):
        with patch("platform.system", return_value="Linux"), patch("platform.release", return_value="x-microsoft-WSL2"):
            self.assertTrue(support.detect()["wsl"])
            self.assertEqual(support.detect()["system"], "Linux")

    def test_real_host_lock_contention_and_reacquire(self):
        with installer._lock(self.root), self.assertRaises(installer.InstallError), installer._lock(self.root):
            self.fail("second owner entered lifecycle lock")
        with installer._lock(self.root):
            self.assertTrue(self.root.is_dir())
        self.assertFalse((self.root / ".eoc-lifecycle.lock").exists())

    def test_failure_does_not_replace_receipt(self):
        path = self.root / "receipt.json"
        installer._write(path, b"first")
        with (patch.object(os, "replace", side_effect=PermissionError("sharing violation")),
              self.assertRaises(PermissionError)):
            installer._write(path, b"second")
        self.assertEqual(path.read_bytes(), b"first")
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_snapshot_collision_preserves_prior_file(self):
        path = self.root / "snapshot.json"
        _store(path, {"generation": 1}, immutable=True)
        with self.assertRaises(FileExistsError):
            _store(path, {"generation": 2}, immutable=True)
        self.assertEqual(json.loads(path.read_bytes()), {"generation": 1})
        _store(path, {"generation": 3}, immutable=False)
        self.assertEqual(json.loads(path.read_bytes()), {"generation": 3})
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_sqlite_writer_contention_on_unicode_path(self):
        uri = (self.root / "local ledger.sqlite3").as_uri() + "?mode=rwc"
        with closing(sqlite3.connect(uri, uri=True, timeout=0)) as owner, \
                closing(sqlite3.connect(uri, uri=True, timeout=0)) as other:
            owner.execute("CREATE TABLE sample (value INTEGER)")
            owner.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.OperationalError) as error:
                other.execute("BEGIN IMMEDIATE")
            self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
            owner.rollback()
            other.execute("INSERT INTO sample VALUES (1)")
            other.commit()
            self.assertEqual(owner.execute("SELECT value FROM sample").fetchall(), [(1,)])

    def test_windows_file_identity_rechecked_before_read(self):
        sample = self.root / "payload"
        sample.write_bytes(b"payload")
        with patch.object(support, "WINDOWS", True), patch.object(support, "windows_local", return_value=True):
            with os.fdopen(support.open_read(sample), "rb") as stream:
                self.assertEqual(stream.read(), b"payload")
            with (patch.object(os.path, "samestat", return_value=False),
                  self.assertRaisesRegex(OSError, "identity changed")):
                support.open_read(sample)

    def test_windows_private_path_requires_acl(self):
        with patch.object(support, "WINDOWS", True), patch.object(support, "windows_local", return_value=True):
            for expected in (False, True):
                with patch.object(support, "_windows_private", return_value=expected) as check:
                    self.assertEqual(support.private(self.root, self.root.lstat()), expected)
                    check.assert_called_once_with(self.root)

    def test_windows_source_directory_rejects_redirected_parent(self):
        with patch.object(support, "WINDOWS", True), patch.object(support, "windows_local", return_value=False):
            with self.assertRaisesRegex(OSError, "Redirected"):
                support.open_read(self.root / "file")
            self.assertFalse(support.private(self.root, self.root.lstat()))

    def test_windows_addon_inventory_is_read_only_and_portable(self):
        for name in ("__manifest__.py", "__init__.py"):
            (self.root / name).write_bytes(b"{}")
        actual = runner_contract.inventory(self.root)
        with (patch.object(runner_contract, "WINDOWS", True),
              patch.object(runner_contract, "windows_local", return_value=True) as local):
            self.assertEqual(runner_contract.inventory(self.root), actual)
            with self.assertRaisesRegex(ValueError, "POSIX"):
                runner_contract.inventory(self.root, copy_to=self.root / "copy")
            self.assertFalse((self.root / "copy").exists())
            local.side_effect = lambda candidate: candidate.name != "__manifest__.py"
            with self.assertRaisesRegex(ValueError, "Windows addon"):
                runner_contract.inventory(self.root)


class SimulatedWindowsTests(unittest.TestCase):
    def test_drive_spaces_unicode_and_reserved_names(self):
        base = PureWindowsPath("C:/My Project/\u1019")
        with patch.object(support, "redirected", return_value=False):
            self.assertTrue(support.windows_local(base))
            self.assertFalse(support.windows_local(PureWindowsPath("//server/share/EOC")))
            self.assertFalse(support.windows_local(PureWindowsPath("C:relative")))
            for name in ("CON", "nul.txt", "Com3.json", "LPT9", "x ", "x.", "a:stream", "bad*", ".."):
                with self.subTest(name=name):
                    self.assertFalse(support.windows_local(base / name))
        with patch.object(support, "redirected", side_effect=lambda path: path == base.parent):
            self.assertFalse(support.windows_local(base))

    def test_windows_junction_is_redirected(self):
        item = Mock()
        item.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFDIR,
                                                  st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        self.assertTrue(support.redirected(item))

    def test_windows_exclusive_lock_closes_on_interrupt(self):
        root = PureWindowsPath("C:/Private App")
        fake_os = SimpleNamespace(O_RDWR=1, O_CREAT=2, O_EXCL=4, O_TEMPORARY=8, O_NOINHERIT=16,
                                  open=Mock(return_value=42), close=Mock())
        with patch.object(support, "os", fake_os):
            with self.assertRaises(KeyboardInterrupt), support.windows_lock(root):
                fake_os.close.assert_not_called()
                raise KeyboardInterrupt
            fake_os.open.assert_called_once_with(root / ".eoc-lifecycle.lock", 31, 0o600)
            fake_os.close.assert_called_once_with(42)
            fake_os.open.side_effect = FileExistsError
            with self.assertRaises(FileExistsError), support.windows_lock(root):
                self.fail("busy Windows lock was ignored")
            fake_os.close.assert_called_once_with(42)
            del fake_os.O_TEMPORARY
            with self.assertRaisesRegex(OSError, "unavailable"), support.windows_lock(root):
                self.fail("missing lock mechanism was ignored")

    def test_windows_entry_point_uses_sealed_generation(self):
        root = PureWindowsPath("C:/Private Project/100% & \u1019")
        for python in ("C:/Program Files/Python/python.exe", "C:/My \u1019/Python/python.exe"):
            with patch.object(installer.os, "name", "nt"):
                wrapper = installer._launcher(root, str(PureWindowsPath(python))).decode()
            self.assertNotIn(str(root), wrapper)
            self.assertIn("DisableDelayedExpansion", wrapper)
            self.assertIn(" -I -B -X utf8 ", wrapper)
            self.assertEqual("chcp.com" in wrapper, not python.isascii())
            encoded = re.search(r"b64decode\('([^']+)'\)", wrapper)[1]
            payload = base64.b64decode(encoded).decode()
            compile(payload, "windows_launcher", "exec")
            self.assertIn(repr(str(root)), payload)
            self.assertIn("'Scripts','python.exe'", payload)
            self.assertIn("Lib/site-packages/eoc/installer.py", payload)
            self.assertNotIn("/bin/python", payload)

    def test_windows_launcher_rejects_edited_state_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            with patch.object(installer.os, "name", "nt"):
                wrapper = installer._launcher(root, "C:/Python/python.exe").decode()
            encoded = re.search(r"b64decode\('([^']+)'\)", wrapper)[1]
            payload = base64.b64decode(encoded).decode()
            self.assertIn("subprocess.call(args+sys.argv[1:])", payload)
            receipt = {"active": "a" * 32}
            receipt["state_sha256"] = hashlib.sha256(installer._json(receipt)).hexdigest()
            for key, message in (("a", "Missing or redirected interpreter"), ("b", "Changed EOC manifest")):
                receipt["active"] = key * 32
                (root / "installation.json").write_bytes(installer._json(receipt))
                job = subprocess.run([sys.executable, "-I", "-B", "-c", payload, "version"], cwd=root,
                                     check=False, capture_output=True, timeout=15)
                self.assertEqual(job.returncode, 1)
                self.assertEqual(job.stderr.strip(), message.encode())

    def test_git_shell_hook_uses_quoted_portable_paths(self):
        root = PureWindowsPath("C:/My Project/\u1019")
        hook = git_hooks._launcher(root, "pre-commit")
        self.assertIn(f"'{root.as_posix()}'".encode(), hook)
        self.assertTrue(hook.startswith(b"#!/bin/sh\n"))
        self.assertNotIn(b"\r", hook)

    def test_git_discovery_does_not_run_from_working_directory(self):
        with (patch.object(support, "WINDOWS", True), patch.dict(os.environ, {"PATH": "."}, clear=True),
              self.assertRaises(FileNotFoundError)):
            support.git_program()
