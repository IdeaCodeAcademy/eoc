"""Reproduce directional demonstrations from the exact allowlisted Odoo Community files, offline."""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from verify_migration_samples import reproduce

from eoc.migration import analyze_pair
from eoc.migration_report import render
from eoc.migration_snapshot import _samples, digest, require

MODULES = ["purchase", "sale", "stock", "account", "mrp", "hr", "project"]
DIRECTIONS = [("19.0", "20.0"), ("18.0", "20.0"), ("16.0", "20.0"), ("16.0", "19.0")]
EXAMPLES = {"module": "purchase", "model": "purchase.order", "field": "incoterm_id",
            "method": "button_confirm", "xml": "purchase.purchase_order_form",
            "security": "purchase.access_account_journal"}


def _sample_row(row):
    """The full inventory links each selected location to a digest in the same version."""
    return {key: row[key] for key in ("path", "line_start", "symbol", "revision")}


def _access(snapshot):
    row = next(r for r in snapshot["rows"] if r["module"] == "purchase" and r["kind"] == "access"
               and (r.get("model") or r["traits"].get("model_hint")) == "purchase.order"
               and r["traits"].get("group") == "purchase.group_purchase_user")
    return {"reference": _sample_row(row["evidence"]), "model": row.get("model"), **row["traits"]}


def _example(rows, key, preferred):
    choices = [row for row in rows if row["kind"] == key and row["status"] == "MODIFIED" and
               (key != "xml" or row["declaration"] == "view")]
    require(choices, f"No changed declaration found for {key}.")
    row = min(choices, key=lambda r: (r["name"] != preferred, MODULES.index(r["module"]), r["name"]))
    return {"module": row["module"], "name": row["name"], "model": row["model"],
            "declaration": row["declaration"], "changes": sorted(row["changes"]),
            "source": _sample_row(row["before"]), "target": _sample_row(row["after"]),
            "implications": row["implications"]}


def _direction(source, target, output):
    label = f"{source['version']}-to-{target['version']}"
    config = {"name": f"Sampled Community declarations {label}", "options": {"modules": MODULES}}
    # Reuse each read-only extraction as either endpoint. The original capture side stays in its receipt.
    report = analyze_pair(source, target, config)
    rows = [r for r in report["differences"] if r["module"] in MODULES and r["declaration"] != "fact"]
    require(report["status"] == "PARTIAL" and not any(r["status"] == "REMOVED" for r in rows),
            "Refusing a complete assessment on sampled files.")
    if (source["version"], target["version"]) == DIRECTIONS[0]:
        for fmt in ("html", "json"):
            (output / f"{label}.{fmt}").write_text(render(report, fmt), encoding="utf-8")
    graph = report["dependencies"]
    return {
        "source": source["version"], "target": target["version"], "status": report["status"],
        "scope_counts": dict(Counter(r["status"] for r in rows)),
        "modified": {name: dict(Counter(r["kind"] for r in rows if r["module"] == name and r["status"] == "MODIFIED"))
                     for name in MODULES},
        "examples": {kind: _example(rows, kind, name) for kind, name in EXAMPLES.items()},
        "dependencies": {k: graph[k] for k in ("direct", "impact", "blocked", "parallel")},
        "risks": {row["module"]: row["risk"] for row in report["risks"]},
        "plan": [{"name": p["name"], "module": p["module"], "approval": p["approval_required"]}
                 for p in report["plan"]],
        "customizations": {"observed": len(report["replacements"]), "scope": "No custom addon in this sample."},
        "runtime": report["runtime"], "production": report["production"],
    }


def demonstrate(parent, output):
    """Re-index only approved paths in temporary storage. Fail on stale bytes or existing output."""
    require(not output.exists() and not output.is_symlink(), "Select an unused output directory.")
    with TemporaryDirectory() as scratch:
        cache = Path(scratch)
        regenerated, inventory = reproduce(parent.resolve(), cache)
        require(digest(regenerated["samples"]) == digest(_samples()), "Reproduction differs from reviewed samples.")
        snapshots = {v: json.loads((cache / f"{v}.json").read_text(encoding="utf-8")) for v in sorted(inventory)}
    output.mkdir(mode=0o700)
    index = json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()
    (output / "community-inventory.json").write_bytes(index)
    summary = {
        "scope": ("Static Community declarations only. The seven roots scope the counts, graph and plan. "
                  "Full reports also include supporting files and Phase 11A observations. "
                  "No full repository, installed configuration or effective permissions assessed."),
        "roots": MODULES,
        "inventory": {"file": "community-inventory.json", "sha256": hashlib.sha256(index).hexdigest(),
                      "symbol_columns": ["kind", "model", "symbol", "line_start"]},
        "versions": {v: {"revision": entry["revision"], "files": sorted(entry["files"]), "symbols": entry["total"],
                         "coverage": entry["coverage"], "security_example": _access(snapshots[v])}
                     for v, entry in sorted(inventory.items())},
        "comparisons": [_direction(snapshots[a], snapshots[b], output) for a, b in DIRECTIONS],
    }
    (output / "phase-11b-community.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n",
                                                     encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = demonstrate(args.sources, args.output)
    print(json.dumps([{"source": r["source"], "target": r["target"], "status": r["status"]}
                      for r in result["comparisons"]], sort_keys=True))

