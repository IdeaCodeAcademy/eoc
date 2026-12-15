"""Real SDK clients against isolated local EOC transports. No external destinations."""

import asyncio
import os
import secrets
import socket
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta
from time import perf_counter

from .mcp_contract import MCPFault
from .mcp_server import require_sdk


def _command(host, transport):
    return ["-B", "-m", "eoc", "mcp", "serve", "--project", str(host.project), "--profile", host.profile,
            "--transport", transport, "--timeout", str(host.timeout), "--limit", str(host.limit)]


@asynccontextmanager
async def loopback(host):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = secrets.token_urlsafe(36)
    proc = await asyncio.create_subprocess_exec(
        sys.executable, *_command(host, "streamable-http"), "--port", str(port), cwd=host.root,
        env={"PATH": os.defpath, "EOC_MCP_HTTP_TOKEN": key}, stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL, stdin=asyncio.subprocess.DEVNULL)
    try:
        async with asyncio.timeout(max(10, host.timeout)):
            while True:
                if proc.returncode is not None:
                    raise MCPFault("CONNECTOR_UNAVAILABLE")
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", port)
                except OSError:
                    await asyncio.sleep(0.02)
                else:
                    writer.close()
                    await writer.wait_closed()
                    break
        yield f"http://127.0.0.1:{port}/mcp", key
    finally:
        if proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), 7)
            except TimeoutError:
                proc.kill()
                await proc.wait()


@asynccontextmanager
async def session(host, transport):
    require_sdk()
    import httpx
    from mcp.client.stdio import stdio_client
    from mcp.client.streamable_http import streamable_http_client

    from mcp import ClientSession, StdioServerParameters

    async with AsyncExitStack() as stack:
        start = perf_counter()
        if transport == "stdio":
            params = StdioServerParameters(command=sys.executable, args=_command(host, transport), cwd=host.root,
                                          env={"PATH": os.defpath})
            streams = await stack.enter_async_context(stdio_client(params))
        elif transport == "streamable-http":
            url, key = await stack.enter_async_context(loopback(host))
            http = await stack.enter_async_context(httpx.AsyncClient(
                trust_env=False, headers={"Authorization": "Bearer " + key}, timeout=max(10, host.timeout)))
            streams = await stack.enter_async_context(streamable_http_client(url, http_client=http))
        else:
            raise MCPFault("VALIDATION_FAILED")
        client = await stack.enter_async_context(ClientSession(
            *streams[:2], read_timeout_seconds=timedelta(seconds=max(10, host.timeout + 2))))
        ready = perf_counter()
        hello = await client.initialize()
        end = perf_counter()
        yield client, hello, {"startup_ms": (ready-start)*1000, "initialize_ms": (end-ready)*1000,
                              "ready_ms": (end-start)*1000}


async def list_tools(client):
    items, cursor = [], None
    for _ in range(10):
        page = await client.list_tools(cursor=cursor)
        items.extend(page.tools)
        if not page.nextCursor:
            return items
        cursor = page.nextCursor
    raise MCPFault("RESULT_TOO_LARGE")


async def probe(host, transport):
    async with session(host, transport) as (client, hello, timings):
        await client.send_ping()
        tools = await list_tools(client)
        names = {item.name for item in tools}
        from .mcp_dispatch import registry

        if names != set(registry(host)) or len(names) != len(tools):
            raise MCPFault("VALIDATION_FAILED")
        checks = {}
        for name, arguments in [("eoc_project_status", {}), ("eoc_knowledge_search", {"query": "purchase approval"})]:
            if name in names:
                result = await client.call_tool(name, arguments)
                if result.isError or not (result.structuredContent or {}).get("ok"):
                    raise MCPFault("VALIDATION_FAILED")
                checks[name] = "PASS"
        return {"status": "PASS", "transport": transport, "protocol": hello.protocolVersion, "timing": timings,
                "server": hello.serverInfo.name, "tools": len(tools), "calls": checks,
                "resources": len((await client.list_resources()).resources),
                "templates": len((await client.list_resource_templates()).resourceTemplates),
                "prompts": len((await client.list_prompts()).prompts)}

