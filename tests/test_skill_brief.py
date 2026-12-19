"""Compact selection guidance stays optional and preserves capability warnings."""

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import unittest

from eoc.__main__ import main


class SkillBriefTests(unittest.TestCase):
    def select(self, *args):
        stream = StringIO()
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                code = main(["skills", "select", *args])
            except SystemExit as exc:
                code = exc.code
        return code, stream.getvalue()

    def test_orm_preserves_selection_and_missing_capabilities(self):
        args = ("recordset behavior", "--skill", "odoo-orm")
        _, plain = self.select(*args)
        code, brief = self.select(*args, "--brief")
        self.assertEqual(code, 0)
        self.assertTrue(brief.startswith(plain))
        self.assertIn("Missing capabilities: source-read", brief)
        self.assertIn("Skill execution: NOT RUN", brief)
        self.assertIn("computed fields", brief)
        self.assertIn("conserved totals", brief)
        self.assertLess(len(brief.encode()), 1400)

    def test_other_primary_and_unresolved_selection(self):
        _, other = self.select("review", "--skill", "odoo-security-review", "--brief")
        self.assertIn("project rules", other)
        self.assertNotIn("computed fields", other)
        self.assertEqual(self.select("unclear", "--brief"), self.select("unclear"))

    def test_no_silent_machine_format_change(self):
        code, message = self.select("orm", "--brief", "--format", "json")
        self.assertNotEqual(code, 0)
        self.assertIn("--brief requires text output", message)
