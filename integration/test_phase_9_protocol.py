"""SDK integration tests. No external endpoint or native model is contacted."""

import asyncio
import json
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from jsonschema import Draft202012Validator
from mcp.shared.exceptions import McpError
from mcp.shared.version import SUPPORTED_PROTOCOL_VERSIONS
from pydantic import AnyUrl

from eoc.mcp_client import fixture_connectors
from eoc.mcp_contract import PROTOCOL
from eoc.mcp_dispatch import registry
from eoc.mcp_policy import load_host
from eoc.mcp_probe import list_tools, loopback, probe, session

ROOT = Path(__file__).resolve().parents[1]


class ProtocolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.host = load_host(ROOT, self.project, profile="developer")

    async def test_a_stdio(self):
        self.assertEqual((await probe(self.host, "stdio"))["calls"]["eoc_project_status"], "PASS")

    async def test_b_http(self):
        result = await probe(self.host, "streamable-http")
        self.assertEqual(result["protocol"], PROTOCOL)
        self.assertEqual(result["calls"]["eoc_knowledge_search"], "PASS")

    async def test_connector_bridge(self):
        allowed = {"eoc_connector_list": {}, "eoc_connector_status": {"name": "odoo"},
                   "eoc_connector_capabilities": {"name": "odoo"},
                   "eoc_ticket_read": {"name": "odoo", "ticket_id": "EOC-MCP-DEMO-001"}}
        settings = {"profile": "custom", "custom_tools": list(allowed),
                    "capabilities": ["knowledge_read", "connector_read", "external_read"]}
        path = self.project / ".eoc/mcp.json"
        path.parent.mkdir(mode=0o700)
        path.write_text(json.dumps({"schema_version": 1, "mcp": {
            "enabled": True, "server": settings, "connectors": fixture_connectors()}}))
        path.chmod(0o600)
        host = load_host(ROOT, self.project)
        async with session(host, "stdio") as (client, _, _):
            tools = {tool.name: tool for tool in await list_tools(client)}
            self.assertEqual(set(tools), set(allowed))
            for name, args in allowed.items():
                result = await client.call_tool(name, args)
                self.assertFalse(result.isError, name)
                Draft202012Validator(tools[name].outputSchema).validate(result.structuredContent)
            ticket = result.structuredContent["data"]
            self.assertTrue(ticket["fixture"])
            self.assertEqual(ticket["data"]["ticket_id"], "EOC-MCP-DEMO-001")
            denied = await client.call_tool("eoc_ticket_read", {"name": "odoo", "ticket_id": "OTHER"})
            self.assertEqual(denied.structuredContent["code"], "PERMISSION_DENIED")

    async def process(self):
        return await asyncio.create_subprocess_exec(
            sys.executable, "-B", "-m", "eoc", "mcp", "serve", "--project", str(self.project),
            cwd=ROOT, env={"PATH": os.defpath}, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)

    async def send(self, child, method, params, uid=None):
        data = {"jsonrpc": "2.0", "method": method, "params": params}
        if uid is not None:
            data["id"] = uid
        child.stdin.write(json.dumps(data).encode() + b"\n")
        await child.stdin.drain()

    async def read(self, child):
        return json.loads(await asyncio.wait_for(child.stdout.readline(), 15))

    async def initialize(self, child, version):
        await self.send(child, "initialize", {"protocolVersion": version, "capabilities": {},
                                             "clientInfo": {"name": "test-client", "version": "1"}}, 1)
        result = (await self.read(child))["result"]
        self.assertTrue({"tools", "resources", "prompts"} <= result["capabilities"].keys())
        await self.send(child, "notifications/initialized", {})
        return result["protocolVersion"]

    async def shutdown(self, child):
        child.stdin.close()
        self.assertEqual(await asyncio.wait_for(child.wait(), 15), 0)

    async def test_c_negotiation(self):
        for version in (*SUPPORTED_PROTOCOL_VERSIONS, "unsupported"):
            child = await self.process()
            try:
                answer = await self.initialize(child, version)
                self.assertEqual(answer, PROTOCOL if version == "unsupported" else version)
            finally:
                await self.shutdown(child)

    async def test_d_pagination(self):
        async with session(self.host, "stdio") as (client, _, _):
            page = await client.list_tools()
            self.assertTrue(page.nextCursor)
            tools = await list_tools(client)
            self.assertEqual(len(tools), len(registry(self.host)))
            self.assertEqual({tool.name for tool in tools}, set(registry(self.host)))
            for tool in tools:
                self.assertTrue(tool.annotations.readOnlyHint)
                Draft202012Validator.check_schema(tool.inputSchema)
                Draft202012Validator.check_schema(tool.outputSchema)
            with self.assertRaises(McpError):
                await client.list_tools(cursor="../invalid")

    async def test_e_invocation(self):
        async with session(self.host, "streamable-http") as (client, _, _):
            contract = next(row for row in await list_tools(client) if row.name == "eoc_knowledge_search")
            result = await client.call_tool(contract.name, {"query": "purchase approval", "limit": 1})
            Draft202012Validator(contract.outputSchema).validate(result.structuredContent)
            self.assertEqual(len(result.structuredContent["data"]["items"]), 1)
            duplicate = await client.call_tool(contract.name, {"query": "purchase approval", "limit": 1})
            self.assertEqual(result.structuredContent, duplicate.structuredContent)
            self.assertFalse((self.project / ".eoc").exists())

    async def test_f_resource(self):
        async with session(self.host, "stdio") as (client, _, _):
            self.assertEqual(str((await client.list_resources()).resources[0].uri), "eoc://project/status")
            templates = (await client.list_resource_templates()).resourceTemplates
            self.assertIn("eoc://rules/{id}", [item.uriTemplate for item in templates])
            result = await client.read_resource(AnyUrl("eoc://rules/EOC-SEC-001"))
            self.assertEqual(json.loads(result.contents[0].text)["data"]["id"], "EOC-SEC-001")

    async def test_g_prompt(self):
        async with session(self.host, "stdio") as (client, _, _):
            names = {row.name for row in (await client.list_prompts()).prompts}
            self.assertIn("module_design", names)
            self.assertNotIn("lesson_retrieval", names)
            result = await client.get_prompt("module_design", {"query": "ဝယ်ယူမှု အတည်ပြုချက်"})
            self.assertIn("ဝယ်ယူမှု", result.messages[0].content.text)
            with self.assertRaises(McpError):
                await client.get_prompt("module_design", {"query": "demo", "grant": "all"})

    async def test_h_invalid(self):
        async with session(self.host, "stdio") as (client, _, _):
            for args in ({"project": "private"}, {"profile": "qa"}, {"query": "demo", "limit": True}):
                response = await client.call_tool("eoc_knowledge_search", args)
                self.assertTrue(response.isError)
                self.assertEqual(response.structuredContent["code"], "VALIDATION_FAILED")
                self.assertNotIn("private", response.content[0].text)

    async def test_i_unknown(self):
        async with session(self.host, "stdio") as (client, _, _):
            for name, code in [("eoc_test_results", "PERMISSION_DENIED"), ("eoc_deploy", "UNSUPPORTED_CAPABILITY")]:
                result = await client.call_tool(name, {})
                self.assertTrue(result.isError)
                self.assertEqual(result.structuredContent["code"], code)

    async def test_n_scope(self):
        async with session(self.host, "stdio") as (client, _, _):
            for uri in ("eoc://other/status", "eoc://memory/mem-other", "file:///etc/hosts", "eoc://rules/%2e%2e"):
                with self.assertRaises(McpError):
                    await client.read_resource(AnyUrl(uri))

    async def test_cancellation(self):
        child = await self.process()
        try:
            await self.initialize(child, PROTOCOL)
            await self.send(child, "tools/call", {"name": "eoc_context_build",
                                                  "arguments": {"query": "purchase", "include_skills": True}}, 2)
            await asyncio.sleep(0.008)
            await self.send(child, "notifications/cancelled", {"requestId": 2, "reason": "test"})
            reply = await self.read(child)
            self.assertEqual(reply["id"], 2)
            self.assertIn("cancel", reply["error"]["message"].lower())
            await self.send(child, "ping", {}, 3)
            self.assertEqual((await self.read(child))["id"], 3)
        finally:
            await self.shutdown(child)

    async def test_loopback_authentication_and_origin(self):
        async with loopback(self.host) as (url, key), httpx.AsyncClient(trust_env=False) as http:
            headers = {"Authorization": "Bearer " + key}
            self.assertEqual((await http.post(url)).status_code, 401)
            for change in ({"Origin": "https://invalid.test"}, {"Host": "invalid.test"}):
                self.assertEqual((await http.post(url, headers={**headers, **change})).status_code, 403)
            self.assertEqual((await http.post(url + "?extra", headers=headers)).status_code, 404)
            response = await http.post(url, headers={**headers, "Content-Type": "application/json",
                                                      "Accept": "application/json, text/event-stream"},
                                       content=b"x"*70000)
            self.assertEqual(response.status_code, 413)

