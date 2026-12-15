"""Exact historical selection, cross-target isolation and unchanged native catalogs."""

import io
import json
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.__main__ import main
from eoc.agents import AgentRequest, load_agent_registry, route_agents
from eoc.context import ContextRequest, build_context, render
from eoc.knowledge import load_knowledge
from eoc.knowledge_index import build_index, search
from eoc.rules import MANDATORY, load_catalog
from eoc.selection import Criteria, select
from eoc.skills import SkillRequest, resolve_dependencies, select_skills
from eoc.target_selection import agents_for, applies, knowledge_for, matrix, rules_for
from eoc.versions import PIN, source

ROOT = Path(__file__).resolve().parents[1]
HISTORICAL = ("16.0", "17.0", "18.0", "19.0")
LEAK = rf"20\.0|EOC-V20-|ir\.access\b|{PIN}"


class SelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = load_catalog(ROOT)
        cls.knowledge = load_knowledge(ROOT)
        cls.roles = load_agent_registry(ROOT)

    def test_fixed_catalog_compatibility_counts(self):
        for version in HISTORICAL:
            with self.subTest(version=version):
                table = matrix(ROOT, version)
                self.assertEqual(Counter(table["rules"].values()), {"APPLICABLE": 70, "EXCLUDED": 1})
                self.assertEqual(Counter(table["knowledge"].values()),
                                 {"PARTIALLY_VERIFIED": 18, "UNVERIFIED": 3, "EXCLUDED": 10})
                self.assertEqual(Counter(table["skills"].values()), {"GUIDE_ONLY": 47, "EXCLUDED": 1})
                self.assertEqual(Counter(table["agents"].values()), {"GUIDE_ONLY": 18})
                self.assertEqual(table["rules"]["EOC-V20-001"], "EXCLUDED")
                self.assertEqual(table["skills"]["odoo-module-scaffolding"], "EXCLUDED")
        native = matrix(ROOT, "20.0")
        self.assertEqual(Counter(native["knowledge"].values()), {"VERIFIED": 30, "EXCLUDED": 1})
        self.assertEqual(Counter(native["skills"].values()), {"APPLICABLE": 48})
        self.assertEqual(Counter(native["agents"].values()), {"APPLICABLE": 18})
        enterprise = matrix(ROOT, "20.0", "enterprise")
        self.assertEqual(Counter(enterprise["knowledge"].values()), {"UNVERIFIED": 1, "EXCLUDED": 30})
        self.assertEqual(Counter(enterprise["skills"].values()), {"GUIDE_ONLY": 47, "EXCLUDED": 1})
        self.assertEqual(Counter(enterprise["agents"].values()), {"GUIDE_ONLY": 18})

    def test_mandatory_global_rules_and_revision_evidence(self):
        mandatory = {r.id for r in self.rules.rules if r.metadata["global"]
                     and r.metadata["enforcement"] in MANDATORY and r.metadata["versions"] == ["*"]}
        self.assertTrue(mandatory)
        for version in HISTORICAL:
            with self.subTest(version=version):
                data = select(self.rules, Criteria(version, "community", tasks=("backend",)))
                selected = {row["id"]: row for row in data["selected"]}
                self.assertLessEqual(mandatory, selected.keys())
                self.assertNotRegex(json.dumps(data), LEAK)
                refs = selected["EOC-SEC-001"]["sources"]
                self.assertTrue(any(s["path"].endswith("ir.model.access.csv") for s in refs))
                self.assertEqual({s["revision"] for s in refs}, {source(version)["revision"]})
                scoped = rules_for(self.rules, version, "community")
                for rule in scoped.rules:
                    if rule.applies(version, "community"):
                        self.assertNotRegex(rule.body, LEAK, rule.id)
        self.assertEqual(self.knowledge.sources["odoo-community"]["revision"], PIN)

    def test_numeric_policy_scope_edition_and_exclusions(self):
        scope = {"minimum": "9.0", "maximum": "18.0", "editions": ["community"], "exclude_versions": ["17.0"]}
        self.assertTrue(applies(scope, "9.0", "community"))
        self.assertTrue(applies(scope, "18.0", "community"))
        self.assertFalse(applies(scope, "18.0", "enterprise"))
        self.assertFalse(applies(scope, "17.0", "community"))
        self.assertFalse(applies(scope, "19.0", "community"))
        with self.assertRaises(ValueError):
            applies({"minimum": "19.0", "maximum": "18.0"}, "18.0", "community")
        require = {**scope, "id": "EOC-FE-003", "action": "require"}
        exclude = {"id": "EOC-ODO-001", "action": "exclude"}
        data = select(self.rules, Criteria("16.0", "community", tasks=("backend",),
                                           organization=(require,), project=(exclude,)))
        selected = {row["id"]: row for row in data["selected"]}
        self.assertNotIn(exclude["id"], selected)
        self.assertIn("required by organization policy", selected[require["id"]]["reasons"])

    def test_rule_conflicts_and_unsupported_overrides_fail_closed(self):
        require = {"id": "EOC-FE-003", "action": "require"}
        for project in (
            {"id": "EOC-AI-001", "action": "exclude"},
            {"id": "EOC-V20-001", "action": "require"},
            {"id": "EOC-FE-003", "action": "exclude"},
            {"id": "EOC-ODO-001", "action": "exclude", "except": ["18.0"]},
        ):
            with self.subTest(project=project), self.assertRaises(ValueError):
                select(self.rules, Criteria("17.0", "community", organization=(require,), project=(project,)))

    def test_one_search_cache_switches_between_historical_and_native_records(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            build_index(self.knowledge, project)
            for version in ("19.0", "20.0", "17.0", "16.0", "18.0", "20.0"):
                with self.subTest(version=version):
                    result = search(self.knowledge, "access rights", version=version, edition="community",
                                    cache_root=project)
                    first = result[0]
                    self.assertEqual(first["id"], "EOC-KB-SEC-001")
                    self.assertEqual(first["freshness"], "CURRENT")
                    if version == "20.0":
                        self.assertEqual(first["verification_status"], "VERIFIED")
                        self.assertIn("ir.access.csv", json.dumps(first))
                    else:
                        self.assertNotRegex(json.dumps(result), LEAK)
                        self.assertIn("ir.model.access.csv", json.dumps(first))
                        ref = first["source_references"][0]
                        self.assertEqual(ref["revision"], source(version)["revision"])
                        self.assertEqual(ref["verified_on"], source(version)["date"])
                        self.assertEqual(first["verification_status"], "PARTIALLY_VERIFIED")

    def test_unknown_or_incompatible_knowledge_and_stale_references(self):
        for version in HISTORICAL:
            target = {"version": version, "edition": "community"}
            self.assertFalse(search(self.knowledge, "ir.access", **target))
            concept = search(self.knowledge, "EOC-KB-PUR-002", **target)[0]
            self.assertEqual(concept["verification_status"], "UNVERIFIED")
            self.assertEqual(concept["source_references"], [])
            self.assertIn(version, concept["missing_evidence"][0])
            self.assertFalse(search(self.knowledge, "EOC-KB-PUR-002", **target, verified_only=True))
            hits = search(self.knowledge, "ir.model.access", **target, overrides={"odoo-community": PIN})
            self.assertEqual(hits[0]["freshness"], "STALE")
            self.assertEqual(hits[0]["models"], ["ir.model.access"])
            self.assertTrue(all("20.0" not in str(row) for row in knowledge_for(
                self.knowledge, version, "community").coverage_report().values()))

    def test_enterprise_does_not_inherit_community_implementation_claims(self):
        target = {"version": "17.0", "edition": "enterprise"}
        self.assertFalse(search(self.knowledge, "ir.model.access", **target))
        docs = knowledge_for(self.knowledge, **target).documents
        self.assertEqual([doc.id for doc in docs], ["EOC-KB-ENT-001"])
        self.assertEqual(docs[0].metadata["source_references"], [])
        scoped = agents_for(self.roles, **target)
        self.assertTrue(all(not role.metadata["target_facts"] for role in scoped.agents.values()))
        self.assertTrue(all(not skill.metadata.get("target_facts") for skill in scoped.skills.skills.values()))
        self.assertFalse(scoped.agent("odoo-architect").applies("17.0", "community"))

    def test_every_selected_body_and_metadata_excludes_native_procedures(self):
        for version in HISTORICAL:
            scoped = agents_for(self.roles, version, "community")
            for registry, load in ((scoped.agents, scoped.load_body), (scoped.skills.skills, scoped.skills.load_body)):
                for name, item in registry.items():
                    with self.subTest(version=version, name=name):
                        if not item.applies(version, "community"):
                            with self.assertRaises(ValueError):
                                load(name)
                            continue
                        self.assertNotRegex(str(item.metadata), LEAK)
                        self.assertNotRegex(load(name), LEAK)
                        self.assertNotRegex(load(name), r"## Example|purchase_stock|_approval_allowed|group-less restrictions")
            self.assertIn("ir.model.access.csv", scoped.skills.load_body("odoo-access-rights"))
            self.assertIn(source(version)["revision"], scoped.skills.load_body("odoo-xml-views"))
        self.assertIn("ir.access.csv", self.roles.skills.load_body("odoo-access-rights"))

    def test_selection_checks_dependencies_and_never_grants_execution(self):
        for version in HISTORICAL:
            for query, name, role in (
                ("Create a model", "odoo-orm", "odoo-backend-developer"),
                ("Create an XML view", "odoo-xml-views", "odoo-frontend-developer"),
                ("ပိုင်ဆိုင်မှုစာရင်း", "odoo-module-architecture", "odoo-architect"),
            ):
                with self.subTest(version=version, query=query):
                    req = SkillRequest(query=query, version=version, edition="community", capabilities=("source-read",))
                    self.assertEqual(resolve_dependencies(self.roles.skills, name, req)["status"], "RESOLVED")
                    skills = select_skills(self.roles.skills, req)
                    route = route_agents(self.roles, AgentRequest(query=query, version=version, edition="community"))
                    self.assertEqual((skills["primary"], route["primary"]), (name, role))
                    for result in (route, skills):
                        self.assertEqual(result["status"], "GUIDE_ONLY")
                        self.assertEqual(result["execution"], "NOT RUN")
                        self.assertNotRegex(json.dumps(result), LEAK)
            unsupported = resolve_dependencies(self.roles.skills, "odoo-module-scaffolding", req)
            self.assertEqual(unsupported["status"], "BLOCKED")

    def test_detection_only_and_unknown_targets_never_select_native_guidance(self):
        for version in ("11.0", "15.0", "21.0"):
            target = {"query": "Create a model", "version": version, "edition": "community"}
            self.assertFalse(search(self.knowledge, **target))
            skills = select_skills(self.roles.skills, SkillRequest(**target))
            route = route_agents(self.roles, AgentRequest(**target))
            self.assertIsNone(skills["primary"])
            self.assertIsNone(route["primary"])
            self.assertIn(version, str(skills["warnings"]))
            self.assertIn(version, str(route["missing_evidence"]))

    def test_asset_context_has_bounded_evidence_for_each_target(self):
        with TemporaryDirectory() as directory:
            for version in HISTORICAL:
                with self.subTest(version=version):
                    packet = build_context(ROOT, ContextRequest(
                        "backend", "Create an asset register", version, "community", 8000, project=Path(directory),
                        include_source=True, include_skills=True, include_memory=True,
                    ))
                    self.assertEqual(packet["status"], "OK")
                    self.assertLessEqual(packet["estimated_units"], 8000)
                    self.assertNotRegex(render(packet, "markdown"), LEAK)
                    rows = packet["compatibility_facts"]
                    self.assertEqual({r["revision"] for r in rows}, {source(version)["revision"]})
                    self.assertIn("ir.model.access.csv", rows[0]["summary"])
                    root = "tree" if version in ("16.0", "17.0") else "list"
                    self.assertIn(f"<{root}>", rows[-1]["summary"])
                    self.assertEqual(packet["source_evidence"], [])

    def test_changed_revision_and_overflow_never_return_current_fact_layer(self):
        request = ("backend", "Create an asset register", "19.0", "community")
        stale = build_context(ROOT, ContextRequest(*request, 8000, overrides={"odoo-community": PIN}))
        self.assertNotIn("compatibility_facts", stale)
        self.assertIn("historical", str(stale["missing_evidence"]))
        tiny = build_context(ROOT, ContextRequest(*request, 20))
        self.assertEqual(tiny["status"], "OVERFLOW")
        self.assertNotIn("compatibility_facts", tiny)

    def test_observed_checkout_mismatch_redacts_historical_technical_examples(self):
        for version in ("16.0", "19.0", "20.0"):
            with self.subTest(version=version):
                revision = "a" * 40
                options = {"community_revision": revision}
                rows = select(self.rules, Criteria(version, "community", ids=("EOC-SEC-001",), **options))
                access = next(r for r in rows["selected"] if r["id"] == "EOC-SEC-001")
                self.assertEqual(access["freshness"], "STALE")
                self.assertEqual(access["sources"], [])
                hit = search(self.knowledge, "access rights", version=version, edition="community", **options)[0]
                self.assertEqual((hit["freshness"], hit["verification_status"]), ("STALE", "UNVERIFIED"))
                packet = build_context(ROOT, ContextRequest(
                    "backend", "Review access rights", version, "community", 8000, agent="auto",
                    include_skills=True, **options,
                ))
                self.assertEqual(packet["status"], "OK")
                self.assertNotIn("compatibility_facts", packet)
                self.assertIn("historical", str(packet["missing_evidence"]))
                self.assertNotRegex(str([access, hit, packet]), r"ir\.(?:model\.)?access\.csv")

    def test_initialized_project_selects_its_target_and_rejects_a_conflict(self):
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main(["init", "--project", directory, "--non-interactive", "--profile", "full",
                                   "--odoo-version", "19.0", "--edition", "community", "--git", "none"]), 0)
            out.seek(0)
            out.truncate()
            args = ["knowledge", "search", "access rights", "--project", directory, "--format", "json"]
            self.assertEqual(main(args), 0)
            self.assertIn("security.access.19", out.getvalue())
            self.assertNotRegex(out.getvalue(), LEAK)
            self.assertEqual(main([*args, "--version", "16.0", "--json"]), 2)

