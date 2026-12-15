"""Protocol scenario Z. Run under the pinned optional SDK environment."""

import asyncio
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from scripts.demonstrate_phase_9 import TICKET, demonstrate


class TicketWorkflowTests(unittest.TestCase):
    def test_ticket_workflow(self):
        report = asyncio.run(demonstrate())
        self.assertEqual(report["ticket"]["ticket_id"], TICKET)
        self.assertEqual(report["initialized"]["status"], "AVAILABLE")
        self.assertTrue(all(ref["fixture"] for ref in report["references"]))
        self.assertEqual(report["discovery"]["kind"], "SYNTHETIC_SOURCE")
        self.assertIsNone(report["discovery"]["revision"])
        self.assertEqual(report["runtime_metadata_comparison"]["company_configuration"], "UNKNOWN")
        workflow = report["workflow"]
        self.assertEqual(workflow["analyst"], "odoo-business-analyst")
        self.assertTrue(workflow["rule_ids"])
        self.assertIn("EOC-KB-PUR-002", workflow["knowledge_ids"])
        self.assertTrue(workflow["duplicate_intake_reused"])
        self.assertGreater(workflow["artifacts_verified"], 0)
        self.assertEqual(workflow["states"]["design-approval"], "WAITING_APPROVAL")
        self.assertEqual(workflow["states"]["implementation"], "SKIPPED")
        self.assertGreater(workflow["design_memory_units"], 0)
        self.assertEqual(report["learning_candidate"]["status"], "CANDIDATE")
        self.assertEqual(report["quality"]["QG-02"]["observations"][0]["check"], "discovery")
        self.assertEqual(report["quality"]["QG-01"]["observations"][0]["status"], "NOT_RUN")
        self.assertEqual(len(report["proposals"]), 2)
        path = Path(__file__).resolve().parents[1] / "configurations/mcp-proposal.schema.json"
        schema = json.loads(path.read_text())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        for item in report["proposals"]:
            validator.validate(item["draft"])
            self.assertFalse(item["assessment"]["allowed"])
            self.assertEqual(item["assessment"]["approval"], "PENDING")
        self.assertEqual(report["external_writes"], 0)
        self.assertEqual(report["production_release"], "BLOCKED")
        self.assertNotIn("/private/", json.dumps(report))

