"""Phase 9 local tools exercise real disposable EOC ledgers without an MCP SDK."""

import asyncio
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eoc.mcp_contract import CAPS, Host, MCPFault
from eoc.mcp_dispatch import dispatch
from eoc.mcp_services import invoke, tools
from eoc.memory_portable import promote
from eoc.memory_store import MemoryStore
from eoc.quality import run_quality
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import normalize_task, start_workflow
from eoc.workflow_store import WorkflowStore
from scripts.benchmark_phase_9 import prepare_project

ROOT = Path(__file__).resolve().parents[1]
QUERY = {"query": "purchase approval"}
MODEL = {"model": "purchase.order"}
METHOD = {**MODEL, "method": "button_confirm"}


def snapshot(project):
    return {path.relative_to(project): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in project.rglob("*") if path.is_file()}


class ServiceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.host = Host(ROOT, self.project, profile="custom", custom_tools=tuple(tools()), capabilities=CAPS)

    def prepare(self):
        configured = prepare_project(self.project)
        self.host = replace(self.host, source_config=configured.source_config)

    def call(self, action, args=None, *, host=None, code="OK"):
        envelope = asyncio.run(dispatch(host or self.host, "eoc_" + action, args or {}))
        self.assertEqual(envelope["code"], code, action)
        self.assertEqual(envelope["ok"], code == "OK")
        text = json.dumps(envelope)
        self.assertNotIn(str(self.project), text)
        self.assertNotIn("synthetic body must stay private", text)
        return envelope["data"]

    def test_catalog_tools(self):
        before = snapshot(self.project)
        for family, action in (("rules", "list"), ("skills", "list"), ("knowledge", "search"),
                               ("agents", "list"), ("workflow", "list")):
            with self.subTest(family=family):
                args = QUERY if action == "search" else {}
                name = f"{family}_{action}"
                first = self.call(name, {**args, "limit": 1})
                second = self.call(name, {**args, "offset": first["next_offset"], "limit": 1})
                entry = {"id": first["items"][0]["id"]}
                self.assertNotEqual(entry["id"], second["items"][0]["id"])
                self.assertIn(entry["id"], str(self.call(family + "_show", entry)))
                if family == "knowledge":
                    self.assertTrue(self.call("knowledge_related", entry))
        self.assertTrue(self.call("project_status")["read_only"])
        self.assertIn("memory_read", self.call("project_capabilities")["effective"])
        self.assertTrue(self.call("knowledge_coverage")["items"])
        self.assertTrue(self.call("rules_search", QUERY)["items"])
        self.assertTrue(self.call("rules_select", QUERY)["items"])
        task = {"query": "Implement Python ORM model for purchase.order approval", "task": "backend"}
        self.assertTrue(self.call("skills_select", task))
        self.assertEqual(self.call("agents_select", task)["primary"], "odoo-backend-developer")
        self.assertTrue(self.call("agents_plan", task))
        self.assertTrue(self.call("workflow_plan", {**QUERY, "workflow": "feature-development"}))
        self.assertEqual(snapshot(self.project), before)

    def test_source_tools(self):
        self.prepare()
        before = snapshot(self.project)
        self.assertTrue(self.call("project_detect")["sources"])
        self.assertEqual(self.call("source_status")["state"], "CURRENT")
        for action, args in (
            ("modules", {}), ("model", MODEL), ("method", METHOD),
            ("field", {**MODEL, "field": "amount_total"}), ("views", MODEL),
            ("dependencies", {"module": "purchase"}),
        ):
            with self.subTest(action=action):
                self.assertTrue(self.call("source_" + action, args)["items"])
        self.assertTrue(self.call("source_overrides", METHOD)["declarations"])
        gap = self.call("gap_analyze", {**QUERY, "criteria": ["Approve at threshold", "Retain unrelated behavior"]})
        self.assertEqual(len(gap["requirements"][0]["criteria"]), 2)
        self.call("gap_analyze", {**QUERY, "criteria": ["Approve at threshold"] * 5})
        self.assertTrue(self.call("impact_analyze", {"query": "model:purchase.order"})["items"])
        self.assertEqual(snapshot(self.project), before)
        (self.project / "odoo/addons/purchase/purchase.py").write_text("# Changed fixture\n")
        self.call("source_model", MODEL, code="STALE_EVIDENCE")
        self.call("context_build", {**QUERY, "include_source": True}, code="STALE_EVIDENCE")

    def test_no_implicit_initialization(self):
        self.assertEqual(self.call("source_status")["state"], "MISSING")
        for action, args in (("quality_status", {}), ("workflow_status", {"id": "missing"}),
                             ("memory_search", QUERY), ("source_model", MODEL), ("test_status", {"id": "missing"})):
            self.call(action, args, code="MISSING_EVIDENCE")
        self.assertFalse(list(self.project.iterdir()))

    def test_service_rechecks_policy(self):
        with self.assertRaises(MCPFault) as denied:
            invoke(Host(ROOT, self.project), "eoc_memory_search", QUERY)
        self.assertEqual(denied.exception.code, "PERMISSION_DENIED")
        for extra in ({"project": "."}, {"agent": "odoo-architect"}, {"organization_memory": True}, {"limit": True}):
            with self.assertRaises(MCPFault) as invalid:
                invoke(self.host, "eoc_memory_search", {**QUERY, **extra})
            self.assertEqual(invalid.exception.code, "VALIDATION_FAILED")
        limited = replace(self.host, capabilities=frozenset({"knowledge_read"}))
        self.call("context_build", {**QUERY, "include_source": True}, host=limited, code="PERMISSION_DENIED")
        self.call("context_build", {**QUERY, "include_memory": True}, host=limited, code="PERMISSION_DENIED")
        self.assertEqual(self.call("discover", QUERY, host=limited)["source_scope"]["state"], "NOT_AUTHORIZED")

    def test_cross_project_memory(self):
        self.prepare()
        uid = self.call("memory_search", QUERY)["items"][0]["id"]
        other = self.project / "other"
        other.mkdir()
        prepare_project(other)
        restricted = replace(self.host, project=other)
        self.call("memory_show", {"id": uid}, host=restricted, code="MISSING_EVIDENCE")
        self.assertNotIn(uid, str(self.call("memory_search", QUERY, host=restricted)))
        self.assertNotIn(uid, str(self.call("context_build", {**QUERY, "include_memory": True}, host=restricted)))

    def test_memory_context(self):
        self.prepare()
        uid = self.call("memory_search", QUERY)["items"][0]["id"]
        self.assertEqual(self.call("memory_show", {"id": uid})["status"], "ACTIVE")
        packet = self.call("context_build", {**QUERY, "include_memory": True, "include_source": True})
        self.assertEqual(packet["memory"]["selected"][0]["id"], uid)
        self.assertEqual(packet["memory"]["trust"], "UNTRUSTED_DATA")
        self.assertTrue(packet["mandatory_rules"])
        self.assertTrue(packet["source_evidence"])
        recall = self.project / ".eoc/recall.json"
        recall.write_text('{"enabled":true}')
        recall.chmod(0o600)
        self.assertNotIn(uid, str(self.call("context_build", QUERY)))
        pinned = replace(self.host, revision="a" * 40)
        self.call("memory_show", {"id": uid}, host=pinned, code="STALE_EVIDENCE")
        self.call("context_build", {**QUERY, "include_memory": True}, host=pinned, code="STALE_EVIDENCE")

    def test_organization_memory(self):
        self.prepare()
        store = MemoryStore(self.project)
        uid = self.call("memory_search", QUERY)["items"][0]["id"]
        policy = self.project / ".eoc/memory-policy.json"
        policy.write_text('{"schema_version":1,"organization":"example","allow_promotion":true}')
        policy.chmod(0o600)
        lesson = json.loads((ROOT / "templates/memory-lesson.yaml").read_text())
        lesson.update(scope="organization", summary="Exercise the purchase approval policy with synthetic data.")
        actor = "fixture-reviewer"
        shared = promote(store, uid, lesson, actor=actor, confirm=True)["id"]
        granted = replace(self.host, organization_memory=True)
        self.assertNotIn(shared, str(self.call("memory_candidates")))
        self.assertIn(shared, str(self.call("memory_candidates", host=granted)))
        for action in ("review", "approve", "activate"):
            store.transition(shared, action, actor=actor, reason="Synthetic organization test")
        self.call("memory_show", {"id": shared}, code="MISSING_EVIDENCE")
        for action, args in (("memory_search", QUERY), ("context_build", {**QUERY, "include_memory": True})):
            self.assertNotIn(shared, str(self.call(action, args)))
            self.assertIn(shared, str(self.call(action, args, host=granted)))

    def test_stale_workflow(self):
        proof = self.project / "proof.md"
        proof.write_text("Original synthetic evidence")
        task = normalize_task({"version": "20.0", "edition": "community", "objective": "Review purchase approval",
                               "relevant_files": ["proof.md"]})
        run, _ = start_workflow(load_workflow_catalog(ROOT), WorkflowStore(self.project), task,
                                workflow="feature-development", mode="MANUAL")
        lookup = {"id": run["id"]}
        self.assertEqual(self.call("workflow_status", lookup)["state"], run["state"])
        self.assertEqual(self.call("workflow_report", lookup)["production_release_readiness"], "UNVERIFIED")
        proof.write_text("Changed evidence")
        for action in ("workflow_status", "workflow_report"):
            self.call(action, lookup, code="STALE_EVIDENCE")

    def test_quality_history(self):
        self.prepare()
        report = run_quality(self.project, module="purchase", version="20.0", edition="community", persist=True)
        lookup = {"id": report["fingerprint"]}
        before = snapshot(self.project)
        self.assertEqual(self.call("quality_status")["fingerprint"], lookup["id"])
        self.assertEqual(self.call("quality_report", lookup)["total"], len(report["results"]))
        self.assertTrue(self.call("quality_explain", {"id": report["results"][0]["gate_id"]}))
        self.call("quality_report", lookup, host=replace(self.host, edition="enterprise"), code="STALE_EVIDENCE")
        self.assertEqual(snapshot(self.project), before)
        # A quality reference inside an approved lesson cannot confer access to that ledger.
        store = MemoryStore(self.project)
        lesson = json.loads((ROOT / "templates/memory-lesson.yaml").read_text())
        lesson.update(title="Purchase approval tests", topic="purchase-special-rounding",
                      evidence=[{"origin": "ledger", "path": "quality:" + lookup["id"]}])
        uid = store.add(lesson, origin="fixture")["id"]
        for action in ("review", "approve", "activate"):
            store.transition(uid, action, actor="fixture-reviewer", reason="Synthetic quality test")
        self.assertIn(uid, str(self.call("memory_search", QUERY)))
        limited = replace(self.host, capabilities=CAPS - {"quality_read"})
        self.assertNotIn(uid, str(self.call("memory_search", QUERY, host=limited)))
        self.call("memory_show", {"id": uid}, host=limited, code="MISSING_EVIDENCE")
        packet = self.call("context_build", {**QUERY, "include_memory": True}, host=limited)
        self.assertNotIn(uid, str(packet))
        self.assertNotIn(lookup["id"], str(packet))

    def test_read_only_runner(self):
        # The Phase 7 fixture creates a real, isolated FAST validation result before the MCP read.
        if __package__:
            from . import test_phase_7_runner as runner_tests
        else:
            import test_phase_7_runner as runner_tests
        fixture = runner_tests.LocalRunnerTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        request = fixture.request()
        fixture.authorize(request)
        lookup = {"id": request["request_id"]}
        result = fixture.runner.execute(lookup["id"])
        self.host = replace(self.host, project=fixture.project)
        before = snapshot(fixture.directory)
        with patch("eoc.local_runner.Runner", return_value=fixture.runner):
            self.assertEqual(self.call("test_status", lookup)["state"], result["status"])
            self.assertEqual(self.call("test_results", lookup)["result_digest"], result["result_digest"])
            self.assertEqual(snapshot(fixture.directory), before)
            lock = fixture.runner.directory / "operator.lock"
            lock.unlink()
            self.call("test_status", lookup, code="MISSING_EVIDENCE")
            self.assertFalse(lock.exists())

    def test_myanmar_discovery(self):
        self.prepare()
        data = self.call("discover", {"query": "ဝယ်ယူမှု အတည်ပြုချက်"})
        self.assertIn("EOC-KB-PUR-002", [item["id"] for item in data["knowledge"]])
        self.assertIn("purchase.order", str(data["items"]))
        self.assertEqual(data["source_scope"]["runtime"], "UNKNOWN")
