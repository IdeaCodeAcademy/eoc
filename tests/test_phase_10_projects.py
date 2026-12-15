"""Isolated Phase 10 setup, policy and project ownership tests."""

import argparse
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from eoc import project_files
from eoc.mcp_policy import load_host
from eoc.project_files import apply_files, detach_files
from eoc.project_setup import add_project_parser, project_policy, run_project
from eoc.source_project import load_project

ROOT = Path(__file__).resolve().parents[1]
ORG = ROOT / "examples/phase-10-organization/organization.yaml"


def snapshot(root):
    return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = self.home / "sample"
        self.project.mkdir()

    def invoke(self, *args):
        parser = argparse.ArgumentParser()
        add_project_parser(parser.add_subparsers(dest="group"))
        interactive = [] if "--interactive" in args else ["--non-interactive"]
        parsed = parser.parse_args([*args, *interactive, "--project", str(self.project)])
        parsed.root = ROOT
        return run_project(parsed)

    def test_f_invalid_configuration(self):
        (self.project / "eoc.local.yaml").write_text('{"discovery":{"behavior":{"follow_symlinks":true}}}')
        before = snapshot(self.project)
        with self.assertRaises(ValueError):
            self.invoke("init")
        self.assertEqual(snapshot(self.project), before)
        (self.project / "eoc.local.yaml").unlink()
        for invalid in ("==99.99.99", "not-a-version", "1.x"):
            with self.assertRaises(ValueError):
                self.invoke("init", "--requires-eoc", invalid)
        self.assertFalse((self.project / ".eoc").exists())

    def test_g_existing_instructions(self):
        path = self.project / "AGENTS.md"
        path.write_bytes(b"Native instructions\r\nNo trailing newline")
        original = path.read_bytes()
        self.invoke("init")
        plan = {"AGENTS.md": "Review the plan."}
        apply_files(self.project, "codex", {}, sections=plan)
        self.assertTrue(path.read_bytes().startswith(original))
        before = snapshot(self.project)
        result = apply_files(self.project, "codex", {}, sections=plan)
        self.assertEqual(result["unchanged"], ["AGENTS.md"])
        self.assertEqual(snapshot(self.project), before)
        detach_files(self.project, "codex")
        self.assertEqual(path.read_bytes(), original)

    def test_h_codex_configuration(self):
        folder = self.project / ".codex"
        folder.mkdir()
        path = folder / "config.toml"
        path.write_text('[mcp_servers.eoc]\ncommand = "developer-private"\n')
        original = snapshot(self.project)
        receipt = apply_files(self.project, "codex", {}, sections={
            ".codex/config.toml": '[mcp_servers.eoc]\ncommand = "eoc"', "AGENTS.md": "New section."})
        self.assertEqual(receipt["status"], "CONFLICT")
        self.assertNotIn("developer-private", str(receipt))
        self.assertIn(".codex/config.toml", receipt["patches"])
        self.assertEqual(snapshot(self.project), original)

    def test_i_existing_hook(self):
        hook = self.project / ".git/hooks/pre-commit"
        hook.parent.mkdir(parents=True)
        hook.write_text("#!/bin/sh\nexit 17\n")
        files = ("CLAUDE.md", "GEMINI.md", ".editorconfig", ".mcp.json")
        for name in files:
            (self.project / name).write_text("Mine")
        original = snapshot(self.project)
        result = self.invoke("init", "--git", "ignore")
        self.assertTrue(result["detected"]["git_hooks"])
        self.assertTrue(set(files) <= set(result["detected"]["existing"]))
        self.invoke("project", "detach")
        self.assertEqual(snapshot(self.project), original)

    def test_j_space_path(self):
        self.project = self.project.rename(self.home / "A developer project")
        root = self.project / "custom addons"
        root.mkdir()
        self.invoke("init", "--custom-addons", root.name)
        config = project_policy(self.project)["config"]
        self.assertEqual(load_project(self.project, config=config).sources[0].path, root)

    def test_k_unicode_path(self):
        self.project = self.project.rename(self.home / "ဝယ်ယူမှု")
        self.invoke("init", "--language", "my")
        self.assertEqual(project_policy(self.project)["language"], "my")
        self.assertNotIn(str(self.home), (self.project / ".eoc/project.yaml").read_text())

    def test_t_modified_configuration(self):
        ignore = self.project / ".gitignore"
        ignore.write_text("/keep/")
        self.invoke("init", "--git", "ignore")
        ignore.write_text(ignore.read_text() + "manual-edit\n")
        before = snapshot(self.project)
        for cmd in (("init",), ("project", "detach")):
            result = self.invoke(*cmd)
            self.assertEqual(result["status"], "CONFLICT")
            self.assertIn(".gitignore", result["conflicts"])
            self.assertEqual(before, snapshot(self.project))

    def test_u_detach(self):
        ignore = self.project / ".gitignore"
        ignore.write_bytes(b"cache\r\n")
        self.invoke("init", "--git", "ignore")
        for name in ("memory.sqlite3", "workflows.sqlite3", "mcp-audit.jsonl", "source.sqlite3"):
            (self.project / ".eoc" / name).write_bytes(b"preserve")
        before = snapshot(self.project)
        self.assertEqual(self.invoke("project", "detach", "--dry-run")["status"], "PREVIEW")
        self.assertEqual(snapshot(self.project), before)
        result = self.invoke("project", "detach")
        self.assertEqual(result["restored"], [".gitignore"])
        self.assertEqual(ignore.read_bytes(), b"cache\r\n")
        self.assertEqual(project_policy(self.project), {})
        self.assertEqual(sum(data == b"preserve" for data in snapshot(self.project).values()), 4)

    def test_x_project_isolation(self):
        self.invoke("init", "--odoo-version", "20.0")
        first = self.project
        self.project = self.home / "second"
        self.project.mkdir()
        self.invoke("init", "--odoo-version", "17.0")
        self.assertNotEqual(project_policy(first)["project_id"], project_policy(self.project)["project_id"])
        self.assertEqual(project_policy(self.project)["version"], "17.0")
        copied = shutil.copytree(first, self.home / "copied")
        moved = first.rename(self.home / "moved")
        for invalid in (copied, moved):
            with self.assertRaisesRegex(ValueError, "moved or duplicated"):
                project_policy(invalid)

    def test_y_organization(self):
        self.invoke("init", "--organization", str(ORG))
        policy = project_policy(self.project)
        self.assertEqual(policy["quality_profile"], "STRICT")
        self.assertIn("EOC-AI-001", policy["required_rules"])
        self.assertFalse((self.project / ".eoc/mcp.json").exists())
        self.invoke("init", "--quality-profile", "STANDARD")
        before = snapshot(self.project)
        for option, value in (("--quality-profile", "FAST"), ("--profile", "minimal"), ("--version", "17.0")):
            with self.assertRaises(ValueError):
                self.invoke("init", option, value)
        malicious = self.home / "bad-policy.yaml"
        malicious.write_text(json.dumps({**json.loads(ORG.read_text()), "disabled_rules": ["EOC-AI-001"]}))
        with self.assertRaisesRegex(ValueError, "Unsupported organization"):
            self.invoke("init", "--organization", str(malicious))
        self.assertEqual(snapshot(self.project), before)

    def test_wizard(self):
        for end in ("no", "yes"):
            with patch("builtins.input", side_effect=["my"] + [""] * 14 + [end]), redirect_stderr(io.StringIO()) as preview:
                result = self.invoke("setup", "--interactive")
            self.assertIn("PREVIEW", preview.getvalue())
            self.assertEqual(result["status"], "PASS" if end == "yes" else "CANCELLED")
            self.assertEqual((self.project / ".eoc").exists(), end == "yes")
        self.assertEqual(project_policy(self.project)["language"], "my")

    def test_source_selection(self):
        core = self.home / "upstream"
        (core / "odoo").mkdir(parents=True)
        (core / "odoo/release.py").write_text("version_info = (19, 0, 0)")
        (core / "addons").mkdir()
        for name in ("extra a", "extra b", "enterprise", "oca"):
            (self.project / name).mkdir()
        before = snapshot(core)
        self.invoke("init", "--community", str(core), "--custom-addons", "extra a", "--custom-addons", "extra b")
        selected = load_project(self.project, config=".eoc/local.yaml")
        self.assertEqual(selected.version, "19.0")
        self.assertEqual([s.type for s in selected.sources], ["community", "custom", "custom", "oca"])
        with self.assertRaises(ValueError):
            self.invoke("init", "--version", "20.0")
        self.invoke("init", "--edition", "enterprise", "--enterprise", "enterprise")
        selected = load_project(self.project, config=".eoc/local.yaml")
        self.assertIn("enterprise", [s.type for s in selected.sources])
        self.assertEqual(snapshot(core), before)

    def test_mcp_policy_and_reinstall(self):
        self.invoke("init", "--profile", "full", "--mcp", "local", "--git", "ignore")
        before = snapshot(self.project)
        self.invoke("init")
        self.assertEqual(before, snapshot(self.project))
        host = load_host(ROOT, self.project)
        self.assertEqual(host.profile, "developer")
        self.assertEqual(host.connectors, {})
        self.assertNotIn("external_read", host.capabilities)
        self.invoke("init", "--mcp", "off", "--git", "none")
        self.assertFalse((self.project / ".eoc/mcp.json").exists())
        self.assertFalse((self.project / ".gitignore").exists())

    def test_symlink_and_foreign_ownership(self):
        unrelated = self.home / "unrelated"
        unrelated.mkdir()
        hidden = self.project / ".eoc"
        hidden.symlink_to(unrelated, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.invoke("init")
        hidden.unlink()
        with self.assertRaises(ValueError):
            apply_files(self.project, "codex", {"../unrelated/config": b"denied"})
        self.assertFalse(snapshot(unrelated))

    def test_transaction_rollback(self):
        real_write = project_files._write

        def interrupt(file, body, mode):
            if file.name == "project.yaml" and body is not None:
                raise OSError("simulated failing disk")
            real_write(file, body, mode)

        with patch.object(project_files, "_write", interrupt), self.assertRaises(OSError):
            self.invoke("init", "--git", "ignore")
        self.assertFalse(list(self.project.iterdir()))

    def test_no_edits_on_preview(self):
        result = self.invoke("init", "--dry-run", "--profile", "custom", "--component", "source")
        self.assertEqual(result["status"], "PREVIEW")
        self.assertEqual(set(result["components"]), {"core", "source"})
        self.assertFalse(list(self.project.iterdir()))

