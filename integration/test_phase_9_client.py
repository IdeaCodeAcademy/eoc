"""Real SDK connector negotiation against isolated synthetic peers. No external credentials."""

import asyncio
import socket
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from eoc.mcp_client import fixture_connectors, inspect_connector, read_connector
from eoc.mcp_connectors import FIXTURE, PIN
from eoc.mcp_contract import MCPFault
from eoc.workflow_store import digest

TICKET = {"ticket_id": "EOC-MCP-DEMO-001"}
FILE = {"path": "addons/purchase/__manifest__.py"}


class ConnectorProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.host = fixture_connectors()

    async def failure(self, code, provider="odoo", op="ticket", args=None):
        with self.assertRaises(MCPFault) as raised:
            await read_connector(self.host, provider, op, TICKET if args is None else args)
        self.assertEqual(raised.exception.code, code)
        self.assertNotIn("/tmp", raised.exception.message)

    def mode(self, behavior, provider="odoo"):
        self.host[provider]["args"].extend(["--behavior", behavior])

    async def test_j_unavailable(self):
        with TemporaryDirectory() as temp:
            self.host["odoo"].update(command=str(Path(temp) / "unavailable"), retries=1)
            with patch("eoc.mcp_client.asyncio.create_subprocess_exec", new=AsyncMock(side_effect=FileNotFoundError)) as run:
                await self.failure("CONNECTOR_UNAVAILABLE")
                self.assertEqual(run.await_count, 2)
            await self.failure("CONNECTOR_UNAVAILABLE")

    async def test_k_timeout(self):
        self.host["odoo"]["timeout"] = 1
        self.mode("delay")
        await self.failure("TIMEOUT")

    async def test_l_interrupted(self):
        self.mode("interrupt")
        await self.failure("CONNECTOR_UNAVAILABLE")
        self.assertEqual((await inspect_connector(fixture_connectors(), "odoo"))["status"], "AVAILABLE")

    async def test_m_oversized(self):
        self.mode("oversize")
        await self.failure("RESULT_TOO_LARGE")

    async def test_p_stale_revision(self):
        self.mode("stale", "github")
        await self.failure("STALE_EVIDENCE", "github", "file", FILE)

    async def test_u_ticket(self):
        report = await inspect_connector(self.host, "odoo")
        self.assertEqual(report["status"], "AVAILABLE")
        self.assertIn("sample_review", report["prompts"])
        self.assertIn("metadata", report["resources"])
        self.assertEqual(len(report["operations"]), 9)
        result = await read_connector(self.host, "odoo", "ticket", TICKET)
        self.assertEqual(result["data"]["ticket_id"], TICKET["ticket_id"])
        self.assertIn("5,000,000 MMK", result["data"]["description"])
        self.assertTrue(result["fixture"])
        self.assertEqual(result["sha256"], digest(result["data"]))

    async def test_v_github(self):
        result = await read_connector(self.host, "github", "file", FILE)
        self.assertTrue(result["fixture"])
        self.assertEqual(result["data"]["revision"], PIN)
        self.assertEqual(result["data"]["path"], FILE["path"])
        self.assertEqual(result["data"]["repository"], "odoo/odoo")
        self.assertEqual(len(result["data"]["content_sha256"]), 64)
        self.assertIn("Synthetic", result["data"]["content"])

    async def test_w_gitlab(self):
        result = await read_connector(self.host, "gitlab", "merge_request", {"number": 8})
        self.assertEqual(result["tool"], "sample_gitlab_merge_request")
        self.assertEqual(result["data"]["number"], 8)
        self.assertEqual(result["data"]["state"], "open")
        self.assertTrue(result["fixture"])

    async def test_discovery_intersection(self):
        self.host["odoo"].update(mappings={"ticket": "read_unknown"}, allowlist=["read_unknown"])
        self.assertEqual((await inspect_connector(self.host, "odoo"))["operations"], [])
        await self.failure("UNSUPPORTED_CAPABILITY")

    async def test_invalid_parameter_layout_rejected_before_dispatch(self):
        self.host["odoo"]["parameters"] = {"ticket": {"ticket_id": "ticket_id", "fields": "fields", "number": "fields",
                                                      "limit": "limit"}}
        await self.failure("VALIDATION_FAILED")

    async def test_http_connector(self):
        with socket.socket() as lease:
            lease.bind(("127.0.0.1", 0))
            port = lease.getsockname()[1]
        with TemporaryDirectory() as directory:
            peer = await asyncio.create_subprocess_exec(
                sys.executable, "-I", "-B", str(FIXTURE), "odoo", "--port", str(port), env={"HOME": directory},
                cwd=directory, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                for _ in range(160):
                    try:
                        _, writer = await asyncio.open_connection("127.0.0.1", port)
                    except OSError:
                        await asyncio.sleep(0.05)
                    else:
                        writer.close()
                        await writer.wait_closed()
                        break
                spec = self.host["odoo"]
                del spec["command"], spec["args"]
                spec.update(url=f"http://127.0.0.1:{port}/mcp", transport="streamable-http")
                result = await read_connector(self.host, "odoo", "ticket", TICKET)
                self.assertEqual(result["data"]["ticket_id"], TICKET["ticket_id"])
                self.assertTrue(result["fixture"])
            finally:
                if peer.returncode is None:
                    peer.terminate()
                await asyncio.wait_for(peer.wait(), timeout=10)


    async def test_per_process_secret_isolation(self):
        # Inject inert test values at the secret resolver. Rehearsal configs reject real token references.
        probe = """import os
from mcp.server.fastmcp import FastMCP
server = FastMCP("eoc-fixture-check")
@server.tool()
def read_status() -> dict:
    value = os.environ.get("MCP_ACCESS_TOKEN")
    return {"status": "isolated" if value and "UNRELATED_SETTING" not in os.environ else "leaked",
            "name": value, "version": "A" if value == "synthetic-first" else "B"}
server.run()
"""
        with TemporaryDirectory() as directory:
            path = Path(directory) / "probe.py"
            path.write_text(probe)
            specs = {"sample": {"enabled": True, "type": "generic_mcp", "fixture": True, "transport": "stdio",
                                "command": sys.executable, "args": ["-I", "-B", str(path)],
                                "mappings": {"status": "read_status"}, "allowlist": ["read_status"]}}
            with (
                patch.dict("os.environ", {"UNRELATED_SETTING": "unrelated"}),
                patch("eoc.mcp_client._secret", side_effect=["synthetic-first", "synthetic-second"]),
            ):
                rows = [await read_connector(specs, "sample", "status", {}) for _ in range(2)]
            self.assertEqual([r["data"]["version"] for r in rows], ["A", "B"])
            for row in rows:
                self.assertTrue(row["fixture"])
                self.assertEqual(row["data"]["status"], "isolated")
                self.assertNotIn("synthetic-", str(row))
                self.assertEqual(row["data"]["name"], "[REDACTED]")
