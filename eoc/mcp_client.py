"""Explicitly configured MCP reads. Importing this module never starts a process, network call or SDK."""

import asyncio
import logging
import os
import re
import sys
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from importlib.metadata import PackageNotFoundError, version
from tempfile import TemporaryDirectory

from .mcp_connectors import (
    FIXTURE,
    NAME,
    OPERATIONS,
    PIN,
    compare_odoo,
    compare_repository,
    connector_info,
    normalize_result,
    request_arguments,
    validate_connectors,
)
from .mcp_contract import SDK, MCPFault, redact
from .rules import read_json

__all__ = [
    "compare_odoo", "compare_repository", "connector_info", "fixture_connectors", "inspect_connector",
    "read_connector", "validate_connectors",
]
WIRE_BOUND = 2 * 1024 * 1024


@asynccontextmanager
async def _private_diagnostics():
    """The pinned SDK may log a malformed reply in full. Only silence this exchange's tasks."""
    private = ContextVar("private_connector_exchange", default=False)
    marker = private.set(True)
    loggers = [logging.getLogger(name) for name in (None, "client", "mcp.client.streamable_http", "httpx")]

    def outside_exchange(_record):
        return not private.get()

    for logger in loggers:
        logger.addFilter(outside_exchange)
    try:
        yield
    finally:
        for logger in loggers:
            logger.removeFilter(outside_exchange)
        private.reset(marker)


def fixture_connectors():
    """For explicit rehearsals only. Paths are constructed from this installation."""
    registry = {}
    for provider in ("odoo", "github", "gitlab"):
        mapping = {op: f"sample_{provider}_{op}" for op in sorted(OPERATIONS[provider])}
        registry[provider] = {
            "type": provider, "enabled": True, "fixture": True, "transport": "stdio",
            "command": sys.executable, "args": ["-I", "-B", str(FIXTURE), provider],
            "mappings": mapping, "allowlist": list(mapping.values()),
        }
    registry["odoo"].update(tickets=["EOC-MCP-DEMO-001"], models=["purchase.order"], projects=["demo"])
    for name, repository in (("github", "odoo/odoo"), ("gitlab", "demo/approval")):
        registry[name].update(repository=repository, revision=PIN, branch="20.0", paths=["addons/purchase/__manifest__.py"])
    return validate_connectors(registry)


def _secret(spec, connectors=None):
    if "token_env" not in spec:
        return ""
    token = os.environ.get(spec["token_env"])
    if not token or not re.fullmatch(r"[\x21-\x7e]{1,4096}", token):
        raise MCPFault("MISSING_CONFIGURATION", "Connector credential is missing or malformed.")
    reserved = {"EOC_MCP_HTTP_TOKEN"}
    reserved.update(peer["token_env"] for peer in (connectors or {}).values()
                    if "token_env" in peer and peer["token_env"] != spec["token_env"])
    if any(token == os.environ.get(ref) for ref in reserved):
        raise MCPFault("PERMISSION_DENIED", "Credential reuse across connector boundaries is prohibited.")
    return token


def _environment(spec, token, directory):
    # No ambient authentication state, login shell, project CWD, package path or proxy environment.
    env = {"HOME": directory, "PATH": os.defpath, "LANG": "C.UTF-8"}
    if token:
        env[spec.get("token_target", "MCP_ACCESS_TOKEN")] = token
    return env


@asynccontextmanager
async def _stdio(spec, token):
    """Use the SDK's typed session over a line-limited JSON-RPC transport."""
    import anyio
    from mcp.shared.message import SessionMessage
    from mcp.types import JSONRPCMessage

    with TemporaryDirectory() as work:
        child = await asyncio.create_subprocess_exec(
            spec["command"], *spec.get("args", []), stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, cwd=work,
            env=_environment(spec, token, work), limit=WIRE_BOUND, start_new_session=True,
        )
        deliver, receive = anyio.create_memory_object_stream(0)
        send, drain = anyio.create_memory_object_stream(0)

        async def reader():
            async with deliver:
                while True:
                    try:
                        line = await child.stdout.readline()
                    except ValueError as exc:
                        raise MCPFault("RESULT_TOO_LARGE") from exc
                    if not line:
                        return
                    await deliver.send(SessionMessage(JSONRPCMessage.model_validate_json(line)))

        async def writer():
            async with drain:
                async for item in drain:
                    child.stdin.write(item.message.model_dump_json(by_alias=True, exclude_none=True).encode() + b"\n")
                    await child.stdin.drain()

        try:
            async with anyio.create_task_group() as tasks:
                tasks.start_soon(reader)
                tasks.start_soon(writer)
                try:
                    yield receive, send
                finally:
                    tasks.cancel_scope.cancel()
        finally:
            child.stdin.close()
            try:
                await asyncio.wait_for(child.wait(), timeout=0.5)
            except TimeoutError:
                with suppress(ProcessLookupError):
                    child.kill()
                # A peer can stop mid-frame after filling the asyncio pipe buffer.
                # Drain bounded chunks after termination so Process.wait cannot deadlock.
                with asyncio.timeout(1):
                    while await child.stdout.read(65536):
                        pass
                    await child.wait()


