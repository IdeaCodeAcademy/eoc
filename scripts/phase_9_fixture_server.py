"""Disposable, read-only MCP fixture with fictional operations and unrelated naming conventions."""

import argparse
import asyncio
import os

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

PIN = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
TICKET = "EOC-MCP-DEMO-001"
TITLE = "Purchase approval based on company threshold"
CRITERIA = [
    "Company A requires manager approval for purchase orders of 5,000,000 MMK or more.",
    "Company B must retain its existing behavior.",
]
OPERATIONS = {
    "odoo": ("ticket", "model", "criteria", "server", "version", "modules", "fields", "project", "stages"),
    "github": ("repository", "branch", "commit", "file", "issue", "pull_request", "changed_files", "compare", "ci"),
    "gitlab": ("project", "branch", "commit", "file", "issue", "merge_request", "diffs", "pipeline", "test_report"),
}


def odoo(operation, ticket_id, model, project, fields, limit):
    if ticket_id and ticket_id != TICKET or model and model != "purchase.order" or project and project != "demo":
        raise ValueError("Unknown fixture record")
    if operation in ("ticket", "criteria"):
        data = {"ticket_id": TICKET, "title": TITLE, "description": " ".join(CRITERIA),
                "acceptance_criteria": CRITERIA, "stage": "Analysis"}
    elif operation in ("model", "fields"):
        data = {"model": "purchase.order", "fields": ["company_id", "amount_total", "state"],
                "installed": True, "version": "20.0", "permissions": "UNKNOWN", "company_configuration": "UNKNOWN"}
    else:
        data = {"project": "demo", "name": "Fictional sample", "stages": ["Analysis", "Review"], "stage": "Analysis",
                "modules": ["base", "purchase"], "version": "20.0"}
    return {k: v[:limit] if isinstance(v, list) else v for k, v in data.items() if k in fields}


def repository_data(provider, operation, repository, branch, revision, path, number):
    expected = "demo/approval" if provider == "gitlab" else "odoo/odoo"
    if (repository, branch, revision) != (expected, "20.0", PIN):
        raise ValueError("Unknown fixture target")
    data = {"repository": expected, "branch": branch, "revision": revision}
    if operation == "file":
        if path != "addons/purchase/__manifest__.py":
            raise ValueError("Unknown fixture file")
        data.update(path=path, content="{'name': 'Synthetic purchase fixture'}")
    if operation in ("merge_request", "issue", "pull_request"):
        data.update(number=number, title="Review a synthetic approval rule", state="open")
    if operation in ("diffs", "changed_files", "compare"):
        data["files"] = ["demo/tests/test_approval.py"]
    if operation in ("ci", "pipeline", "test_report"):
        data.update(status="success", tests=2)
    if operation == "branch":
        data["branches"] = ["20.0"]
    if operation == "commit":
        data["sha"] = revision
    return data


def build(provider, behavior, port):
    server = FastMCP("eoc-fixture-" + provider, host="127.0.0.1", port=port, json_response=True, stateless_http=True)

    @server.resource("fixture://metadata/status")
    def metadata() -> str:
        """Synthetic data status."""
        return "SYNTHETIC"

    @server.prompt()
    def sample_review() -> str:
        """Present a synthetic review question."""
        return "What evidence remains unverified?"

    def register(operation):
        @server.tool(name=f"sample_{provider}_{operation}", description="Read synthetic metadata.",
                     annotations=ToolAnnotations(readOnlyHint=True))
        async def read(
            limit: int = 10, fields: list[str] | None = None, project: str | None = None,
            ticket_id: str | None = None, model: str | None = None,
            repository: str | None = None, branch: str | None = None, revision: str | None = None,
            path: str | None = None, number: int | None = None, base: str | None = None,
        ) -> dict:
            if behavior == "delay":
                await asyncio.sleep(10)
            if behavior == "interrupt":
                os._exit(13)  # Dedicated test subprocess simulates unexpected disconnect.
            if behavior == "oversize":
                return {"description": "A" * 100000}
            if provider == "odoo":
                result = odoo(operation, ticket_id, model, project, fields or [], limit)
            else:
                result = repository_data(provider, operation, repository, branch, revision, path, number)
            if behavior == "stale":
                result["revision"] = "d" * 40
            return result

    for operation in OPERATIONS[provider]:
        register(operation)
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=OPERATIONS)
    parser.add_argument("--behavior", choices=("normal", "delay", "interrupt", "oversize", "stale"), default="normal")
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    build(args.provider, args.behavior, args.port or 8000).run("streamable-http" if args.port else "stdio")

