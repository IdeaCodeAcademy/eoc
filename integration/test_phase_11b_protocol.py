"""Exercise the reviewed public comparison through the real local MCP SDK."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator

from eoc.distribution import VERSION
from eoc.mcp_migration import TOOLS
from eoc.mcp_policy import load_host
from eoc.mcp_probe import list_tools, session

ROOT = Path(__file__).resolve().parents[1]


class MigrationProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_scoped_migration_tools(self):
        with TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            config = project / "migration.yaml"
            config.write_text(json.dumps({"migration": {
                "name": "Fixture",
                "source": {"version": "19.0", "edition": "community", "reference": True},
                "target": {"version": "20.0", "edition": "community", "reference": True}}}))
            path = project / ".eoc/mcp.json"
            path.parent.mkdir(mode=0o700)
            path.write_text(json.dumps({"schema_version": 1, "mcp": {"enabled": True, "server": {
                "profile": "developer", "version_tools": True, "migration_config": config.name, "limit": 2,
                "capabilities": ["knowledge_read", "source_read", "source_discovery"]}}}))
            path.chmod(0o600)
            host = load_host(ROOT, project)
            async with session(host, "stdio") as (client, hello, _):
                self.assertEqual(hello.serverInfo.version, VERSION)
                entries = {tool.name: tool for tool in await list_tools(client)}
                self.assertEqual(len(TOOLS), 13)
                self.assertTrue(TOOLS.keys() <= entries.keys())
                args = {"module": "purchase", "model": "purchase.order",
                        "field": "amount_total", "method": "button_confirm"}
                for name in TOOLS:
                    tool = entries[name]
                    self.assertTrue(tool.annotations.readOnlyHint)
                    self.assertFalse(tool.annotations.destructiveHint)
                    payload = {k: args[k] for k in tool.inputSchema["required"]}
                    response = await client.call_tool(name, payload)
                    self.assertFalse(response.isError, name)
                    Draft202012Validator(tool.outputSchema).validate(response.structuredContent)
                    page = response.structuredContent["data"]
                    self.assertLessEqual(len(page["items"]), 2)
                    self.assertEqual(page["source"]["coverage"]["mode"], "reference")
                    self.assertEqual(page["target"]["version"], "20.0")
                    self.assertEqual(page["production"], "BLOCKED")
                denied = await client.call_tool("eoc_migration_report", {"output": "../elsewhere"})
                self.assertTrue(denied.isError)
                self.assertEqual(denied.structuredContent["code"], "VALIDATION_FAILED")
                config.write_text(config.read_text().replace("19.0", "18.0"))
                stale = await client.call_tool("eoc_compare_versions", {})
                self.assertTrue(stale.isError)
                self.assertEqual(stale.structuredContent["code"], "STALE_EVIDENCE")
            self.assertFalse((project / ".eoc/migrations").exists())