@asynccontextmanager
async def _http(spec, token):
    """Constrain responses before the SDK consumes SSE or JSON. No redirects, proxies or shared cookies."""
    import httpx
    from mcp.client.streamable_http import streamable_http_client

    class BoundedStream(httpx.AsyncByteStream):
        def __init__(self, source):
            self.source = source

        async def __aiter__(self):
            total = 0
            async for chunk in self.source:
                total += len(chunk)
                if total > WIRE_BOUND:
                    raise MCPFault("RESULT_TOO_LARGE")
                yield chunk

        async def aclose(self):
            await self.source.aclose()

    class TrustedEndpoint(httpx.AsyncHTTPTransport):
        async def handle_async_request(self, request):
            if request.url != httpx.URL(spec["url"]):
                raise MCPFault("PERMISSION_DENIED", "Connector redirect refused.")
            response = await super().handle_async_request(request)
            if response.headers.get("content-encoding", "identity") != "identity" or response.is_redirect:
                await response.aclose()
                raise MCPFault("PERMISSION_DENIED", "Redirect or compressed response refused.")
            response.stream = BoundedStream(response.stream)
            return response

    headers = {"Accept-Encoding": "identity"}
    if token:
        headers["Authorization"] = "Bearer " + token
    async with (
        httpx.AsyncClient(headers=headers, timeout=spec["timeout"], follow_redirects=False, trust_env=False,
                          transport=TrustedEndpoint(trust_env=False)) as client,
        streamable_http_client(spec["url"], http_client=client) as streams,
    ):
        yield streams[:2]


async def _pages(session, capability):
    from mcp.types import PaginatedRequestParams

    method = {"tools": session.list_tools, "prompts": session.list_prompts, "resources": session.list_resources}[capability]
    entries = {}
    cursors = set()
    cursor = None
    size = 0
    for _ in range(12):
        result = await method(params=PaginatedRequestParams(cursor=cursor)) if cursor else await method()
        size += len(result.model_dump_json().encode())
        if size > WIRE_BOUND:
            raise MCPFault("RESULT_TOO_LARGE")
        for item in getattr(result, capability):
            key = str(item.uri) if capability == "resources" else item.name
            if key in entries or len(key) > 256:
                raise MCPFault("VALIDATION_FAILED", "Invalid or duplicate capability.")
            entries[key] = item
        cursor = result.nextCursor
        if not cursor:
            return entries
        if cursor in cursors or len(cursor) > 1024:
            raise MCPFault("VALIDATION_FAILED", "Invalid discovery cursor.")
        cursors.add(cursor)
    raise MCPFault("RESULT_TOO_LARGE", "Too many capability pages.")


def _validate_wire_arguments(tool, payload):
    from jsonschema import Draft202012Validator
    from referencing import Registry

    try:
        schema = tool.inputSchema
        Draft202012Validator.check_schema(schema)
        if not Draft202012Validator(schema, registry=Registry()).is_valid(payload):
            raise MCPFault("VALIDATION_FAILED", "The advertised input contract does not match the mapping.")
    except MCPFault:
        raise
    except Exception as exc:
        raise MCPFault("VALIDATION_FAILED", "Unsupported remote tool schema.") from exc


def _result_data(result, spec, operation):
    if result.isError:
        raise MCPFault("MISSING_EVIDENCE", "The upstream read did not succeed.")
    if len(result.model_dump_json(exclude_none=True).encode()) > spec["max_bytes"]:
        raise MCPFault("RESULT_TOO_LARGE")
    raw = result.structuredContent
    if raw is None and len(result.content) == 1 and result.content[0].type == "text":
        try:
            raw = read_json(result.content[0].text)
        except ValueError as exc:
            raise MCPFault("VALIDATION_FAILED", "Expected structured data or JSON text.") from exc
    if operation == "file" and spec["type"] == "github":
        # Only consume embedded file bytes. Resource links are never dereferenced.
        resources = [block.resource for block in result.content if block.type == "resource"]
        if len(resources) == 1:
            resource = resources[0]
            raw = ({"content": resource.text} if hasattr(resource, "text")
                   else {"content": resource.blob, "encoding": "base64"})
    return raw


