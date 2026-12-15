"""Read-only planning over synthetic declaration metadata. No database or service calls."""

import json
import unittest
from copy import deepcopy
from graphlib import TopologicalSorter

from eoc.migration_assessment import data_mappings
from eoc.migration_graph import dependencies
from eoc.migration_plan import assess, paths, validate_options


def module(*deps, origin="community", **values):
    return {"origin": origin, "depends": list(deps), **values}


def symbol(module, kind, name, model=None, **traits):
    return {"module": module, "kind": kind, "name": name, "model": model, "traits": traits,
            "evidence": {"path": f"{module}/declarations.py", "line_start": 1}}


def snapshot(modules, rows=(), *, version="16.0", edition="community", complete=True):
    return {"id": version + edition, "project_id": "fixture", "version": version, "edition": edition,
            "coverage": {"complete": complete, "enterprise": False}, "modules": modules,
            "rows": [*(symbol(name, "module", name) for name in modules), *rows]}


def field_diff(status, **changes):
    return {"kind": "field", "module": "custom", "model": "company.asset", "name": "category",
            "status": status, "before": {"symbol": "category"}, "after": None if status == "REMOVED" else
            {"symbol": "category"}, "changes": changes}


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.source = snapshot({"custom": module("purchase", origin="custom"), "purchase": module("base"),
                                "base": module(), "other": module("custom")},
                               [symbol("custom", "field", "value", "company.asset", store=True),
                                symbol("custom", "action", "cron", record_model="ir.cron"),
                                symbol("custom", "action", "print", record_model="ir.actions.report")])
        self.target = snapshot({"purchase": module("base"), "base": module()},
                               [symbol("purchase", "method", "submit", "purchase.order"),
                                symbol("purchase", "field", "review", "res.config.settings")], version="20.0")

    def test_transitive_scope_and_reverse_impact(self):
        graph = dependencies(self.source, self.target)
        self.assertEqual(graph["roots"], ["custom"])
        self.assertEqual(graph["order"], ["base", "purchase", "custom"])
        self.assertEqual(graph["transitive"]["custom"], ["base", "purchase"])
        self.assertEqual(graph["impact"]["custom"], ["other"])
        self.assertEqual(graph["reverse"]["base"], ["purchase"])
        self.assertIn('["custom"]', graph["mermaid"])
        self.assertNotIn("other", graph["direct"])

    def test_cycles_and_independent_work(self):
        self.source["modules"].update(a=module("b", origin="custom"), b=module("a", origin="custom"),
                                      c=module("a", origin="custom"))
        report = assess(self.source, self.target, [])
        graph = report["dependencies"]
        self.assertEqual(graph["cycles"], [["a", "b", "a"]])
        self.assertEqual(graph["blocked"], ["a", "b", "c"])
        self.assertEqual(graph["order"], ["base", "purchase", "custom"])
        jobs = {r["id"]: r["dependencies"] for r in report["plan"]}
        self.assertEqual(len(list(TopologicalSorter(jobs).static_order())), len(jobs))
        blocked = next(p for p in report["plan"] if p["module"] == "c")
        self.assertEqual(blocked["status"], "BLOCKED")

    def test_dependency_coverage_changes_and_collisions(self):
        self.target["modules"].pop("base")
        self.assertEqual(dependencies(self.source, self.target)["blocking"][0]["status"], "MISSING")
        self.target["coverage"]["complete"] = False
        graph = dependencies(self.source, self.target)
        self.assertEqual(graph["blocking"][0]["status"], "UNVERIFIED")
        self.target["modules"]["custom"] = module("base")
        self.assertEqual(dependencies(self.source, self.target)["blocking"][0]["status"], "NAME_COLLISION")

    def test_services_and_oca(self):
        self.target["modules"]["third_party"] = module(origin="oca")
        self.target["modules"]["purchase"]["external_dependencies"] = {"python": ["example_lib"], "bin": ["demo"]}
        options = {"features": [{"name": "Approval", "module": "custom", "oca_module": "third_party",
                                 "service": "Fictional system"}]}
        report = assess(self.source, self.target, [], options)
        self.assertEqual({d["type"] for d in report["dependencies"]["external"]}, {"python", "bin", "service"})
        self.assertEqual(report["edition"][0]["status"], "OCA_CANDIDATE")
        self.assertEqual(report["edition"][0]["functional_fit"], "UNVERIFIED")
        self.assertIn("integration", report["estimate"]["modules"][0]["categories"])

    def test_paths_with_unverified_enterprise(self):
        self.source["edition"] = "enterprise"
        for version in ("19.0", "20.0"):
            self.target["version"] = version
            report = assess(self.source, self.target, [])
            self.assertEqual([len(p["steps"]) for p in report["paths"]], [2, 2, 1])
            self.assertTrue(all(p["official_upgrade_support"] == "UNVERIFIED" for p in report["paths"]))
            self.assertEqual(report["edition"][-1]["status"], "UNVERIFIED")
            self.assertEqual(report["risks"][0]["confidence"], "LOW")
        self.target["version"] = "16.0"
        self.assertEqual(len(paths(self.source, self.target)), 1)
        self.assertEqual(paths(self.source, self.target)[0]["edition_risk"], "HIGH")

    def test_edition_reference_from_a_private_field(self):
        self.source["edition"] = "enterprise"
        self.source["modules"]["private"] = module(origin="enterprise")
        self.source["coverage"]["enterprise"] = True
        self.source["rows"].extend([symbol("private", "field", "manager", "company.asset"),
                                    symbol("custom", "view", "form", "company.asset", fields=["manager"])])
        report = assess(self.source, self.target, [])
        item = report["edition"][0]
        self.assertEqual(item["private_dependencies"], ["private"])
        self.assertIn("CUSTOM_REPLACEMENT", item["considerations"])
        self.assertIn("BUSINESS_PROCESS_CHANGE", item["considerations"])
        self.assertIn("DATA_REVIEW_REQUIRED", item["considerations"])

    def test_feature_resolution_and_retirement_guards(self):
        options = {"features": [
            {"module": "custom", "name": "Suggested", "target_method": "submit", "target_model": "purchase.order"},
            {"module": "custom", "name": "Setting", "configuration": "review"},
            {"module": "custom", "name": "Old report", "retire": True},
        ]}
        report = assess(self.source, self.target, [], options)
        module_review, first, second, third = report["replacements"]
        self.assertEqual(module_review["status"], "PARTIAL_REPLACEMENT")
        self.assertEqual(module_review["symbols"]["cron"], ["cron"])
        self.assertEqual(module_review["symbols"]["reports"], ["print"])
        self.assertEqual(first["status"], "STANDARD_REPLACEMENT")
        self.assertEqual(first["functional_fit"], "UNVERIFIED")
        self.assertEqual(first["evidence"][0]["module"], "purchase")
        self.assertEqual(second["status"], "CONFIGURE_INSTEAD")
        self.assertEqual(third["status"], "RETIRE_CANDIDATE")
        self.assertFalse(any(r["retirement_allowed"] for r in report["replacements"]))
        self.assertIn("other", third["dependent_modules"])
        self.assertGreater(len(third["approval_required"]), 2)

    def test_similar_names_do_not_establish_parity(self):
        options = {"features": [{"name": "submit", "module": "custom",
                                 "target_model": "other.model", "target_method": "submit"}]}
        row = assess(self.source, self.target, [], options)["replacements"][-1]
        self.assertEqual(row["status"], "UNVERIFIED")
        self.assertTrue(row["search_leads"])
        self.assertEqual(row["functional_fit"], "UNVERIFIED")

    def test_source_scope_and_alternative_search(self):
        self.target["modules"]["third_party"] = module(origin="oca")
        self.target["rows"].append(symbol("third_party", "method", "submit", "company.asset"))
        feature = {"name": "submit", "module": "custom", "model": "company.asset", "field": "value"}
        report = assess(self.source, self.target, [], {"features": [feature]})
        row = report["replacements"][-1]
        self.assertEqual(row["source_references"][0]["name"], "value")
        self.assertIn("oca", [hit["origin"] for hit in row["search_leads"]])
        self.assertIn("submit", [package["feature"] for package in report["plan"]])
        item = {**feature, "field": "missing", "configuration": "review"}
        result = assess(self.source, self.target, [], {"features": [item]})
        self.assertEqual(result["replacements"][-1]["status"], "UNVERIFIED")
        with self.assertRaises(ValueError):
            validate_options({"features": [{**feature, "method": "ambiguous"}]})

    def test_archives_attachments_and_external_ids(self):
        changes = [
            {**field_diff("REMOVED"), "name": "active"},
            field_diff("MODIFIED", comodel={"before": "ir.attachment", "after": "new.file"}),
            {**field_diff("RENAME_CANDIDATE"), "kind": "xml", "name": "old.entry", "candidate": "new.entry"},
        ]
        archive, file, xml = data_mappings(changes, [])
        self.assertIn("ARCHIVE_REVIEW", archive["transformation"])
        self.assertIn("ATTACHMENT_REVIEW", file["transformation"])
        self.assertIn("EXTERNAL_ID_REVIEW", xml["transformation"])
        self.assertEqual(xml["target_model"], "company.asset")
        self.assertEqual(xml["target_xmlid"], "new.entry")

    def test_data_transformation_and_reconciliation(self):
        changes = {k: {"before": "before", "after": "after"} for k in ("selection", "currency_field", "comodel")}
        changes["required"] = {"before": False, "after": True}
        row, = data_mappings([field_diff("MODIFIED", **changes)], [])
        self.assertIn("REQUIRED_VALUE_BACKFILL_REVIEW", row["transformation"])
        self.assertIn("RELATION_REMAPPING", row["transformation"])
        self.assertIn("SELECTION_MAPPING", row["transformation"])
        self.assertIn("DATA_TRANSFORMATION_REVIEW", row["transformation"])
        self.assertTrue(row["reconciliation"])
        self.assertTrue(row["missing_evidence"])
        candidate, = data_mappings([{**field_diff("RENAME_CANDIDATE"), "candidate": "new_category"}], [])
        self.assertEqual(candidate["target_field"], "new_category")
        self.assertEqual(candidate["status"], "UNVERIFIED")
        self.assertEqual(data_mappings([field_diff("UNCHANGED")], []), [])

    def test_risk_floors_and_confidence(self):
        report = assess(self.source, self.target, [field_diff("REMOVED")], {"risk_policy": {"loss": "LOW"}})
        self.assertEqual(report["risks"][0]["risk"], "CRITICAL")
        self.assertIsNone(report["mappings"][0]["target_field"])
        self.target["coverage"]["complete"] = False
        item = assess(self.source, self.target, [], {"risk_policy": {"coverage": "LOW"}})["risks"][0]
        self.assertEqual(item["risk"], "HIGH")
        self.assertEqual(item["confidence"], "LOW")
        self.assertTrue(all(r["reason"] for r in item["factors"]))
        report = assess(self.source, self.target, [], {"criticality": {"custom": "CRITICAL"}})
        self.assertEqual(report["risks"][0]["risk"], "CRITICAL")

    def test_effort_ranges_and_capacity(self):
        base = {"unit": "hours", "rates": {"backend": [2, 4, 8]}}
        hours = assess(self.source, self.target, [], {"effort": base})["estimate"]
        custom = {**base, "unit": "person_days", "hours_per_day": 6, "team_capacity": 42}
        days = assess(self.source, self.target, [], {"effort": custom})["estimate"]
        self.assertLess(hours["optimistic"], hours["expected"])
        self.assertLess(hours["expected"], hours["pessimistic"])
        self.assertEqual(days["expected"], round(hours["expected"] / 6, 2))
        self.assertEqual(days["calendar_duration"], "UNKNOWN")
        self.assertEqual(days["status"], "CONDITIONAL")
        self.assertEqual(len(days["categories"]), 11)
        self.assertIn("illustrative", days["basis"])

    def test_unknown_no_source(self):
        empty = snapshot({}, complete=False)
        report = assess(empty, empty, [])
        self.assertEqual(report["estimate"]["status"], "UNKNOWN")
        self.assertIsNone(report["estimate"]["expected"])
        self.assertEqual(report["risks"][0]["risk"], "UNKNOWN")

    def test_invalid_options(self):
        for value in ({"effort": {"rates": {"backend": [5, 3, 1]}}}, {"services": {"bad": ["token=hidden"]}},
                      {"effort": {"hours_per_day": float("nan")}}, {"effort": {"unit": "weeks"}},
                      {"effort": {"team_capacity": True}}, {"criticality": {"custom": "unknown"}},
                      {"features": [{"module": "custom", "name": "Label", "target_field": "foo"}]},
                      {"risk_policy": {"operator": "HIGH"}}, {"unexpected": True}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_options(value)

    def test_work_packages_and_no_state_changes(self):
        self.source["modules"]["second"] = module("custom", origin="custom")
        before = deepcopy(self.source)
        result = assess(self.source, self.target, [])
        self.assertEqual(self.source, before)
        self.assertEqual(json.dumps(result), json.dumps(assess(self.source, self.target, [])))
        self.assertTrue(all(p["approval_required"] for p in result["plan"]))
        self.assertTrue(all(p["status"] == "NOT RUN" for p in result["regression"]))
        first = next(p for p in result["plan"] if p["module"] == "custom")
        second = next(p for p in result["plan"] if p["module"] == "second")
        self.assertIn(first["id"], second["dependencies"])
        with self.assertRaises(ValueError):
            assess(self.source, {**self.target, "project_id": "different"}, [])

