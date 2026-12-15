"""Measure local EOC service, SDK and loopback costs on disposable synthetic data."""

import argparse
import asyncio
import json
import math
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.mcp_contract import PROTOCOL, SDK, encoded
from eoc.mcp_dispatch import catalog, descriptor, dispatch, registry
from eoc.mcp_policy import load_host
from eoc.memory_store import MemoryStore
from eoc.source_index import scan
from eoc.source_project import load_project

QUERY = {"query": "purchase approval"}
CASES = {
    "project_status": {},
    "knowledge_search": QUERY,
    "source_model": {"model": "purchase.order"},
    "discover": QUERY,
    "agents_select": {"query": "Implement Python ORM model for purchase.order approval", "task": "backend"},
    "memory_search": QUERY,
    "context_build": {**QUERY, "include_source": True, "include_memory": True},
}


def prepare_project(project: Path):
    """Create a small index and an approved lesson. Never import or run the addon."""
    addon = project / "odoo/addons/purchase"
    addon.mkdir(parents=True)
    (project / "odoo/odoo").mkdir()
    (project / "odoo/odoo/release.py").write_text('version_info = (20, 0, 0, "final")\n')
    (addon / "__manifest__.py").write_text('{"name":"Purchase","depends":["base"],"data":["purchase.xml"]}')
    (addon / "purchase.py").write_text(
        "from odoo import fields, models\n"
        "class Purchase(models.Model):\n"
        "    _name = 'purchase.order'\n"
        "    amount_total = fields.Monetary()\n"
        "    def button_confirm(self):\n"
        "        raise RuntimeError('synthetic body must stay private')\n"
    )
    (addon / "purchase.xml").write_text(
        '<odoo><record id="order_form" model="ir.ui.view"><field name="name">purchase.form</field>'
        '<field name="model">purchase.order</field><field name="arch" type="xml"><form/></field></record></odoo>'
    )
    source = {"type": "community", "name": "community", "path": "odoo"}
    config = "eoc.local.yaml"
    (project / config).write_text(json.dumps({"discovery": {"sources": [source]}}))
    scan(load_project(project, config=config))
    store = MemoryStore(project)
    store.initialize()
    lesson = json.loads((ROOT / "templates/memory-lesson.yaml").read_text())
    uid = store.add(lesson, origin="fixture")["id"]
    for action in ("review", "approve", "activate"):
        store.transition(uid, action, actor="fixture-reviewer", reason="Isolated synthetic benchmark")
    settings = {"profile": "developer", "capabilities": [
        "knowledge_read", "source_read", "source_discovery", "quality_read", "memory_read"
    ], "source_config": config}
    private = project / ".eoc/mcp.json"
    private.write_text(json.dumps({"schema_version": 1, "mcp": {"enabled": True, "server": settings}}))
    private.chmod(0o600)
    return load_host(ROOT, project)


def describe(samples):
    return {
        "n": len(samples), "median_ms": round(median(samples), 4),
        "p95_ms": round(sorted(samples)[math.ceil(len(samples) * 0.95) - 1], 4),
    }


def schema_sizes(host):
    profiles = {"full": catalog(), "developer": registry(host), "minimal": registry(replace(
        host, profile="minimal", capabilities=frozenset({"knowledge_read"})))}
    sizes = {}
    for profile, tools in profiles.items():
        size = len(encoded([descriptor(host, name, spec) for name, spec in tools.items()]))
        sizes[profile] = {"tools": len(tools), "utf8_bytes": size, "estimated_units": math.ceil(size / 4)}
    return sizes


def check_data(case, data):
    if not data or ("items" in data and not data["items"]):
        raise ValueError(f"Empty benchmark response for {case}")
    if case == "agents_select" and not data["primary"]:
        raise ValueError("Benchmark did not select a primary role")
    if case == "context_build" and not (data["source_evidence"] and data["memory"]["selected"]):
        raise ValueError("Benchmark did not include memory and source")


