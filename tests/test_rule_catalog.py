"""End-to-end checks against the distributed rule catalog."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DistributedCatalogTests(unittest.TestCase):
    def run_rules(self, *args):
        result = subprocess.run(
            [sys.executable, "-m", "eoc", "rules", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_distributed_catalog_validates_and_exports_every_registered_file(self):
        self.run_rules("validate")
        registry = json.loads((ROOT / "rules" / "registry.yaml").read_text(encoding="utf-8"))
        payload = json.loads(self.run_rules("export", "--format", "json"))
        exported = json.dumps(payload)
        for path in registry["rules"]:
            with self.subTest(path=path):
                self.assertIn(f'"{path}"', exported)

    def test_exact_id_keeps_global_controls_and_respects_version_scope(self):
        args = ("select", "--id", "EOC-V20-001", "--edition", "community")
        current = self.run_rules(*args, "--version", "20.0")
        self.assertIn("EOC-V20-001", current)
        self.assertIn("EOC-AI-007", current)
        future = self.run_rules("select", "--version", "21.0", "--edition", "community")
        self.assertNotIn("EOC-V20-001", future)
        self.assertIn("EOC-AI-007", future)

    def test_frontend_selection_is_repeatable(self):
        args = (
            "select", "--task", "frontend", "--version", "20.0",
            "--edition", "enterprise", "--extension", ".xml",
        )
        first = self.run_rules(*args)
        self.assertEqual(first, self.run_rules(*args))
        self.assertIn("EOC-FE-001", first)
        self.assertIn("EOC-AI-007", first)


if __name__ == "__main__":
    unittest.main()