async def _session(session, spec, name, operation, args, payload, token):
    init = await session.initialize()
    fixture = init.serverInfo.name.startswith("eoc-fixture-")
    if fixture != spec["fixture"]:
        raise MCPFault("VALIDATION_FAILED", "Configured evidence class differs from the server identity.")
    tools = await _pages(session, "tools") if init.capabilities.tools is not None else {}
    admitted = {k: t for k, t in tools.items() if k in spec["allowlist"] and NAME.fullmatch(k)
                and not (t.annotations and (t.annotations.readOnlyHint is False or t.annotations.destructiveHint is True))}
    if operation is None:
        prompts = await _pages(session, "prompts") if init.capabilities.prompts is not None else {}
        resources = await _pages(session, "resources") if init.capabilities.resources is not None else {}
        info = {"name": name, "provider": spec["type"], "status": "AVAILABLE", "protocol": init.protocolVersion,
                "tools": sorted(admitted), "fixture": spec["fixture"],
                "operations": sorted(k for k, v in spec["mappings"].items() if v in admitted),
                "resources": sorted(entry.name for entry in resources.values() if NAME.fullmatch(entry.name))[:spec["limit"]],
                "prompts": sorted(k for k in prompts if NAME.fullmatch(k))[:spec["limit"]]}
        return redact(info, secrets=(token,))
    tool = spec["mappings"][operation]
    if tool not in admitted:
        raise MCPFault("UNSUPPORTED_CAPABILITY", "The server did not advertise a compatible authorized tool.")
    _validate_wire_arguments(admitted[tool], payload)
    result = await session.call_tool(tool, payload)
    raw = _result_data(result, spec, operation)
    return normalize_result(spec, name, operation, args, raw, secrets=(token,))


def _fault(error):
    """AnyIO may wrap protocol errors. Never expose upstream diagnostic text to the caller."""
    if isinstance(error, BaseExceptionGroup):
        faults = [_fault(item) for item in error.exceptions]
        return next((f for f in faults if f.code != "CONNECTOR_UNAVAILABLE"), faults[0])
    if isinstance(error, MCPFault):
        return error
    if isinstance(error, TimeoutError) or type(error).__name__ in {"ConnectTimeout", "ReadTimeout", "WriteTimeout"}:
        return MCPFault("TIMEOUT")
    if isinstance(error, RuntimeError) and ("schema" in str(error) or "structured content" in str(error)):
        return MCPFault("VALIDATION_FAILED")
    if isinstance(error, RuntimeError) and "Unsupported protocol version" in str(error):
        return MCPFault("UNSUPPORTED_CAPABILITY")
    return MCPFault("CONNECTOR_UNAVAILABLE")


async def _run(connectors, name, operation=None, args=None):
    registry = validate_connectors(connectors)
    if not isinstance(name, str) or name not in registry:
        raise MCPFault("MISSING_CONFIGURATION")
    spec = registry[name]
    if not spec["enabled"]:
        raise MCPFault("CONNECTOR_UNAVAILABLE", "The named connector is disabled.")
    payload = request_arguments(spec, operation, args) if operation is not None else {}
    token = _secret(spec, registry)
    try:
        if version("mcp") != SDK:
            raise MCPFault("MISSING_CONFIGURATION", "Connector SDK version does not match the host pin.")
        from mcp import ClientSession
    except (ImportError, PackageNotFoundError):
        raise MCPFault("MISSING_CONFIGURATION", "Install the pinned MCP extra for connector operations.") from None
    transport = _stdio if spec["transport"] == "stdio" else _http
    for attempt in range(spec["retries"] + 1):
        try:
            async with (
                _private_diagnostics(),
                asyncio.timeout(spec["timeout"]),
                transport(spec, token) as (incoming, outgoing),
                ClientSession(incoming, outgoing) as session,
            ):
                return await _session(session, spec, name, operation, args, payload, token)
        except Exception as exc:  # noqa: BLE001 - isolate foreign SDK errors at the connector boundary.
            failure = _fault(exc)
        if failure.code not in {"CONNECTOR_UNAVAILABLE", "TIMEOUT"} or attempt == spec["retries"]:
            raise failure
        await asyncio.sleep(0.05 * (attempt + 1))


async def inspect_connector(connectors, name):
    """Initialize, negotiate, discover the filtered surface, then disconnect."""
    return await _run(connectors, name)


async def read_connector(connectors, name, operation, arguments):
    """Negotiate and issue one scoped read. Every request opens a distinct connection."""
    if not isinstance(operation, str):
        raise MCPFault("VALIDATION_FAILED")
    return await _run(connectors, name, operation, arguments)

