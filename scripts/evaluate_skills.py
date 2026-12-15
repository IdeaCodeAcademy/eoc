"""Evaluate fixed Phase 4 scenarios using the deterministic local engine."""

import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def _stale_source(project: Path):
    from eoc.source_index import scan
    from eoc.source_project import load_project

    root = project / "fixture-odoo"
    (root / "odoo").mkdir(parents=True)
    (root / "odoo" / "release.py").write_text('version_info = (20, 0, 0, "final")\n', encoding="utf-8")
    module = root / "addons" / "purchase"
    module.mkdir(parents=True)
    (module / "__manifest__.py").write_text('{"name": "Purchase", "depends": []}\n', encoding="utf-8")
    body = module / "purchase.py"
    body.write_text('class Purchase:\n    _name = "purchase.order"\n', encoding="utf-8")
    (project / "eoc.local.yaml").write_text(json.dumps({"discovery": {"sources": [
        {"name": "community", "type": "community", "path": "fixture-odoo"}
    ]}}), encoding="utf-8")
    scan(load_project(project, version="20.0", edition="community"))
    with body.open("a", encoding="utf-8") as output:
        output.write("    changed = True\n")


def _invalid_dependency(root: Path) -> dict:
    from eoc.rules import CatalogError
    from eoc.skills import load_skill_registry

    with TemporaryDirectory(prefix="eoc-missing-skill-") as scratch:
        fixture = Path(scratch)
        for tree in ("rules", "knowledge", "skills", "configurations"):
            shutil.copytree(root / tree, fixture / tree)
        path = fixture / "skills" / "registry.yaml"
        registry = json.loads(path.read_text(encoding="utf-8"))
        registry["skills"][0]["depends_on"].append("odoo-fictional-missing-prerequisite")
        path.write_text(json.dumps(registry), encoding="utf-8")
        try:
            load_skill_registry(fixture, validate_bodies=True)
        except (ValueError, CatalogError) as error:
            details = getattr(error, "issues", [str(error)])
            expected = any("odoo-fictional-missing-prerequisite" in message for message in details)
            return {"status": "PASS" if expected else "FAIL", "dependency_ok": expected, "diagnostics": details}
    return {"status": "FAIL", "dependency_ok": False, "diagnostics": ["invalid dependency accepted"]}


def _context(root, fixture, edition, chosen):
    from eoc.context import ContextRequest, build_context

    mode = fixture["mode"]
    with TemporaryDirectory(prefix="eoc-skill-eval-") as scratch:
        project = Path(scratch)
        if mode == "stale-source":
            _stale_source(project)
        packet = build_context(root, ContextRequest(
            task=fixture["task"], query=fixture["query"], version="20.0", edition=edition,
            budget=fixture.get("budget", 12000), include_skills=True, include_source=mode == "stale-source",
            project=project if mode == "stale-source" else None,
        ))
    added_rules = {row["id"] for key in ("mandatory_rules", "rules") for row in packet[key]}
    mandatory = {row["id"] for row in packet["mandatory_rules"]}
    expected, budget_ok, retained = "OK", packet["estimated_units"] <= packet["budget"], "EOC-AI-007" in mandatory
    if mode == "overflow":
        expected = "OVERFLOW"
        budget_ok = packet["required_units"] > packet["budget"]
        retained = not (packet["skills"] or packet["knowledge"] or packet["mandatory_rules"]) and bool(packet["warnings"])
    elif mode == "stale-source":
        budget_ok &= packet["source_scope"]["index_state"] == "STALE" and not packet["source_evidence"]
    if edition == "enterprise":
        budget_ok &= any("authorized target source" in detail for detail in packet["missing_evidence"])
    return {
        "status": packet["status"], "budget": packet["budget"], "estimated_units": packet["estimated_units"],
        "budget_ok": budget_ok and packet["status"] == expected,
        "mandatory_ok": retained, "procedures": [row["name"] for row in packet["skills"]],
        "rules": sorted(added_rules), "knowledge": [row["id"] for row in packet["knowledge"]],
        "missing": packet["missing_evidence"], "index_state": packet.get("source_scope", {}).get("index_state"),
        "execution": packet["skill_execution"], "primary_ok": packet["skill_selection"]["primary"] == chosen,
    }


