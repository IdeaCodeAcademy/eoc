"""Reversible host setup and deterministic, public-only ChatGPT exports."""

import io
import json
import sys
import tomllib
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc import platform_setup as setup
from eoc.mcp_contract import MCPFault


class AdapterTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.base = Path(workspace.name).resolve()
        self.project = self.base / "Odoo ပရောဂျက်"
        self.project.mkdir()
        self.instructions = self.project / "AGENTS.md"
        self.config = self.project / ".codex/config.toml"

    def command(self, *argv, exit_code=0):
        stream = io.StringIO()
        arguments = [*argv, "--non-interactive", "--json"]
        if argv[0] == "setup":
            arguments.extend(["--project", str(self.project)])
        with redirect_stdout(stream):
            self.assertEqual(setup.main(arguments), exit_code, stream.getvalue())
        self.assertNotIn(str(self.base), stream.getvalue())
        return json.loads(stream.getvalue())

    def codex(self, *args, **kwargs):
        return self.command("setup", "codex", *args, **kwargs)

    def test_existing_instructions(self):
        prior = b"# Project policy\r\nKeep my notes."
        self.instructions.write_bytes(prior)
        for other in ("GEMINI.md", "CLAUDE.md", ".gitignore"):
            (self.project / other).write_bytes(prior)
        plan = self.codex("--dry-run")
        self.assertEqual(plan["status"], "PREVIEW")
        self.assertEqual(self.instructions.read_bytes(), prior)
        self.assertFalse((self.project / ".eoc").exists())
        self.codex()
        self.assertTrue(self.instructions.read_bytes().startswith(prior))
        self.assertIn(b"eoc context build", self.instructions.read_bytes())
        self.assertIn(b"eoc quality check", self.instructions.read_bytes())
        self.codex("--remove")
        for name in ("AGENTS.md", "GEMINI.md", "CLAUDE.md", ".gitignore"):
            self.assertEqual((self.project / name).read_bytes(), prior)

    def test_codex_setup(self):
        result = self.codex()
        roles = list(self.project.glob(".codex/agents/*.toml"))
        skills = list(self.project.glob(".agents/skills/*/SKILL.md"))
        self.assertEqual(len(roles), 18)
        self.assertEqual(len(skills), 48)
        self.assertFalse(self.config.exists())
        self.assertEqual(result["model_invocation"], "NOT RUN")
        for role in roles:
            self.assertEqual(tomllib.loads(role.read_text())["name"], role.stem)
        for skill in skills:
            self.assertIn("eoc skills show " + skill.parent.name, skill.read_text())
        repeated = self.codex()
        self.assertEqual(len(repeated["unchanged"]), 67)
        self.assertEqual(repeated["created"] + repeated["updated"], [])
        self.assertEqual(self.instructions.read_text().count("BEGIN EOC codex"), 1)
        self.assertEqual(self.codex("--remove")["status"], "PASS")
        self.assertTrue(all(not item.exists() for item in [*roles, *skills, self.instructions]))

    @patch("eoc.mcp_server.require_sdk")
    def test_existing_codex(self, _dependency):
        # This checks TOML merging offline. The independent Codex probe starts the actual SDK.
        prior = b'# project settings\n[mcp_servers.other]\ncommand = "existing"\n'
        self.config.parent.mkdir()
        self.config.write_bytes(prior)
        result = self.codex("--mcp", "--hooks")
        self.assertEqual(result["hook_trust"], "REVIEW_REQUIRED")
        settings = tomllib.loads(self.config.read_text())["mcp_servers"]
        self.assertEqual(settings["other"]["command"], "existing")
        self.assertEqual(settings["eoc"]["enabled_tools"], sorted([
            "eoc_discover", "eoc_context_build", "eoc_project_status", "eoc_knowledge_search"]))
        self.assertIn(str(self.project), settings["eoc"]["args"])
        hooks = self.config.with_name("hooks.json")
        self.assertEqual(set(json.loads(hooks.read_bytes())["hooks"]), {"SessionStart", "SessionEnd", "Stop"})
        self.codex("--mcp", "--hooks")
        self.assertEqual(self.config.read_text().count("[mcp_servers.eoc]"), 1)
        self.codex("--remove")
        self.assertFalse(hooks.exists())
        self.assertEqual(self.config.read_bytes(), prior)

    @patch("eoc.mcp_server.require_sdk")
    def test_conflicting_config(self, _dependency):
        prior = b'[mcp_servers.eoc]\ncommand = "a-private-command"\n'
        self.config.parent.mkdir()
        self.config.write_bytes(prior)
        result = self.codex("--mcp", exit_code=3)
        self.assertEqual(result["status"], "CONFLICT")
        self.assertEqual(result["conflicts"], [".codex/config.toml"])
        self.assertIn("[mcp_servers.eoc]", result["patches"][".codex/config.toml"])
        self.assertNotIn("a-private-command", str(result))
        self.assertEqual(self.config.read_bytes(), prior)
        self.assertFalse(self.instructions.exists())

    def test_optional_mcp(self):
        with patch("eoc.mcp_server.require_sdk", side_effect=MCPFault("MISSING_CONFIGURATION")):
            self.assertEqual(self.codex("--mcp", exit_code=3)["status"], "BLOCKED")
        self.assertEqual(list(self.project.iterdir()), [])

    def test_selections_and_scope(self):
        policy = {"version": "20.0", "edition": "community", "components": ["adapters", "skills", "agents"],
                  "organization": {"approved_skills": ["odoo-orm"], "approved_agents": ["odoo-architect"]}}
        with patch("eoc.project_setup.project_policy", return_value=policy):
            self.assertEqual(self.codex("--skill", "odoo-accounting-impact", exit_code=2)["status"], "FAIL")
            installed = self.codex()
            self.assertEqual(installed["planned_skills"], ["odoo-orm"])
            self.assertEqual(installed["planned_agents"], ["odoo-architect"])
        local = self.project / ".codex/agents/odoo-architect.toml"
        local.write_text("edited locally")
        self.assertEqual(self.codex("--remove", exit_code=3)["status"], "CONFLICT")
        self.assertEqual(local.read_text(), "edited locally")
        self.assertTrue(self.instructions.exists())

    def test_installation_intersection(self):
        state = {"components": ["core"], "mcp": False}
        with patch("eoc.doctor.installation", return_value=state):
            self.assertEqual(self.codex(exit_code=2)["status"], "FAIL")
            self.command("setup", "chatgpt", exit_code=2)
            self.assertFalse(self.instructions.exists())
            state["components"].extend(["adapters", "skills"])
            with patch("eoc.project_setup.project_policy", return_value={"components": ["adapters", "agents"]}):
                installed = self.codex()
                self.assertEqual(installed["planned_skills"] + installed["planned_agents"], [])
            state["components"] = ["core"]
            self.codex("--remove")
            self.assertFalse(self.instructions.exists())

    @patch("eoc.mcp_server.require_sdk")
    def test_different_host_target(self, _dependency):
        policy = {"version": "19.0", "edition": "community", "components": ["adapters", "mcp"]}
        with patch("eoc.project_setup.project_policy", return_value=policy):
            denied = self.codex("--mcp", exit_code=2)
            self.assertIn("target differs", denied["message"])
        self.assertFalse(self.config.exists())

    def test_preserve_native_hook(self):
        hooks = self.project / ".codex/hooks.json"
        hooks.parent.mkdir()
        hooks.write_text('{"hooks":{}}')
        result = self.codex("--hooks", exit_code=3)
        self.assertEqual(result["conflicts"], [".codex/hooks.json"])
        self.assertEqual(hooks.read_text(), '{"hooks":{}}')
        self.assertFalse(self.instructions.exists())

    def test_cancel(self):
        arguments = ["setup", "codex", "--project", str(self.project)]
        with (patch.object(sys.stdin, "isatty", return_value=True),
              patch.object(sys.stdin, "readline", return_value="n"), redirect_stderr(io.StringIO())):
            self.assertEqual(setup.main(arguments), 3)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_chatgpt_setup(self):
        private = self.project / ".eoc"
        private.mkdir(mode=0o700)
        (private / "memory.sqlite3").write_bytes(b"private-sentinel")
        self.instructions.write_text("private-sentinel")
        result = self.command("setup", "chatgpt")
        self.assertEqual(result["hosted_connection"], "NOT RUN")
        archive = self.project / setup.STARTER
        self.assertEqual(archive.read_bytes(), setup.starter("developer"))
        self.assertEqual(self.command("setup", "chatgpt")["unchanged"], [setup.STARTER])
        self.command("setup", "chatgpt", "--remove")
        self.assertFalse(archive.exists())
        self.assertEqual((private / "memory.sqlite3").read_bytes(), b"private-sentinel")
        self.assertEqual(self.instructions.read_text(), "private-sentinel")

    def test_export_profiles(self):
        digests = set()
        for profile in setup.EXPORTS:
            target = self.base / (profile + ".zip")
            args = ("export", "chatgpt", "--profile", profile, "--output", str(target))
            self.command(*args, "--dry-run")
            self.assertFalse(target.exists())
            digests.add(self.command(*args)["archive_sha256"])
            self.assertTrue(self.command(*args)["unchanged"])
            with zipfile.ZipFile(target) as archive:
                self.assertIsNone(archive.testzip())
                self.assertTrue({"instructions.txt", "START.md", "example.md", "context.md", "handoff.md",
                                 "ticket.md", "commands.md", "agents.md", "skills.md"} <= set(archive.namelist()))
                self.assertIn(profile, archive.read("START.md").decode())
                for name in archive.namelist():
                    self.assertTrue(name.endswith((".md", ".txt")) and "/" not in name)
                    data = archive.read(name)
                    for marker in (str(self.project), str(setup.resource_root()), "private-sentinel"):
                        self.assertNotIn(marker.encode(), data)
        self.assertEqual(len(digests), len(setup.EXPORTS))

    def test_non_overwrite(self):
        item = self.base / "already.zip"
        item.write_text("operator")
        self.assertEqual(self.command("export", "chatgpt", "--output", str(item),
                                      exit_code=3)["status"], "CONFLICT")
        link = self.base / "linked.zip"
        link.symlink_to(item)
        self.command("export", "chatgpt", "--output", str(link), exit_code=2)
        self.assertEqual(item.read_text(), "operator")
        with patch("eoc.platform_setup.read_catalog_text", return_value="password=sensitive-value"):
            self.command("export", "chatgpt", "--output", str(self.base / "unsafe.zip"), exit_code=2)
        self.assertFalse((self.base / "unsafe.zip").exists())

