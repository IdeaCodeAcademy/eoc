"""Optional official MCP SDK server. No plugin code runs during import."""

import asyncio
import hmac
import logging
import os
import re
import sys
from importlib.metadata import PackageNotFoundError, version

from .distribution import NAME, VERSION
from .mcp_contract import SDK, MCPFault, encoded
from .mcp_dispatch import (
    descriptor,
    dispatch,
    prompt,
    prompts,
    registry,
    resource,
    resources,
)

PAGE = 20
MAX_INPUT = 65536


def require_sdk():
    try:
        if version("mcp") == SDK:
            return
    except PackageNotFoundError:
        pass
    raise MCPFault("MISSING_CONFIGURATION", f"Install the optional mcp=={SDK} dependencies first.")


def build_server(host):
    require_sdk()
    from mcp.server.lowlevel import Server
    from mcp.server.lowlevel.helper_types import ReadResourceContents
    from mcp.shared.exceptions import McpError

    from mcp import types

    server = Server(NAME, version=VERSION)
    tools = [types.Tool(**descriptor(host, name, spec)) for name, spec in sorted(registry(host).items())]
    entries = resources(host)
    recipes = [types.Prompt(**item) for item in prompts(host)]

    def error(code):
        return McpError(types.ErrorData(code=types.INVALID_PARAMS, message=code))

    def page(request, records, kind):
        cursor = request.params.cursor if request and request.params else None
        start = 0
        if cursor is not None:
            match = re.fullmatch(kind + r"-([1-9][0-9]{0,3})", cursor)
            if not match or int(match[1]) >= len(records) or int(match[1]) % PAGE:
                raise error("VALIDATION_FAILED")
            start = int(match[1])
        end = start + PAGE
        return records[start:end], f"{kind}-{end}" if end < len(records) else None

    @server.list_tools()
    async def advertised(request: types.ListToolsRequest):
        items, cursor = page(request, tools, "tools")
        return types.ListToolsResult(tools=items, nextCursor=cursor)

    # Our validator runs before dispatch and never echoes invalid arguments.
    @server.call_tool(validate_input=False)
    async def call(name, arguments):
        result = await dispatch(host, name, arguments)
        return types.CallToolResult(content=[types.TextContent(type="text", text=encoded(result).decode())],
                                    structuredContent=result, isError=not result["ok"])

    @server.list_resources()
    async def list_resources(request: types.ListResourcesRequest):
        items, cursor = page(request, [types.Resource(**item) for item in entries if "uri" in item], "resources")
        return types.ListResourcesResult(resources=items, nextCursor=cursor)

    @server.list_resource_templates()
    async def templates():
        return [types.ResourceTemplate(**item) for item in entries if "uriTemplate" in item]

    @server.read_resource()
    async def read(uri):
        try:
            result = await resource(host, str(uri))
        except MCPFault as exc:
            raise error(exc.code) from None
        return [ReadResourceContents(encoded(result).decode(), "application/json")]

    @server.list_prompts()
    async def list_prompts(request: types.ListPromptsRequest):
        items, cursor = page(request, recipes, "prompts")
        return types.ListPromptsResult(prompts=items, nextCursor=cursor)

    @server.get_prompt()
    async def get_prompt(name, arguments):
        try:
            body = await prompt(host, name, arguments or {})
        except MCPFault as exc:
            raise error(exc.code) from None
        message = types.PromptMessage(role="user", content=types.TextContent(type="text", text=body))
        return types.GetPromptResult(messages=[message])

    return server


async def _lines():
    while True:
        chunk = await asyncio.to_thread(sys.stdin.buffer.readline, MAX_INPUT + 1)
        if not chunk:
            return
        if len(chunk) > MAX_INPUT:
            while chunk and not chunk.endswith(b"\n"):
                chunk = await asyncio.to_thread(sys.stdin.buffer.readline, MAX_INPUT + 1)
            yield "{}"
        else:
            yield chunk.decode("utf-8", "replace")


async def stdio(host):
    server = build_server(host)
    from mcp.server.stdio import stdio_server

    async with stdio_server(stdin=_lines()) as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def http_app(host, port, token):
    server = build_server(host)
    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
    from mcp.server.transport_security import TransportSecuritySettings
    from starlette.responses import Response

    if not token or not re.fullmatch(r"[\x21-\x7e]{32,256}", token):
        raise MCPFault("MISSING_CONFIGURATION", "Set a private EOC_MCP_HTTP_TOKEN of at least 32 ASCII characters.")
    target = f"127.0.0.1:{port}"
    settings = TransportSecuritySettings(allowed_hosts=[target], allowed_origins=["http://" + target])
    manager = StreamableHTTPSessionManager(app=server, json_response=True, security_settings=settings,
                                          max_sessions=32, session_idle_timeout=120, max_request_body_size=MAX_INPUT)

    async def app(scope, receive, send):
        if scope["type"] == "lifespan":
            async with manager.run():
                await receive()
                await send({"type": "lifespan.startup.complete"})
                await receive()
            await send({"type": "lifespan.shutdown.complete"})
            return
        headers = scope["headers"]
        auth = [v for k, v in headers if k == b"authorization"]
        if scope["path"] != "/mcp" or scope["query_string"]:
            status = 404
        elif (any(k == b"origin" and v != ("http://" + target).encode() for k, v in headers)
              or [v for k, v in headers if k == b"host"] != [target.encode()]):
            status = 403
        elif len(auth) != 1 or not hmac.compare_digest(auth[0], ("Bearer " + token).encode()):
            status = 401
        else:
            await manager.handle_request(scope, receive, send)
            return
        await Response(status_code=status)(scope, receive, send)
    return app


def serve(host, address, port):
    if address != "127.0.0.1" or not 1 <= port <= 65535:
        raise MCPFault("PERMISSION_DENIED", "Only IPv4 loopback is supported.")
    # SDK validation logs can include raw inputs. Keep them out of both protocol and diagnostics.
    logging.disable(logging.CRITICAL)
    if host.transport == "stdio":
        asyncio.run(stdio(host))
    else:
        app = http_app(host, port, os.environ.get("EOC_MCP_HTTP_TOKEN"))
        import uvicorn

        uvicorn.run(app, host=address, port=port, proxy_headers=False, access_log=False, ws="none",
                    log_config=None, limit_concurrency=64, timeout_graceful_shutdown=5)

