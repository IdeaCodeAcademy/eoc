"""Offline checks for the native inventory and clock reconciliation."""

import unittest

from benchmarks.nativepilot.audit import timing_gap, verify_inventory


def inventory(skills, roles=18, tools=33):
    return {"expected_skills": skills, "project_skills": skills, "expected_roles": roles,
            "roles": roles, "expected_tools": tools, "mcp_tools": tools}


class AuditTests(unittest.TestCase):
    def test_catalog_follows_the_assigned_series(self):
        for version, skills in (("16.0", 47), ("17.0", 47), ("18.0", 47), ("19.0", 47), ("20.0", 48)):
            with self.subTest(version=version):
                verify_inventory(inventory(skills), "B", version, "community")
                verify_inventory(inventory(0, 0, 0), "A", version, "community")

    def test_reject_wrong_selection_even_when_host_agrees_with_itself(self):
        for arm, version, info in (("B", "19.0", inventory(48)), ("B", "20.0", inventory(47)),
                                   ("B", "19.0", inventory(47, 17)), ("A", "20.0", inventory(1, 0, 0)),
                                   ("B", "18.0", {**inventory(47), "expected_tools": 32})):
            with self.assertRaisesRegex(ValueError, "inventory mismatch"):
                verify_inventory(info, arm, version, "community")

    def test_report_clock_gap_without_rewriting_execution(self):
        row = {"started": "2026-01-01T23:59:55+00:00", "ended": "2026-01-02T01:00:05+00:00",
               "setup_s": 3, "elapsed_s": 7}
        self.assertEqual(timing_gap(row), 3600)
        self.assertEqual(row["elapsed_s"], 7)
        self.assertEqual(timing_gap({**row, "ended": "2026-01-02T00:00:05+00:00"}), 0)
