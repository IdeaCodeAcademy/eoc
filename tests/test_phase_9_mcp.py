"""Core admission checks run without MCP packages, network or user configuration."""

import asyncio
import json
import os
import subprocess
import sys
import tomllib
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc.mcp_contract import CAPS, MCPFault, redact
from eoc.mcp_dispatch import catalog, dispatch, prompts, registry, resource, resources
from eoc.mcp_policy import load_host

ROOT = Path(__file__).resolve().parents[1]


class PolicyTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve()
        self.host = load_host(ROOT, self.project)
        self.path = self.project / ".eoc/mcp.json"

    def configure(self, server, **extra):
        self.path.parent.mkdir(exist_ok=True, mode=0o700)
        self.path.write_text(json.dumps({"schema_version": 1, "mcp": {"enabled": True, "server": server, **extra}}))
        self.path.chmod(0o600)
        return load_host(ROOT, self.project)

    def test_default_catalog(self):
        self.assertEqual(set(registry(self.host)), {
            "eoc_project_status", "eoc_knowledge_search", "eoc_discover", "eoc_context_build"})
        self.assertEqual(len(catalog()), 47)
        self.assertEqual(len(resources(self.host)), 1)
        self.assertFalse((self.project / ".eoc").exists())
        for spec in catalog().values():
            self.assertIn(spec.capability, CAPS)
            self.assertFalse(spec.schema["additionalProperties"])
        self.assertFalse(any("approve" in name for name in catalog()))

    def test_catalog_snapshot_and_pins(self):
        from scripts.mcp_catalog import export

        self.assertEqual(json.loads((ROOT / "mcp/catalog.json").read_text()), json.loads(json.dumps(export())))
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        pins = set((ROOT / "mcp/requirements.txt").read_text().splitlines())
        self.assertTrue(set(project["optional-dependencies"]["mcp"]) <= pins)
        self.assertEqual(project["dependencies"], [])

    def test_profiles(self):
        roles = {"developer": "eoc_source_model", "business_analyst": "eoc_gap_analyze",
                 "qa": "eoc_test_results", "administration": "eoc_connector_list"}
        for profile, member in roles.items():
            host = self.configure({"profile": profile, "capabilities": sorted(CAPS)})
            self.assertIn(member, registry(host))
            with self.assertRaises(MCPFault):
                load_host(ROOT, self.project, profile="custom")
        custom = self.configure({"profile": "custom", "custom_tools": ["eoc_project_status"]})
        self.assertEqual(list(registry(custom)), ["eoc_project_status"])
        self.assertEqual(prompts(custom), [])
        with self.assertRaises(MCPFault):
            registry(self.configure({"profile": "custom", "custom_tools": ["eoc_bypass"]}))

    def test_role_and_project_policy(self):
        (self.project / "restrictions.json").write_text(json.dumps({
            "schema_version": 1, "organization": {"source_read": "DENIED"}}))
        host = self.configure({"profile": "developer", "agent": "odoo-backend-developer",
                               "capabilities": sorted(CAPS), "capability_policy": "restrictions.json"})
        self.assertNotIn("source_read", host.capabilities)
        self.assertNotIn("source_discovery", host.capabilities)
        self.assertNotIn("eoc_source_model", registry(host))
        self.assertIn("eoc_knowledge_search", registry(host))
        self.assertFalse(host.organization_memory)

    def test_invalid_config_and_permissions(self):
        self.configure({"transport": "stdio"})
        with self.assertRaises(MCPFault):
            load_host(ROOT, self.project, transport="streamable-http")
        for opts in ({"read_only": False}, {"capabilities": ["deployment"]}, {"profile": "automatic"},
                     {"timeout": True}, {"limit": -1}, {"transport": "sse"}, {"organization_memory": "1"},
                     {"unknown": "ignored"}, {"source_config": "../outside"}, {"max_bytes": 1}):
            with self.subTest(option=next(iter(opts))), self.assertRaises(ValueError):
                self.configure(opts)
        self.configure({})
        self.path.chmod(0o644)
        with self.assertRaises(MCPFault):
            load_host(ROOT, self.project)
        original = self.path.rename(self.project / "other")
        original.chmod(0o600)
        self.path.symlink_to(original)
        with self.assertRaises(MCPFault):
            load_host(ROOT, self.project)

    def test_arguments_do_not_grant_access(self):
        for name in ("eoc_memory_show", "eoc_connector_list", "eoc_source_modules"):
            denied = asyncio.run(dispatch(self.host, name, {"capabilities": ["memory_read"]}))
            self.assertEqual(denied["code"], "PERMISSION_DENIED")
        for key in ("source_config", "agent", "project", "command", "url", "approval", "memory_scope"):
            result = asyncio.run(dispatch(self.host, "eoc_context_build", {"query": "demo", key: "untrusted"}))
            self.assertEqual(result["code"], "VALIDATION_FAILED")
        with self.assertRaises(MCPFault):
            asyncio.run(resource(self.host, "eoc://memory/mem-unknown"))

    def test_t_redaction(self):
        host = self.configure({"audit": True})
        token = "synthetic-test-value"
        raw = {"project_id": "id", "target": {}, "read_only": True,
               "token": token, "content": ["Bearer sample-secret", "person@example.invalid",
                                          str(self.path), "nested " + token], "valid": "kept"}
        with patch.dict(os.environ, {"EOC_MCP_HTTP_TOKEN": token}), patch(
                "eoc.mcp_services.invoke", return_value=raw):
            result = asyncio.run(dispatch(host, "eoc_project_status", {}))
            self.assertEqual(result["data"]["valid"], "kept")
        with patch("eoc.mcp_services.invoke", side_effect=RuntimeError(str(self.path))):
            failure = asyncio.run(dispatch(host, "eoc_project_status", {}))
            self.assertEqual(failure["code"], "INTERNAL_ERROR")
        log = (self.path.parent / "mcp-audit.jsonl").read_text()
        self.assertEqual(len(log.splitlines()), 2)
        for marker in (token, "sample-secret", str(self.project), "person@example.invalid"):
            self.assertNotIn(marker, json.dumps([result, failure]) + log)
        self.assertNotIn("kept", log)
        self.assertEqual(redact({"authorization": "sample"})["authorization"], "[REDACTED]")
        for key in ("customer_name", "customer_phone", "clientSecret", "apiKey"):
            self.assertEqual(redact({key: "sample"})[key], "[REDACTED]")
        for value in ('{"password":"sample"}', "AKIA" + "S"*16, "eyJabc.def.ghi", "/Applications/test"):
            self.assertEqual(redact(value), "[REDACTED]")

    def test_output_contract(self):
        for payload in ([], None, {"wrong": "shape"}, {"content": float("inf")}, {"invalid": object()}):
            with patch("eoc.mcp_services.invoke", return_value=payload):
                result = asyncio.run(dispatch(self.host, "eoc_project_status", {}))
                self.assertEqual(result["code"], "VALIDATION_FAILED")
        with patch("eoc.mcp_services.invoke", return_value={"items": [1, 2, 3]}):
            result = asyncio.run(dispatch(self.host, "eoc_knowledge_search", {"query": "x", "limit": 1}))
            self.assertEqual(result["code"], "VALIDATION_FAILED")
        with patch("eoc.mcp_services.invoke", return_value={"content": "x"*4096}):
            limited = replace(self.host, max_bytes=2048)
            result = asyncio.run(dispatch(limited, "eoc_project_status", {}))
            self.assertEqual(result["code"], "RESULT_TOO_LARGE")

    def test_timeout(self):
        async def slow(*_):
            await asyncio.sleep(3)
        with patch("eoc.mcp_dispatch._call", slow):
            result = asyncio.run(dispatch(replace(self.host, timeout=0.05), "eoc_project_status", {}))
            self.assertEqual(result["code"], "TIMEOUT")

    def test_cli_without_site_packages(self):
        def run(*args):
            return subprocess.run([sys.executable, "-B", "-S", "-m", "eoc", *args], cwd=ROOT, timeout=15,
                                  text=True, capture_output=True, check=False)
        self.assertEqual(run("rules", "validate").returncode, 0)
        for action in (("status",), ("tools", "list"), ("prompts", "list"), ("resources", "list"),
                       ("connectors", "status"), ("validate",), ("report",)):
            reply = run("mcp", *action, "--project", str(self.project))
            self.assertEqual(reply.returncode, 0, reply.stderr)
            json.loads(reply.stdout)
        doctor = run("mcp", "doctor", "--project", str(self.project))
        self.assertEqual(doctor.returncode, 3)
        self.assertEqual(json.loads(doctor.stderr)["code"], "MISSING_CONFIGURATION")
        bad = run("mcp", "serve", "--host", "0.0.0.0", "--transport", "streamable-http",
                  "--project", str(self.project))
        self.assertEqual(bad.returncode, 3)
        self.assertEqual(bad.stdout, "")

    def test_example_is_disabled(self):
        self.path.parent.mkdir(mode=0o700)
        self.path.write_bytes((ROOT / "examples/phase-9-connectors/mcp.example.json").read_bytes())
        self.path.chmod(0o600)
        host = load_host(ROOT, self.project)
        self.assertEqual(len(host.connectors), 4)
        self.assertTrue(all(not item["enabled"] for item in host.connectors.values()))
        self.assertNotIn("eoc_connector_capabilities", registry(host))
        self.assertEqual(len(asyncio.run(dispatch(host, "eoc_connector_list", {}))["data"]["items"]), 4)

