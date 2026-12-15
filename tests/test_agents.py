"""Synthetic agent profile, capability and routing boundary tests."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eoc.agents import (
    REQUIRED_FIELDS,
    AgentError,
    AgentRequest,
    load_agent_registry,
    route_agents,
)

CHECKOUT = Path(__file__).resolve().parents[1]
ARTIFACT = {"type": "object", "required": ["objective"], "properties": {"objective": {"type": "string"}}}


class AgentCatalogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "checkout"
        self.project = Path(temporary.name) / "project"
        self.entries = []
        self.skills = SimpleNamespace(skills={
            "odoo-orm": SimpleNamespace(applies=lambda version, edition: version != "19.0"),
        })

    def write(self, root, location, content):
        path = root / location
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def register(self, agent_id, *, project=False, prefix=None, **changes):
        if prefix is None:
            prefix = "local-agents" if project else "agents"
        root = self.project if project else self.root
        ref = f"{prefix}/{agent_id}/agent.yaml"
        body = self.write(root, f"{prefix}/{agent_id}/AGENT.md", f"# {agent_id}\n\nInspect the authorized source.\n")
        row = {
            "id": agent_id, "name": agent_id.replace("-", " ").title(), "version": "1.0.0",
            "team": "engineering", "role": "development", "description": "Read the fixture declarations.",
            "supported_versions": ["20.0"], "supported_editions": ["community", "enterprise"],
            "responsibilities": ["Inspect the exact target source."], "triggers": [agent_id.replace("-", " ")],
            "negative_triggers": [], "aliases": {"en": [], "my": []}, "tasks": ["backend"], "stages": ["BUILD"],
            "extensions": [".py"], "models": [], "modules": [], "required_skills": ["odoo-orm"],
            "optional_skills": [], "rules": [], "knowledge": [], "evidence": [], "required_capabilities": [],
            "capabilities": {}, "allowed_operations": [], "restricted_operations": [],
            "input_schema": ARTIFACT, "output_schema": ARTIFACT, "handoff_targets": [],
            "stop_conditions": ["Target source unavailable."], "verification": ["Check declaration scope."],
            "context_profile": "balanced", "fingerprint": hashlib.sha256(body.read_bytes()).hexdigest(),
            **changes,
        }
        self.write(root, ref, json.dumps(row))
        if not project:
            self.entries.append(ref)
        return ref, body

    def load(self, *, validate=False, extensions=None, project=None):
        self.write(self.root, "agents/registry.yaml", json.dumps({"schema_version": 1, "agents": self.entries}))
        with patch("eoc.agents.load_skill_registry", return_value=self.skills), patch(
            "eoc.agents.load_catalog", return_value=SimpleNamespace(rules=[]),
        ), patch("eoc.agents.load_knowledge", return_value=SimpleNamespace(documents=[])):
            return load_agent_registry(
                self.root, project=project, extension_config=extensions, validate_bodies=validate,
            )

    def extension_config(self, *paths):
        self.write(self.project, "local-agents/registry.yaml", json.dumps({"schema_version": 1, "agents": list(paths)}))
        self.write(self.project, "agents.local.yaml", json.dumps({
            "schema_version": 1, "registries": [
                {"namespace": "fictional", "scope": "organization", "path": "local-agents/registry.yaml"},
            ],
        }))
        return "agents.local.yaml"

    def test_declared_schema_and_progressive_body_loading(self):
        _, body = self.register("odoo-backend", triggers=["add a computed field"])
        catalog = self.load(validate=True)
        schema = json.loads((CHECKOUT / "configurations/agents.schema.json").read_text())
        self.assertEqual(set(schema["$defs"]["agent"]["required"]), REQUIRED_FIELDS)
        self.assertEqual(catalog.load_body("odoo-backend"), "# odoo-backend\n\nInspect the authorized source.\n")
        body.write_text("invalid body should be irrelevant to routing")
        result = route_agents(catalog, AgentRequest(query="Add a computed field"))
        self.assertEqual(result["primary"], "odoo-backend")
        self.assertEqual(result["execution"], "NOT RUN")
        self.assertNotIn("changed body", str(result))
        with self.assertRaisesRegex(AgentError, "fingerprint mismatch"):
            catalog.load_body("odoo-backend")

    def test_invalid_definition_and_missing_instruction_file(self):
        _, body = self.register("odoo-backend", supported_versions=["not-a-version"])
        with self.assertRaisesRegex(AgentError, "invalid supported Odoo versions"):
            self.load()
        self.entries.clear()
        _, body = self.register("odoo-backend")
        body.unlink()
        with self.assertRaisesRegex(AgentError, "AGENT.md: missing"):
            self.load()

    def test_missing_skills_rule_knowledge_and_handoff_targets(self):
        self.register("odoo-missing", required_skills=["odoo-absent"], rules=["EOC-ODO-999"],
                      knowledge=["EOC-KB-ORM-999"], handoff_targets=["odoo-absent"])
        with self.assertRaises(AgentError) as failure:
            self.load(validate=True)
        for part in ("unknown skill", "unknown rules reference", "unknown knowledge reference", "invalid handoff"):
            self.assertIn(part, str(failure.exception))

    def test_explicit_routing_respects_capability_scope_and_authorization(self):
        self.register("odoo-backend", capabilities={
            "source_read": True, "workspace_edit": "conditional", "deployment": False,
        }, allowed_operations=["source_read", "workspace_edit"], required_capabilities=["source_read"],
            restricted_operations=["deployment"], negative_triggers=["deploy it"],
        )
        catalog = self.load()
        result = route_agents(catalog, AgentRequest(
            agent="odoo-backend", query="deploy it", version="20.0",
            capabilities=("source_read", "workspace_edit", "deployment"),
            authorized_capabilities=("source_read", "deployment"),
        ))
        self.assertEqual(result["primary"], "odoo-backend")
        self.assertEqual(result["capabilities"]["source_read"]["effective"], "ALLOWED")
        self.assertEqual(result["capabilities"]["workspace_edit"]["effective"], "CONDITIONAL")
        self.assertEqual(result["capabilities"]["deployment"]["effective"], "DENIED")
        blocked = route_agents(catalog, AgentRequest(agent="odoo-backend", version="19.0"))
        self.assertEqual(blocked["status"], "BLOCKED")
        self.assertIsNone(blocked["primary"])

    def test_missing_tools_and_organization_restrictions_never_become_grants(self):
        self.register("odoo-backend", capabilities={"source_read": True}, allowed_operations=["source_read"],
                      required_capabilities=["source_read"])
        catalog = self.load()
        missing = route_agents(catalog, AgentRequest(agent="odoo-backend", authorized_capabilities=("source_read",)))
        self.assertEqual(missing["status"], "GUIDE_ONLY")
        self.assertEqual(missing["missing_capabilities"], ["source_read"])
        self.assertEqual(missing["capabilities"]["source_read"]["effective"], "UNAVAILABLE")
        denied = route_agents(catalog, AgentRequest(
            agent="odoo-backend", capabilities=("source_read",), authorized_capabilities=("source_read",),
            organization_policy={"source_read": "DENIED"}, project_policy={"source_read": "ALLOWED"},
        ))
        self.assertEqual(denied["capabilities"]["source_read"]["effective"], "DENIED")

    def test_forbidden_deployment_declaration_is_invalid(self):
        self.register("odoo-backend", capabilities={"deployment": "conditional"},
                      allowed_operations=["deployment"], required_capabilities=["deployment"])
        with self.assertRaisesRegex(AgentError, "prohibited in Phase 5"):
            self.load()

    def test_deterministic_english_and_myanmar_routes_with_narrow_support(self):
        self.register("odoo-backend", triggers=["add a computed field"], models=["purchase.order"],
                      aliases={"en": ["computed field"], "my": ["တွက်ချက်ထားတဲ့ field"]},
                      handoff_targets=["odoo-code-reviewer"])
        self.register("odoo-code-reviewer", triggers=["review a proposed change"], tasks=["review"], stages=["REVIEW"])
        catalog = self.load()
        for query in ("add a computed monetary field to purchase.order", "တွက်ချက်ထားတဲ့ field ထည့်ပါ"):
            result = route_agents(catalog, AgentRequest(query=query, task="backend", stage="BUILD"))
            self.assertEqual(result["primary"], "odoo-backend")
            self.assertEqual(result["recommended_next"], ["odoo-code-reviewer"])
            self.assertEqual(result["supporting"], [])
            self.assertEqual(result["required_skills"], ["odoo-orm"])
        first = route_agents(catalog, AgentRequest(query="add a computed field"))
        self.entries.reverse()
        self.assertEqual(first, route_agents(self.load(), AgentRequest(query="add a computed field")))

    def test_mixed_task_has_support_only_for_a_distinct_requested_role(self):
        self.register("odoo-backend", triggers=["add a computed field"])
        self.register("odoo-code-reviewer", triggers=["review a proposed change"], tasks=["review"])
        self.register("odoo-debugger", triggers=["analyze a traceback"])
        result = route_agents(self.load(), AgentRequest(
            query="Add a computed field and review a proposed change", task="backend",
        ))
        self.assertEqual(result["primary"], "odoo-backend")
        self.assertEqual(result["supporting"], ["odoo-code-reviewer"])

    def test_ambiguous_queries_and_stale_source_advertise_missing_inputs(self):
        self.register("odoo-backend", triggers=["add a computed field"], evidence=["source:field"])
        self.register("odoo-report", triggers=["generate a report"])
        catalog = self.load()
        result = route_agents(catalog, AgentRequest(query="Help with Odoo", task="backend"))
        self.assertIsNone(result["primary"])
        self.assertTrue(result["clarification"])
        stale = route_agents(catalog, AgentRequest(
            query="add a computed field", evidence=({"state": "STALE", "id": "field:purchase.order.amount", "kind": "field"},),
        ))
        self.assertEqual(stale["missing_evidence"], ["source:field"])
        current = route_agents(catalog, AgentRequest(
            query="add a computed field", evidence=({"state": "CURRENT", "id": "field:purchase.order.amount", "kind": "field"},),
        ))
        self.assertEqual(current["missing_evidence"], [])
        self.assertEqual(current["relevant_evidence"][0]["id"], "field:purchase.order.amount")
        ambiguous = route_agents(catalog, AgentRequest(
            query="add a computed field",
            evidence=("source:field", {"state": "CURRENT", "freshness": "STALE", "kind": "field"}),
        ))
        self.assertEqual(ambiguous["missing_evidence"], ["source:field"])

    def test_extension_references_are_verified_before_routing(self):
        self.register("odoo-backend")
        ref, _ = self.register("fictional-specialist", project=True, rules=["EOC-ODO-999"])
        with self.assertRaisesRegex(AgentError, "unknown rules reference"):
            self.load(project=self.project, extensions=self.extension_config(ref))

    def test_extensions_require_explicit_project_and_never_load_into_other_projects(self):
        self.register("odoo-backend")
        ref, _ = self.register("fictional-specialist", project=True)
        config = self.extension_config(ref)
        with self.assertRaisesRegex(ValueError, "explicitly authorized project"):
            self.load(extensions=config)
        extended = self.load(project=self.project, extensions=config)
        self.assertEqual(extended.agents["fictional-specialist"].trust, "untrusted_extension")
        self.assertNotIn(self.project.as_posix(), json.dumps(extended.agents["fictional-specialist"].record()))
        self.assertNotIn("fictional-specialist", self.load(project=self.project).agents)
        with self.assertRaisesRegex(ValueError, "within the authorized project"):
            self.load(project=self.root, extensions=str(self.project / config))

    def test_extension_duplicate_ids_and_sidecar_symlinks_are_rejected(self):
        self.register("odoo-backend")
        first, _ = self.register("fictional-specialist", project=True, prefix="first")
        second, _ = self.register("fictional-specialist", project=True, prefix="second")
        with self.assertRaisesRegex(AgentError, "duplicate agent ID"):
            self.load(project=self.project, extensions=self.extension_config(first, second))
        linked = self.project / second
        linked.unlink()
        linked.symlink_to(self.project / first)
        with self.assertRaisesRegex(AgentError, "without symlinks"):
            self.load(project=self.project, extensions=self.extension_config(second))


if __name__ == "__main__":
    unittest.main()