def evaluate(root: Path) -> dict:
    from eoc.rules import MANDATORY, load_catalog
    from eoc.skills import SkillRequest, load_skill_registry, select_skills

    catalog = load_skill_registry(root)
    rules = load_catalog(root)
    global_ids = {rule.id for rule in rules.rules if rule.metadata["global"] and rule.metadata["enforcement"] in MANDATORY}
    fixtures = json.loads((root / "evaluations" / "phase-4-scenarios.json").read_text(encoding="utf-8"))
    actual = []
    for fixture in fixtures:
        if fixture["mode"] == "invalid-dependency":
            actual.append({"id": fixture["id"], **_invalid_dependency(root)})
            continue
        edition = fixture.get("edition", "community")
        selection = select_skills(catalog, SkillRequest(query=fixture["query"], task=fixture["task"],
                                                      version="20.0", edition=edition))
        primary = selection["primary"]
        order = selection["ordering"]
        participants = list(dict.fromkeys([*order, *selection["supporting"]]))
        irrelevant = sorted(set(participants) - {fixture["primary"], *fixture["support"]})
        covered = sorted(set(fixture["required_skills"]) & set(participants))
        rule_links = global_ids | {id_ for name in participants for id_ in catalog.skills[name].metadata["rules"]}
        knowledge_links = {id_ for name in participants for id_ in catalog.skills[name].metadata["knowledge"]}
        positions = {name: index for index, name in enumerate(order)}
        dependency_ok = all(
            dependency in positions and positions[dependency] < index
            for index, name in enumerate(order) for dependency in catalog.skills[name].metadata["depends_on"]
        )
        observations = {
            "primary": primary, "primary_ok": primary == fixture["primary"], "actual_order": order,
            "supporting": selection["supporting"], "optional_recommendations": selection["optional"],
            "irrelevant": irrelevant, "required_covered": covered, "required_count": len(fixture["required_skills"]),
            "linked_rules_ok": set(fixture["rules"]) <= rule_links,
            "linked_evidence_ok": set(fixture["evidence"]) <= knowledge_links,
            "dependency_ok": dependency_ok, "clarification": selection.get("clarification"),
            "missing_capabilities": selection.get("missing_capabilities", []),
        }
        if fixture["mode"] != "select":
            packet = _context(root, fixture, edition, primary)
            observations["context"] = packet
            if fixture["mode"] != "overflow":
                observations["linked_rules_ok"] &= set(fixture["rules"]) <= set(packet["rules"])
                observations["linked_evidence_ok"] &= set(fixture["evidence"]) <= set(packet["knowledge"])
        passed = (observations["primary_ok"] and not irrelevant and len(covered) == observations["required_count"]
                  and observations["linked_rules_ok"] and observations["linked_evidence_ok"] and dependency_ok)
        if fixture["primary"] is None:
            passed &= bool(observations["clarification"])
        if "context" in observations:
            packet = observations["context"]
            passed &= packet["budget_ok"] and packet["mandatory_ok"] and packet["primary_ok"] and packet["execution"] == "NOT RUN"
        actual.append({"id": fixture["id"], "status": "PASS" if passed else "FAIL", **observations})
    selectable = [row for row in actual if "primary_ok" in row]
    contextual = [row["context"] for row in actual if "context" in row]
    return {
        "dataset": "evaluations/phase-4-scenarios.json", "hosted_model_evaluation": "NOT RUN",
        "metrics": {
            "scenarios_passed": [sum(row["status"] == "PASS" for row in actual), len(actual)],
            "primary_match": [sum(row["primary_ok"] for row in selectable), len(selectable)],
            "required_skill_coverage": [sum(len(row["required_covered"]) for row in selectable),
                                        sum(row["required_count"] for row in selectable)],
            "irrelevant_skill_scenarios": [sum(bool(row["irrelevant"]) for row in selectable), len(selectable)],
            "dependency_resolution": [sum(row["dependency_ok"] for row in actual), len(actual)],
            "context_budget": [sum(row["budget_ok"] for row in contextual), len(contextual)],
            "mandatory_rule_preservation": [sum(row["mandatory_ok"] for row in contextual), len(contextual)],
        }, "actual": actual,
    }


def main() -> int:
    sys.path.insert(0, str(ROOT))
    report = evaluate(ROOT)
    print(json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2))
    return int(report["metrics"]["scenarios_passed"][0] != len(report["actual"]))


if __name__ == "__main__":
    raise SystemExit(main())
