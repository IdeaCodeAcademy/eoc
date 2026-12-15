"""Synthetic evidence tests for Phase 3 relationship and discovery analysis."""

import json
import unittest

from eoc.source_analysis import (
    dependencies,
    discover,
    gap,
    graph,
    impact,
    mermaid,
    security,
    trace_model,
)

COMMIT = "a" * 40
FINGERPRINT = "sha256:" + "b" * 64


def row(kind, name, module, line, *, origin="community", **details):
    path = f"addons/{module}/declarations.py"
    return {
        "kind": kind, "name": name, "module": module, "source": origin, **details,
        "evidence": {
            "project": "test-project", "source": origin, "origin": origin, "module": module,
            "path": path, "line_start": line, "line_end": line + 1,
            "revision": COMMIT, "fingerprint": FINGERPRINT, "confidence": "static",
        },
    }


class SourceAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row("module", "purchase", "purchase", 1, depends=["base"]),
            row("module", "base", "base", 1, depends=["purchase"]),
            row("module", "custom_approval", "custom_approval", 1, origin="custom",
                depends=["purchase", "missing_addon"]),
            row("model", "purchase.order", "purchase", 10, model="purchase.order", inheritance="definition"),
            row("model", "purchase.order", "custom_approval", 10, origin="custom",
                model="purchase.order", inherits=["purchase.order"], inheritance="extension"),
            row("model", "purchase.special", "custom_approval", 20, origin="custom",
                model="purchase.special", inherits=["purchase.order", "mail.thread"], inheritance="classical",
                delegates={"res.partner": "partner_id"}),
            row("model", "res.company", "base", 10, model="res.company", inheritance="definition"),
            row("field", "amount_total", "purchase", 25, model="purchase.order", field_type="Monetary", store=True),
            row("field", "company_id", "purchase", 30, model="purchase.order", comodel="res.company"),
            row("field", "po_double_validation_amount", "purchase", 35, model="res.company", field_type="Monetary"),
            row("method", "_approval_allowed", "purchase", 45, model="purchase.order"),
            row("method", "button_confirm", "purchase", 50, model="purchase.order",
                references={"calls": ["_approval_allowed"], "fields": ["amount_total"]}),
            row("method", "button_confirm", "custom_approval", 50, origin="custom",
                model="purchase.order", super_calls=["button_confirm"]),
            row("view", "purchase.order_form", "purchase", 60, model="purchase.order",
                fields=["amount_total"], buttons=[{"type": "object", "name": "button_confirm"}]),
            row("view", "custom_approval.order_form", "custom_approval", 60, origin="custom",
                model="purchase.order", parent="purchase.order_form"),
            row("action", "purchase.action_orders", "purchase", 65, model="purchase.order",
                action_type="ir.actions.act_window", view="purchase.order_form"),
            row("menu", "purchase.orders_menu", "purchase", 70, action="purchase.action_orders"),
            row("rule", "purchase.company_rule", "purchase", 71, model="purchase.order",
                groups=["purchase.manager"], permissions={"read": True}),
            row("access", "purchase.acl", "purchase", 72, model_ref="purchase.model_purchase_order",
                group="purchase.user", permissions={"read": True, "write": False}),
            row("group", "purchase.manager", "purchase", 75, implied_groups=["purchase.user"]),
            row("group", "purchase.user", "purchase", 78, implied_groups=[]),
            row("test", "test_amount_threshold", "purchase", 80,
                references={"models": ["purchase.order"], "calls": ["button_confirm"]}),
        ]

    def types_for(self, result):
        return {edge["type"] for edge in result["edges"]}

    def test_trace_distinguishes_model_extensions_and_runtime_unknown(self):
        trace = trace_model(self.rows, "purchase.order", "button_confirm")
        self.assertEqual(trace["runtime_mro"], "UNKNOWN")
        self.assertEqual(trace["contributors"], ["custom_approval", "purchase"])
        self.assertEqual([item["module"] for item in trace["declarations"]], ["purchase"])
        self.assertEqual([item["module"] for item in trace["extensions"]], ["custom_approval"])
        self.assertEqual(len(trace["methods"]), 2)
        self.assertEqual(len(trace["potential_conflicts"]), 1)
        self.assertEqual({edge["type"] for edge in trace["overrides"]},
                         {"METHOD_DECLARED_AT", "METHOD_OVERRIDES_METHOD", "METHOD_CALLS_SUPER"})

    def test_graph_traversal_and_mermaid_are_deterministic(self):
        result = graph(self.rows, "model:purchase.order", depth=4)
        self.assertTrue(result["found"])
        self.assertEqual(result["runtime_resolution"], "UNKNOWN")
        self.assertTrue({
            "MODULE_DEFINES_MODEL", "MODULE_EXTENDS_MODEL", "MODEL_HAS_FIELD", "MODEL_HAS_METHOD",
            "FIELD_REFERENCES_MODEL", "METHOD_OVERRIDES_METHOD", "VIEW_INHERITS_VIEW",
            "VIEW_REFERENCES_FIELD", "BUTTON_CALLS_METHOD", "ACTION_OPENS_MODEL",
            "MENU_REFERENCES_ACTION", "RULE_APPLIES_TO_MODEL", "GROUP_IMPLIES_GROUP",
        } <= self.types_for(result))
        self.assertEqual(result, graph(list(reversed(self.rows)), "model:purchase.order", depth=4))
        self.assertIn("flowchart LR", mermaid(result))
        self.assertIn("|METHOD_CALLS_SUPER|", mermaid(result))
        self.assertNotIn("declarations.py", mermaid(result))

    def test_classical_and_delegated_parents_remain_distinct_and_unresolved(self):
        result = graph(self.rows, "model:purchase.special", depth=1, direction="forward")
        self.assertEqual(self.types_for(result), {"MODEL_INHERITS_MODEL", "MODEL_DELEGATES_TO_MODEL"})
        self.assertTrue(any(edge["target"] == "model:mail.thread" for edge in result["unresolved"]))
        self.assertFalse(any(node["name"] == "custom_approval" for node in result["nodes"]))

    def test_asset_globs_link_components_and_templates_as_potential(self):
        rules = [
            row("asset", "demo/static/src/**/*.js", "demo", 1, bundle="web.assets_backend",
                asset_path="demo/static/src/**/*.js", directive="append"),
            row("component", "TestComponent", "demo", 10, template="demo.Widget"),
            row("template", "demo.Widget", "demo", 11, xml_id="demo.Widget"),
        ]
        rules[1]["evidence"]["path"] = "addons/demo/static/src/component.js"
        relationships = graph(rules, "asset:web.assets_backend", depth=2, direction="forward")["edges"]
        self.assertEqual({edge["type"] for edge in relationships}, {
            "ASSET_CONTAINS_COMPONENT", "COMPONENT_USES_TEMPLATE",
        })
        self.assertTrue(all(edge["status"] == "potential" for edge in relationships))

    def test_bounded_dependency_cycles_and_missing_addons(self):
        result = dependencies(self.rows, "custom_approval", depth=4)
        self.assertEqual(result["missing"], ["missing_addon"])
        self.assertEqual(result["cycles"], [["purchase", "base", "purchase"]])
        self.assertTrue(dependencies(self.rows, "custom_approval", depth=0)["tree"]["truncated"])
        with self.assertRaisesRegex(ValueError, "depth"):
            graph(self.rows, "purchase.order", depth=-1)

    def test_impact_lists_reverse_dependents_and_static_test_candidates(self):
        result = impact(self.rows, "model:purchase.order", depth=3)
        self.assertIn("custom_approval", result["affected_modules"])
        self.assertTrue(result["direct"])
        self.assertTrue(result["indirect"])
        self.assertTrue(any("test_amount_threshold" in record["name"] for record in result["existing_test_candidates"]))
        self.assertTrue(result["suggested_regression_tests"])

    def test_security_marks_legacy_model_resolution_only_potential(self):
        result = security(self.rows, "purchase.order")
        self.assertEqual(result["access"][0]["model_binding"], "potential_external_id")
        self.assertFalse(result["access"][0]["permissions"]["write"])
        self.assertEqual(result["rules"][0]["groups"], ["purchase.manager"])
        self.assertEqual({group["name"] for group in result["groups"]}, {"purchase.manager", "purchase.user"})
        self.assertFalse(result["runtime_verified"])
        self.assertEqual(result["effective_permissions"], "UNKNOWN")

    def test_discovery_retrieves_english_and_curated_myanmar_without_confirming_fit(self):
        english = discover(self.rows, "Purchase approval by amount")
        burmese = discover(self.rows, "ဝယ်ယူမှု အတည်ပြုချက်")
        matches = [item["name"] for item in english["candidates"]]
        self.assertIn("_approval_allowed", matches)
        self.assertIn("po_double_validation_amount", matches)
        self.assertIn("button_confirm", matches[:4])
        self.assertEqual(matches, [item["name"] for item in burmese["candidates"]])
        self.assertEqual(english["functional_fit"], "UNVERIFIED")
        self.assertTrue(all(item["functional_fit"] == "UNVERIFIED" for item in english["candidates"]))
        self.assertEqual(discover(self.rows, "nonexistent model imaginary.megastore")["candidates"], [])
        self.assertEqual(discover(self.rows, "purchase.order.button_confirm")["candidates"][0]["score"], 200)

    def criterion(self, **changes):
        return {
            "id": "AC-01", "text": "Verify purchase approval total against the reviewed threshold.",
            "evidence": [{
                "source": "community", "path": "addons/purchase/declarations.py",
                "symbol": "_approval_allowed", "line_start": 45, "fingerprint": FINGERPRINT,
            }],
            "decision": {
                "classification": "STANDARD", "reviewed_by": "Fixture reviewer",
                "rationale": "The fixture links a specific acceptance criterion to the source declaration.",
                "version": "20.0", "edition": "community",
            },
            **changes,
        }

    def requirement(self, *criteria):
        return {
            "id": "REQ-001", "title": "Purchase approval by amount", "version": "20.0",
            "edition": "community", "criteria": list(criteria),
        }

    def test_gap_requires_indexed_evidence_and_scoped_review_per_criterion(self):
        approved = self.criterion()
        uncertain = self.criterion(id="AC-02", evidence=[])
        data = gap(self.rows, {"requirements": [self.requirement(approved, uncertain)]},
                   target_version="20.0", target_edition="community")
        item = data["requirements"][0]
        self.assertEqual(item["classification"], "UNVERIFIED")
        self.assertEqual([criterion["classification"] for criterion in item["criteria"]], ["STANDARD", "UNVERIFIED"])
        self.assertEqual(item["criteria"][0]["evidence"][0]["evidence"]["fingerprint"], FINGERPRINT)
        self.assertIn("No unique current indexed evidence", item["criteria"][1]["missing_evidence"][0])
        self.assertTrue(item["requires_human_validation"])

    def test_gap_does_not_promote_stale_or_different_scope_evidence(self):
        approved = self.criterion()
        wrong_version = gap(self.rows, self.requirement(approved), target_version="19.0")
        self.assertEqual(wrong_version["requirements"][0]["classification"], "UNVERIFIED")
        approved["evidence"][0].pop("fingerprint")
        unpinned = gap(self.rows, self.requirement(approved))["requirements"][0]["criteria"][0]
        self.assertEqual(unpinned["classification"], "UNVERIFIED")
        self.assertTrue(any("fingerprint" in warning for warning in unpinned["missing_evidence"]))
        self.assertEqual(gap([], self.requirement(approved))["requirements"][0]["classification"], "UNVERIFIED")

    def test_gap_rejects_explicit_stale_freshness_even_for_matching_fingerprint(self):
        stale = next(item for item in self.rows if item["name"] == "_approval_allowed")
        stale["evidence"]["freshness"] = "STALE"
        result = gap(self.rows, self.requirement(self.criterion()))["requirements"][0]["criteria"][0]
        self.assertEqual(result["classification"], "UNVERIFIED")
        self.assertTrue(any("stale" in note for note in result["missing_evidence"]))

    def test_declaration_analysis_does_not_export_absolute_paths_or_raw_bodies(self):
        extra = row("method", "approval_hook", "purchase", 91, model="purchase.order", body="private source")
        extra["evidence"]["path"] = "/private/customer/modules/approval.py"
        output = json.dumps(discover([extra], "purchase approval"))
        self.assertNotIn("/private", output)
        self.assertNotIn("private source", output)


if __name__ == "__main__":
    unittest.main()
