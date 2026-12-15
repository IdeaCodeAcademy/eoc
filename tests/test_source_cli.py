"""Exercise the Phase 3 CLI and the existing context budget on a fixture."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

EOC = Path(__file__).resolve().parents[1]


class SourceWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.project = Path(cls.temp.name).resolve()
        cls.authorized = cls.project / "odoo"
        (cls.authorized / "odoo").mkdir(parents=True)
        (cls.authorized / "odoo" / "release.py").write_text('version_info = (20, 0, 0, "final")\n')
        module = cls.authorized / "addons" / "purchase"
        module.mkdir(parents=True)
        (module / "__manifest__.py").write_text('{"name": "Purchase", "depends": [], "data": ["purchase.xml"]}\n')
        (module / "purchase.py").write_text(
            'raise RuntimeError("this source must never be executed")\n'
            "from odoo import api, fields, models\n"
            "class Purchase(models.Model):\n"
            "    _name = 'purchase.order'\n"
            "    amount_total = fields.Monetary()\n"
            "    @api.model\n"
            "    def _approval_allowed(self):\n"
            "        return True\n"
            "    def button_confirm(self):\n"
            "        return self._approval_allowed()\n"
        )
        (module / "purchase.xml").write_text(
            "<odoo><record id='order_form' model='ir.ui.view'>"
            "<field name='model'>purchase.order</field><field name='arch' type='xml'>"
            "<form><button name='button_confirm' type='object'/></form></field></record></odoo>"
        )
        (cls.project / "eoc.local.yaml").write_text(json.dumps({"discovery": {"sources": [
            {"name": "community", "type": "community", "path": "odoo"},
            {"name": "enterprise", "type": "enterprise", "path": "missing-enterprise", "optional": True},
        ]}}))
        subprocess.run(
            [sys.executable, "-m", "eoc", "source", "scan", "--project", str(cls.project)],
            cwd=EOC, check=True, capture_output=True, text=True,
        )

    def run_cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-m", "eoc", *args, "--project", str(self.project), "--format", "json"],
            cwd=EOC, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return json.loads(result.stdout)

    def test_cli_search_and_method_link_only_portable_evidence(self):
        result = self.run_cli("source", "method", "purchase.order", "button_confirm")
        first = result["results"][0]
        self.assertEqual(first["evidence"]["path"], "addons/purchase/purchase.py")
        self.assertEqual(first["evidence"]["line_start"], 9)
        self.assertEqual(result["source_scope"]["index_state"], "CURRENT")
        self.assertNotIn(str(self.project), json.dumps(result))
        discovery = self.run_cli("discover", "purchase approval by amount", "--limit", "5")
        self.assertEqual(discovery["functional_fit"], "UNVERIFIED")
        self.assertTrue(discovery["candidates"])
        self.assertTrue(any(source["origin"] == "enterprise" for source in discovery["source_scope"]["missing_sources"]))

    def test_cli_gap_preserves_unknown_fit_without_review(self):
        path = self.project / "purchase-requirement.yaml"
        path.write_text(json.dumps({"requirements": [
            {"id": "R1", "title": "Purchase approval", "version": "20.0", "edition": "community",
             "criteria": [{"id": "A1", "text": "Buyer needs approval by amount."}]},
        ]}))
        result = self.run_cli("gap", "--input", path.name)
        self.assertEqual(result["requirements"][0]["criteria"][0]["classification"], "UNVERIFIED")

    def test_source_aware_context_preserves_mandatory_rules_and_overflow(self):
        args = (
            "context", "build", "--task", "backend", "--query", "purchase approval based on amount",
            "--version", "20.0", "--edition", "community", "--include-source",
        )
        packet = self.run_cli(*args, "--budget", "8000")
        self.assertEqual(packet["status"], "OK")
        self.assertLessEqual(packet["estimated_units"], 8000)
        self.assertTrue(packet["source_evidence"])
        self.assertTrue(any(item["id"] == "EOC-AI-007" for item in packet["mandatory_rules"]))
        self.assertNotIn(str(self.project), json.dumps(packet))
        overflow = self.run_cli(*args, "--budget", "5", status=3)
        self.assertEqual(overflow["status"], "OVERFLOW")
        self.assertTrue(overflow["warnings"])
        self.assertFalse(overflow["source_evidence"])


if __name__ == "__main__":
    unittest.main()