async def measure(host, count, mode, client=None):
    from eoc.mcp_probe import list_tools
    from eoc.mcp_services import invoke

    samples = defaultdict(list)
    expected = set(registry(host))
    for i in range(count + 1):
        start = perf_counter_ns()
        if client is None:
            listed = [descriptor(host, name, spec) for name, spec in registry(host).items()]
            names = {item["name"] for item in listed}
        else:
            names = {item.name for item in await list_tools(client)}
        if names != expected:
            raise ValueError(f"Unexpected tool catalog on {mode}")
        if i:
            samples["tools_list"].append((perf_counter_ns() - start) / 1e6)
        for case, args in CASES.items():
            name = f"eoc_{case}"
            start = perf_counter_ns()
            if mode == "direct":
                data = invoke(host, name, args)
            else:
                if client is None:
                    response = await dispatch(host, name, args)
                else:
                    reply = await client.call_tool(name, args)
                    if reply.isError:
                        raise ValueError(f"Failed {mode} call for {name}")
                    response = reply.structuredContent
                if not response or not response["ok"]:
                    raise ValueError(f"Unsuccessful benchmark for {name}")
                data = response["data"]
            elapsed = (perf_counter_ns() - start) / 1e6
            check_data(case, data)
            if i:
                samples[case].append(elapsed)
    return {case: describe(times) for case, times in samples.items()}


def normalization(count):
    from eoc.mcp_client import fixture_connectors
    from eoc.mcp_connectors import normalize_result

    spec = fixture_connectors()["odoo"]
    args = {"ticket_id": "EOC-MCP-DEMO-001"}
    raw = {**args, "title": "Purchase approval based on company threshold", "stage": "Analysis",
           "description": "Company A requires manager approval at 5,000,000 MMK. Company B retains its policy."}
    samples = []
    for _ in range(count + 1):
        start = perf_counter_ns()
        result = normalize_result(spec, "odoo", "ticket", args, raw)
        samples.append((perf_counter_ns() - start) / 1e6)
        if not result.get("sha256") or result["data"]["ticket_id"] != args["ticket_id"]:
            raise ValueError("Normalization lost synthetic ticket metadata")
    return describe(samples[1:])


def peak_mib():
    import resource

    divisor = 2**20 if sys.platform == "darwin" else 1024
    return {name: round(resource.getrusage(who).ru_maxrss / divisor, 2)
            for name, who in (("driver", resource.RUSAGE_SELF), ("children", resource.RUSAGE_CHILDREN))}


async def benchmark(host, count, starts):
    from benchmark_agents import hardware

    from eoc.mcp_probe import session

    results = {
        "hardware": hardware(), "sdk": SDK, "protocol": PROTOCOL, "schema": schema_sizes(host),
        "connector_normalization": normalization(count),
        "direct": await measure(host, count, "direct"),
        "dispatch": await measure(host, count, "dispatch"),
    }
    for mode in ("stdio", "streamable-http"):
        samples = defaultdict(list)
        for index in range(starts):
            async with session(host, mode) as (client, hello, timings):
                if hello.protocolVersion != PROTOCOL:
                    raise ValueError("Unexpected protocol version")
                for field, value in timings.items():
                    samples[field.removesuffix("_ms")].append(value)
                if index + 1 == starts:
                    results[mode] = await measure(host, count, mode, client)
        results[mode].update({field: describe(times) for field, times in samples.items()})
        results[mode]["median_over_dispatch_ms"] = {
            key: round(results[mode][key]["median_ms"] - baseline["median_ms"], 4)
            for key, baseline in results["dispatch"].items()
        }
    results["peak_rss_mib"] = peak_mib()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--starts", type=int, default=5)
    args = parser.parse_args()
    if min(args.count, args.starts) < 1:
        parser.error("count and starts must be positive")
    with TemporaryDirectory() as directory:
        host = prepare_project(Path(directory).resolve())
        result = asyncio.run(benchmark(host, args.count, args.starts))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
