"""Keep source-verified security guidance available in bounded design contexts."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.context import compact_source_links
from eoc.knowledge import load_knowledge
from eoc.knowledge_index import search
from eoc.skills import SkillRequest, load_skill_registry, select_skills
from eoc.workflow_adapters import _build_context
from eoc.workflow_catalog import load_workflow_catalog, plan_workflow
from eoc.workflow_engine import normalize_task

ROOT = Path(__file__).resolve().parents[1]
HEADER = "id,name,model_id,group_id/id,operation,domain"
REVISION = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
PURCHASE_ACCESS = "addons/purchase/security/ir.access.csv#L1-L11"
PREFIX = f"https://github.com/odoo/odoo/blob/{REVISION}/"


class SecurityContextRemediationTests(unittest.TestCase):
    def test_security_skill_and_knowledge_return_verified_current_format(self):
        catalog = load_skill_registry(ROOT)
        result = select_skills(catalog, SkillRequest(
            query="odoo access rights model ACL", task="security", version="20.0", edition="community",
            capabilities=("source-read",),
        ))
        self.assertEqual(result["primary"], "odoo-access-rights")
        body = catalog.load_body(result["primary"])
        self.assertIn(HEADER, body)
        self.assertIn("technical model name", body)
        self.assertIn("group-less rows restrict", body)
        knowledge = load_knowledge(ROOT)
        hits = search(knowledge, "access csv header ir.access", version="20.0", edition="community")
        evidence = next(item for item in hits if item["id"] == "EOC-KB-SEC-001")
        self.assertEqual(evidence["verification_status"], "VERIFIED")
        document = next(doc for doc in knowledge.documents if doc.id == evidence["id"])
        current = next(claim for claim in document.metadata["claims"] if claim["id"] == "c1")
        self.assertIn(HEADER, current["text"])
        self.assertIn("s4", current["sources"])

    def test_module_scaffolding_uses_current_format_and_target_scope(self):
        catalog = load_skill_registry(ROOT)
        request = SkillRequest(query="scaffold odoo addon", task="backend", version="20.0", edition="community",
                               capabilities=("source-read",))
        result = select_skills(catalog, request)
        self.assertEqual(result["primary"], "odoo-module-scaffolding")
        body = catalog.load_body(result["primary"])
        self.assertIn("load group definitions before `security/ir.access.csv`", body)
        self.assertIn(HEADER, body)
        self.assertIn("clean install and upgrade", body)
        earlier = select_skills(catalog, SkillRequest(
            query="scaffold odoo addon", task="backend", version="19.0", edition="community",
            capabilities=("source-read",),
        ))
        self.assertNotEqual(earlier["primary"], "odoo-module-scaffolding")

    def test_architect_retains_security_guidance_at_8000_units(self):
        task = normalize_task({
            "objective": "Design an Odoo module with purchase record access and multi-company isolation",
            "task": "backend", "model": "purchase.order", "gap_classification": "EXTENSION",
        }, budget=8000, profile="minimal")
        catalog = load_workflow_catalog(ROOT)
        stage = next(item for item in plan_workflow(catalog, task, "feature-development")["stages"]
                     if item["id"] == "design")
        with TemporaryDirectory() as project:
            package = _build_context(ROOT, Path(project), stage, task, {}, {"knowledge_read", "source_read"})
        body = package["context"]
        self.assertEqual(package["role"], "odoo-architect")
        self.assertLessEqual(package["estimated_units"], 8000)
        self.assertIn(HEADER, body)
        self.assertIn("Trace company restrictions per CRUD operation", body)
        self.assertIn(PURCHASE_ACCESS, body)
        self.assertIn(REVISION, body)
        self.assertNotIn("ir.model.access.csv", body)

    def test_compaction_reconstructs_each_pinned_locator(self):
        text = "\n".join((f"[Purchase]({PREFIX}{PURCHASE_ACCESS})", f"{PREFIX}README.md",
                          f"{PREFIX}odoo/tools/convert.py#L725-L780", "User text @src1/ remains as supplied."))
        compact = compact_source_links(text)
        body, legend = compact.split("\n\nPinned source prefixes", maxsplit=1)
        self.assertIn(f"@src2/{PURCHASE_ACCESS}", body)
        self.assertIn("@src1/ remains as supplied", body)
        self.assertIn(f"@src2/ = {PREFIX}", legend)
        self.assertEqual(body.replace("@src2/", PREFIX), text)
        self.assertEqual(compact_source_links(PREFIX + PURCHASE_ACCESS), PREFIX + PURCHASE_ACCESS)

    def test_historical_native_result_still_records_the_original_defect(self):
        observed = json.loads((ROOT / "evaluations/phase-6-1-native.json").read_text(encoding="utf-8"))
        original = observed["english_artifacts"]["odoo-architect"]
        self.assertIn("security/ir.model.access.csv", " ".join(original["module_structure"]))
        self.assertEqual(observed["roles"]["odoo-architect"]["input_sha256"],
                         "880b25986647fa80e20cb81c945c1dc1e9c6b5eb74ac281d75dd2148668b4948")
