import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from eoc.codex_hooks import config, parse_input
from eoc.git_hooks import manage_hooks, validate_hook

ROOT = Path(__file__).resolve().parents[1]


class GitHooksTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.project = Path(scratch.name).resolve()
        self.git("init", "-q")

    def git(self, *args, check=True):
        return subprocess.run(
            ["git", "-c", "user.name=EOC Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=self.project, check=check, capture_output=True, text=True, timeout=20,
        )

    def test_install_staged_object_and_preservation(self):
        hook = self.project / ".git" / "hooks" / "pre-push"
        hook.write_text("#!/bin/sh\nexit 0\n")
        mine = hook.read_bytes()
        self.assertEqual(manage_hooks(self.project, ROOT, install=True)["hooks"]["pre-push"], "PRESERVED_EXISTING")
        path = self.project / "asset.py"
        path.write_text("value =\n")
        self.git("add", "asset.py")
        path.write_text("value = 1\n")
        self.assertNotEqual(self.git("commit", "-qm", "Blocked staged blob", check=False).returncode, 0)
        self.assertIn("asset.py", validate_hook(self.project, "pre-commit")[0])
        self.git("add", "asset.py")
        path.write_text("value =\n")
        self.git("commit", "-qm", "Valid staged blob")
        installed = self.project / ".git" / "hooks" / "commit-msg"
        installed.write_bytes(installed.read_bytes() + b"# user change\n")
        removed = manage_hooks(self.project, ROOT, install=False)
        self.assertEqual(removed["hooks"]["pre-commit"], "REMOVED")
        self.assertEqual(removed["hooks"]["commit-msg"], "PRESERVED_EXISTING")
        self.assertEqual(hook.read_bytes(), mine)

    def test_pre_push_reads_exact_local_commit(self):
        path = self.project / "field.xml"
        path.write_text("<odoo>")
        self.git("add", "field.xml")
        self.git("commit", "-qm", "Malformed historical fixture")
        commit = self.git("rev-parse", "HEAD").stdout.strip()
        path.write_text("<odoo/>")
        self.assertIn("field.xml", validate_hook(self.project, "pre-push",
                      references=[f"refs/heads/local {commit} refs/heads/remote {'0' * len(commit)}"])[0])

    def test_existing_hooks_path_is_preserved(self):
        self.git("config", "core.hooksPath", "fixture-hooks")
        with self.assertRaises(ValueError):
            manage_hooks(self.project, ROOT, install=True)
        self.assertEqual(self.git("config", "--get", "core.hooksPath").stdout.strip(), "fixture-hooks")


class CodexHookEnvelopeTests(unittest.TestCase):
    def test_project_config_and_scoped_envelope(self):
        with tempfile.TemporaryDirectory() as scratch:
            project = Path(scratch).resolve()
            native = config(ROOT, project)
            self.assertIn("SessionStart", native["hooks"])
            self.assertIn("codex-event", native["hooks"]["SessionStart"][0]["hooks"][0]["command"])
            self.assertEqual(3, native["hooks"]["SessionEnd"][0]["hooks"][0]["timeout"])
            raw = {"hook_event_name": "SessionStart", "session_id": "test", "cwd": str(project),
                   "transcript_path": "ignored"}
            name, identity = parse_input(project, "SessionStart", json.dumps(raw).encode())
            self.assertEqual(name, "session_start")
            self.assertTrue(identity.startswith("codex-"))
            with self.assertRaises(ValueError):
                parse_input(project, "Stop", json.dumps(raw).encode())
            raw["cwd"] = str(project.parent)
            with self.assertRaises(ValueError):
                parse_input(project, "SessionStart", json.dumps(raw).encode())

    def test_generated_codex_callback_records_only_supported_events(self):
        with tempfile.TemporaryDirectory(prefix="eoc phase 7 ") as scratch:
            project = Path(scratch).resolve()
            allowed = config(ROOT, project)["hooks"]["SessionStart"][0]["hooks"][0]
            command = shlex.split(allowed["command"])
            payload = {"hook_event_name": "SessionStart", "session_id": "fixture", "cwd": str(project),
                       "transcript_path": "fixture-sensitive-transcript"}

            def send():
                return subprocess.run(command, cwd=project, input=json.dumps(payload), text=True,
                                      capture_output=True, timeout=allowed["timeout"], check=True)

            self.assertEqual("", send().stderr)
            self.assertEqual("", send().stderr)
            payload["hook_event_name"] = "PreToolUse"
            self.assertIn("unsupported or mismatched Codex hook event", send().stderr)
            from eoc.hooks import history

            event, = history(project)
            self.assertEqual("session_start", event["event"]["name"])
            self.assertEqual("codex", event["event"]["mode"])
            self.assertNotIn("fixture-sensitive-transcript", json.dumps(event))


class HookCommandTests(unittest.TestCase):
    def test_catalog_listing_and_scope_safe_cache(self):
        with tempfile.TemporaryDirectory() as scratch:
            project = Path(scratch).resolve()
            (project / "__manifest__.py").write_text("{'name': 'Benchmark'}", encoding="utf-8")
            (project / "asset.py").write_text("quantity = 1\n", encoding="utf-8")
            (project / "dependency.py").write_text("amount = 0\n", encoding="utf-8")

            def invoke(*args):
                return json.loads(subprocess.run(
                    [sys.executable, "-m", "eoc", "hooks", *args, "--project", str(project), "--format", "json"],
                    cwd=ROOT, text=True, capture_output=True, check=True, timeout=20,
                ).stdout)

            self.assertIn("python-quality", {item["id"] for item in invoke("list")["hooks"]})
            self.assertEqual("python-quality", invoke("show", "python-quality")["id"])
            command = ("run", "after_python_edit", "--file", "asset.py")
            self.assertFalse(invoke(*command)["results"][0]["cached"])
            self.assertTrue(invoke(*command)["results"][0]["cached"])
            (project / "dependency.py").write_text("amount = 9\n", encoding="utf-8")
            self.assertFalse(invoke(*command)["results"][0]["cached"])
