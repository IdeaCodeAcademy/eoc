"""One local, read-only knowledge call under the treatment interpreter and OS sandbox."""

import asyncio
import json
import os
import sys
import tomllib
from pathlib import Path


async def check():
    from mcp.client.stdio import stdio_client

    from eoc.mcp_probe import list_tools
    from mcp import ClientSession, StdioServerParameters

    work = Path.cwd()
    record = tomllib.loads((work / ".codex/config.toml").read_text(encoding="utf-8"))["mcp_servers"]["eoc"]
    args = ["-B", "-m", "eoc", "mcp", "serve", "--project", str(work), "--profile", "developer",
            "--transport", "stdio"]
    if record["command"] != sys.executable or record["args"] != args:
        raise ValueError("Unexpected project registration.")
    server = StdioServerParameters(command=sys.executable, args=["-I", *args], cwd=str(work),
                                  env={"PATH": os.defpath})
    async with asyncio.timeout(20), stdio_client(server) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = sorted(t.name for t in await list_tools(client))
        response = await client.call_tool("eoc_knowledge_search", {"query": "module access rights", "limit": 1})
        success = tools == record["enabled_tools"] and not response.isError and response.structuredContent["data"]["items"]
        return {"status": "PASS" if success else "FAIL", "tools": len(tools), "transport": "stdio"}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(check())))
