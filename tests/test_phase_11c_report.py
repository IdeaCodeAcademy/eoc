"""Compatibility exports stay local, bounded, redacted and explicit about missing evidence."""

import base64
import csv
import hashlib
import io
import json
import re
import unittest

from eoc.runtime_report import STAGES, STATUSES, render


def report():
    run = {"id": "synthetic", "version": "20.0", "edition": "community", "status": "PARTIAL",
           "started": "2026-01-01T00:00:00Z", "identity": {"host_os": "Darwin", "host_cpu": "arm64",
                                                           "python": "3.12", "postgres_version": "16.4"},
           "stages": {"install": {"status": "PASS"}, "upgrade": {"status": "BLOCKED"},
                      "browser": {"status": "unknown"}}, "cleanup": {"status": "PASS"}}
    return {"product": "0.2.0a3", "registry": {"20.0": {"revision": "a" * 40, "postgres_min": 16}},
            "runs": [run], "platforms": [{"name": "Linux", "status": "NOT_RUN"}],
            "reconciliation": {"findings": [{"id": "fixture", "status": "UNRESOLVED", "version": "20.0",
                                             "edition": "community"}]},
            "coverage": {"directions": [{"source": "19.0", "target": "20.0", "before": 100, "after": 98,
                                         "resolved": 2}]}}


def payload(document):
    match = re.search(r'<script type="application/json" id="data">(.*?)</script>', document, re.DOTALL)
    return json.loads(match[1])


class RuntimeReportTests(unittest.TestCase):
    def test_latest_receipt_drives_matrix_and_absent_rows_stay_unverified(self):
        sample = report()
        sample["runs"].append({**sample["runs"][0], "started": "2025-01-01T00:00:00Z", "status": "FAIL"})
        data = payload(render(sample, "html"))
        self.assertEqual(data["statuses"], list(STATUSES))
        self.assertEqual(data["stages"], STAGES)
        self.assertEqual(len(data["rows"]), 6)
        top, *others, private = data["rows"]
        self.assertEqual(top["run_count"], 2)
        self.assertEqual(top["host"], "macOS · arm64")
        self.assertEqual(top["status"], "PARTIAL")
        self.assertEqual(top["checks"]["browser"], "UNVERIFIED")
        self.assertEqual(top["checks"]["install"], "PASS")
        self.assertEqual(top["checks"]["upgrade"], "BLOCKED")
        self.assertEqual(top["checks"]["cleanup"], "PASS")
        self.assertEqual(top["checks"]["purchase"], "NOT_RUN")
        self.assertIsNone(top["revision"])
        self.assertEqual(top["expected_revision"], "a" * 40)
        self.assertEqual(private["status"], "BLOCKED")
        self.assertTrue(all(row["status"] == "NOT_RUN" for row in others))

    def test_report_data_is_inert_and_script_hash_matches(self):
        sample = report()
        fragment = "</script><img src=x onerror=alert(1)>"
        sample["runs"][0]["reason"] = fragment
        doc = render(sample, "html")
        self.assertNotIn(fragment, doc)
        self.assertEqual(payload(doc)["rows"][0]["reason"], fragment)
        self.assertIn("default-src 'none'", doc)
        self.assertNotIn("<script src=", doc)
        self.assertNotIn(".innerHTML", doc)
        script = doc.split("<script>")[1].split("</script>")[0]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", doc)
        for control in ("search", "version", "edition", "platform", "result", "reset", "theme", "print"):
            self.assertIn(f'id="{control}"', doc)

    def test_redacted_exports_do_not_modify_receipts(self):
        sample = report()
        run = sample["runs"][0]
        run.update(password="sensitive-value", reason="secret=sensitive-value")
        for fmt in ("markdown", "json", "html", "csv"):
            with self.subTest(fmt=fmt):
                rendered = render(sample, fmt)
                self.assertNotIn("sensitive-value", rendered)
                self.assertIn("[REDACTED]", rendered.replace("&#91;", "[").replace("&#93;", "]"))
        self.assertEqual(run["password"], "sensitive-value")
        self.assertEqual(json.loads(render(sample))["runs"][0]["password"], "[REDACTED]")

    def test_markdown_and_csv_guard_active_values(self):
        sample = report()
        sample["platforms"][0]["name"] = " =1+2"
        sample["runs"][0]["reason"] = "![logo](https://invalid.test/logo.svg)\n| unexpected |"
        exported = list(csv.DictReader(io.StringIO(render(sample, "csv"))))
        self.assertEqual({r["scope"] for r in exported}, {"runtime", "platform", "coverage", "reconciliation"})
        self.assertEqual(next(r for r in exported if r["scope"] == "platform")["platform"], "' =1+2")
        md = render(sample, "markdown")
        self.assertNotIn("![logo]", md)
        self.assertNotIn("| unexpected |", md)
        self.assertIn("Production remains BLOCKED", md)

    def test_empty_project_matrix_is_explicit(self):
        sample = {"product": "0.2.0a3"}
        rows = payload(render(sample, "html"))["rows"]
        self.assertFalse(any(row["status"] == "PASS" for row in rows))
        self.assertTrue(all(row["reason"] for row in rows))
        with self.assertRaises(ValueError):
            render(sample, "xml")
