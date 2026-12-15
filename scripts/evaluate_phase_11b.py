"""Replay fixed public-sample and synthetic comparisons without checking out or executing addons."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from test_phase_11b_diff import NEW_FIELDS, OLD_FIELDS, fixture, records, sample, select

from eoc.migration_diff import compare, compare_facts
from eoc.migration_graph import dependencies
from eoc.migration_plan import paths


def measure():
    """Binary positives are proposed rename edges and static field changes on declared fixture pairs."""
    cases = []

    def score(task, label, expected, observed):
        cases.append({"task": task, "label": label, "expected": expected, "observed": observed})

    fields = compare(records(OLD_FIELDS), records(NEW_FIELDS))
    for name, candidate, expected in (("fee", "amount", True), ("code", "codes", False)):
        row = select(fields, "field", name)
        score("rename", name, expected, row["status"] == "RENAME_CANDIDATE" and row.get("candidate") == candidate)
    for name, before, after, expected in (
        ("type", "Char()", "Integer()", True),
        ("format", "Char()", "Char( )", False),
        ("required", "Integer()", "Integer(required=True)", True),
        ("same", "Integer()", "Integer()", False),
        ("domain", "Many2one('x.item', domain=[])", "Many2one('x.item', domain=[('id','>',0)])", True),
        ("same_default", "Boolean(default=True)", "Boolean(default=True)", False),
        ("default", "Boolean(default=True)", "Boolean(default=False)", True),
        ("same_related", "Char(related='item.name')", "Char(related='item.name')", False),
    ):
        left, right = (records([f"value = fields.{text}"]) for text in (before, after))
        score("field_change", name, expected, select(compare(left, right), "field", "value")["status"] == "MODIFIED")
    return cases


def evaluate():
    first, last = sample("16.0"), sample("20.0")
    public = compare(first, last)
    acl = select(compare_facts(first, last), "security", "security.model")
    enterprise, unknown = sample("20.0", "enterprise"), sample("99.0")
    graph = fixture({"first/__manifest__.py": "{'depends':['second']}",
                     "second/__manifest__.py": "{'depends':['first']}"})
    cycle = dependencies(graph, graph)
    old = records(OLD_FIELDS)
    changed = compare(old, records(NEW_FIELDS))
    missing = select(compare(old, records([], complete=False)), "field", "code")
    same = compare(last, last) + compare_facts(last, last)
    routes = paths(first, unknown)
    checks = {
        "public_purchase_method": "body" in select(public, "method", "button_confirm", "purchase")["changes"],
        "public_unchanged_field": select(public, "field", "amount_total", "purchase")["status"] == "UNCHANGED",
        "public_security_model": acl["changes"].get("value") == {"before": "ir.model.access", "after": "ir.access"},
        "identical_snapshots": bool(same) and all(r["status"] == "UNCHANGED" for r in same),
        "incomplete_coverage": missing["status"] == "UNVERIFIED" and missing["after"] is None,
        "unknown_target": unknown["coverage"]["support"] == "UNSUPPORTED" and not compare_facts(first, unknown),
        "enterprise_unavailable": not enterprise["coverage"]["enterprise"] and not compare_facts(first, enterprise),
        "dependency_conflict": bool(cycle["cycles"]) and cycle["blocked"] == ["first", "second"] and not cycle["order"],
        "false_rename": select(changed, "field", "code")["status"] == "REMOVED",
        "rename_evidence": select(changed, "field", "fee").get("candidate") == "amount",
        "potential_data_loss": "DATA_LOSS_RISK" in select(changed, "field", "item")["implications"],
        "unsupported_path": bool(routes) and all(r["official_upgrade_support"] == r["status"] == "UNVERIFIED"
                                                for r in routes),
    }
    cases = measure()
    fp = sum(r["observed"] and not r["expected"] for r in cases)
    fn = sum(r["expected"] and not r["observed"] for r in cases)
    return {
        "scope": "Reviewed Community sample and synthetic declarations only. Runtime and service eligibility untested.",
        "public_revisions": {s["version"]: s["revision"] for s in (first, last)},
        "scenarios": checks, "binary_fixture": cases,
        "metrics": {"scenarios_passed": [sum(checks.values()), len(checks)], "false_positives": fp,
                    "false_negatives": fn, "positives": sum(r["expected"] for r in cases),
                    "negatives": sum(not r["expected"] for r in cases)},
    }


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps(result, indent=2, sort_keys=True))
    metrics = result["metrics"]
    if not all(result["scenarios"].values()) or metrics["false_positives"] or metrics["false_negatives"]:
        raise SystemExit(1)
