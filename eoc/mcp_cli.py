"""Operator CLI for EOC MCP. Transport and client SDK imports stay optional."""

import asyncio
import json
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .mcp_contract import ERRORS, PROFILES, PROTOCOL, SDK, MCPFault, encoded, redact
from .mcp_dispatch import catalog, descriptor, prompts, registry, resources
from .mcp_policy import load_host


def add_mcp_parser(groups):
    parser = groups.add_parser("mcp", help="serve scoped engineering reads and inspect configured MCP peers")
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("serve", "status", "doctor", "validate", "test", "report", "tools", "resources", "prompts", "connectors"):
        cmd = actions.add_parser(name)
        if name in ("tools", "resources", "prompts", "connectors"):
            choices = ["list", "status", "inspect"] if name == "connectors" else ["list"]
            cmd.add_argument("operation", choices=choices)
        if name == "connectors":
            cmd.add_argument("name", nargs="?")
            cmd.add_argument("--connector")
        if name == "serve":
            cmd.add_argument("--host", default="127.0.0.1")
            cmd.add_argument("--port", type=int, default=8765)
        cmd.add_argument("--transport", choices=("stdio", "streamable-http"))
        cmd.add_argument("--profile", choices=PROFILES, type=str.lower)
        cmd.add_argument("--project", type=Path, default=Path.cwd())
        cmd.add_argument("--timeout", type=float)
        cmd.add_argument("--limit", type=int)
        cmd.add_argument("--read-only", action="store_true", help="affirm immutable Phase 9 read-only policy")
        cmd.add_argument("--format", choices=("json", "text"), default="json")
        cmd.add_argument("--explain", action="store_true", help="include tool contracts and boundary details")


def _installed():
    try:
        return version("mcp")
    except PackageNotFoundError:
        return None


def _report(host, action, explain):
    tools = registry(host)
    rows = [descriptor(host, name, spec) for name, spec in sorted(tools.items())]
    if action == "tools":
        return rows if explain else [{"name": item["name"], "description": item["description"]} for item in rows]
    if action == "resources":
        return resources(host)
    if action == "prompts":
        return prompts(host)
    if action in ("validate", "doctor"):
        contracts = {**catalog(), **tools}
        if not tools or any(not spec.description or spec.schema.get("additionalProperties") is not False
                            or spec.schema.get("type") != "object" for spec in contracts.values()):
            raise MCPFault("VALIDATION_FAILED")
        if _installed() == SDK:
            from jsonschema import Draft202012Validator

            for name, spec in contracts.items():
                item = descriptor(host, name, spec)
                for key in ("inputSchema", "outputSchema"):
                    Draft202012Validator.check_schema(item[key])
        elif action == "doctor":
            raise MCPFault("MISSING_CONFIGURATION")
    result = {"status": "PASS", "profile": host.profile, "transport": host.transport, "read_only": True,
              "protocol_target": PROTOCOL, "sdk_required": SDK, "sdk_installed": _installed(),
              "tools": len(tools), "resources_and_templates": len(resources(host)), "prompts": len(prompts(host)),
              "connectors": len(host.connectors), "audit": host.audit, "server_liveness": "NOT RUN"}
    if explain or action == "report":
        result.update(capabilities=sorted(host.capabilities), catalog_bytes=len(encoded(rows)),
                      estimate_units=(len(encoded(rows))+3)//4, timeout=host.timeout, max_bytes=host.max_bytes,
                      limit=host.limit, external_writes="BLOCKED", production_release="BLOCKED")
    return result


def _execute(args):
    host = load_host(args.root, args.project, profile=args.profile, timeout=args.timeout, limit=args.limit,
                     transport=args.transport)
    if args.action == "serve":
        from .mcp_server import serve

        serve(host, args.host, args.port)
        return None
    if args.action == "test":
        from .mcp_probe import probe

        return asyncio.run(probe(host, host.transport))
    if args.action == "connectors":
        from .mcp_client import connector_info, inspect_connector

        name = args.name or args.connector
        if args.name and args.connector and args.name != args.connector:
            raise MCPFault("VALIDATION_FAILED")
        if args.operation == "inspect":
            if not name or name not in host.connectors:
                raise MCPFault("MISSING_CONFIGURATION")
            if "eoc_connector_capabilities" not in registry(host):
                raise MCPFault("PERMISSION_DENIED")
            return redact(asyncio.run(inspect_connector(host.connectors, name)))
        if "connector_read" not in host.capabilities:
            raise MCPFault("PERMISSION_DENIED")
        items = connector_info(host.connectors)
        if name and name not in host.connectors:
            raise MCPFault("MISSING_CONFIGURATION")
        return [item for item in items if not name or item["name"] == name]
    return _report(host, args.action, args.explain)


def run_mcp(args):
    try:
        result = _execute(args)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2 if args.format == "text" else None, sort_keys=True))
        return 0
    except MCPFault as exc:
        code = exc.code if exc.code in ERRORS else "INTERNAL_ERROR"
    except (ValueError, OSError, TypeError, RecursionError):
        code = "VALIDATION_FAILED"
    except (ImportError, PackageNotFoundError):
        code = "MISSING_CONFIGURATION"
    except Exception:  # noqa: BLE001 -- redact transport or SDK failures before CLI output
        code = "CONNECTOR_UNAVAILABLE"
    print(json.dumps({"status": "BLOCKED" if code in {"MISSING_CONFIGURATION", "PERMISSION_DENIED"} else "FAIL",
                      "code": code, "message": ERRORS[code]}), file=sys.stderr)
    return 2 if code == "VALIDATION_FAILED" else 3 if code in {"MISSING_CONFIGURATION", "PERMISSION_DENIED"} else 1

