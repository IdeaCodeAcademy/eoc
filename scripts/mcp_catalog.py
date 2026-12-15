"""Export or verify the complete Phase 9 contract without starting a peer or reading local policy."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc.mcp_client import fixture_connectors
from eoc.mcp_contract import CAPS, ERRORS, OPERATIONS, PROTOCOL, SDK, Host
from eoc.mcp_dispatch import catalog, descriptor, prompts, registry, resources


def export():
    host = Host(ROOT, ROOT, profile="custom", capabilities=CAPS, connectors=fixture_connectors(),
                custom_tools=tuple(sorted(catalog())))
    tools = registry(host)
    if tools.keys() != catalog().keys():
        raise ValueError("Catalog and full fixture profile differ.")
    return {"protocol": PROTOCOL, "sdk": SDK, "scope": "Reference only. All grants and fixture mappings.",
            "operation_classes": OPERATIONS, "error_codes": ERRORS,
            "tools": [descriptor(host, name, spec) for name, spec in sorted(tools.items())],
            "resources": resources(host), "prompts": prompts(host)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    value = json.dumps(export(), ensure_ascii=False, indent=2) + "\n"
    if parser.parse_args().check:
        if value != (ROOT / "mcp/catalog.json").read_text(encoding="utf-8"):
            sys.exit("MCP reference catalog differs from registry.")
        print("MCP catalog matches registry.")
    else:
        print(value, end="")

