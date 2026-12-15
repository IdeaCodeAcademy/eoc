"""Exercise the opt-in tools through the local SDK transport."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator

from eoc.mcp_policy import load_host
from eoc.mcp_probe import list_tools, session
from eoc.mcp_versions import TOOLS

ROOT = Path(__file__).resolve().parents[1]


class VersionProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_scoped_version_tools(self):
        with TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            path = project / ".eoc/mcp.json"
            path.parent.mkdir(mode=0o700)
            path.write_text(json.dumps({"schema_version": 1, "mcp": {"enabled": True, "server": {
                "profile": "developer", "version_tools": True,
                "capabilities": ["knowledge_read", "source_read", "source_discovery"]}}}))
            path.chmod(0o600)
            (project / "odoo").mkdir()
            (project / "odoo/release.py").write_text("version_info = (18, 0, 0)")
            host = load_host(ROOT, project)
            self.assertEqual(host.version, "18.0")
            async with session(host, "stdio") as (client, _, _):
                catalog = {tool.name: tool for tool in await list_tools(client)}
                self.assertTrue(TOOLS.keys() <= catalog.keys())
                for key in TOOLS:
                    args = {"id": "security.access.18"} if key == "eoc_compatibility_explain" else {}
                    result = await client.call_tool(key, args)
                    self.assertFalse(result.isError, key)
                    Draft202012Validator(catalog[key].outputSchema).validate(result.structuredContent)
                    payload = result.structuredContent["data"]
                    if key == "eoc_version_profile":
                        self.assertEqual(payload["series"], "18.0")
                        self.assertEqual(payload["runtime_verification"], "NOT RUN")
                bad = await client.call_tool("eoc_knowledge_search", {"version": "20.0", "query": "ORM"})
                self.assertEqual(bad.structuredContent["code"], "PERMISSION_DENIED")
