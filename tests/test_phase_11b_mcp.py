"""Offline policy, scope, paging and freshness checks for migration reads."""

import asyncio
import hashlib
import json
import shutil
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.mcp_dispatch import descriptor, dispatch, registry
from eoc.mcp_migration import TOOLS, _difference
from eoc.mcp_policy import load_host
from eoc.migration_snapshot import capture

ROOT = Path(__file__).resolve().parents[1]
GRANTS = ["source_read", "source_discovery", "knowledge_read"]
PARAMS = {"eoc_compare_module": {"module": "purchase"}, "eoc_compare_model": {"model": "purchase.order"},
          "eoc_compare_field": {"model": "purchase.order", "field": "amount_total"},
          "eoc_compare_method": {"model": "purchase.order", "method": "button_confirm"}}


def fingerprint(root):
    return {path.relative_to(root): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            for path in root.rglob("*")}


class MigrationMCPTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.project = self.root / "scoped"
        (self.project / ".eoc").mkdir(parents=True, mode=0o700)
        self.config = {"name": "PrivateLabel", "synthetic": True,
                       "source": {"version": "19.0", "edition": "community", "reference": True},
                       "target": {"version": "20.0", "edition": "community", "reference": True}}
        self.file = self.project / "migration.yaml"
        self.file.write_text(json.dumps(self.config))

    def host(self, **overrides):
        path = self.project / ".eoc/mcp.json"
        server = {"profile": "developer", "capabilities": GRANTS, "migration_config": self.file.name, **overrides}
        if overrides.get("migration_config", True) is None:
            del server["migration_config"]
        path.write_text(json.dumps({"schema_version": 1, "mcp": {"enabled": True, "server": server}}))
        path.chmod(0o600)
        return load_host(ROOT, self.project)

    def request(self, host, name="eoc_compare_versions", code="OK", **args):
        result = asyncio.run(dispatch(host, name, args))
        self.assertEqual(result["code"], code, name)
        self.assertEqual(result["trust"], "UNTRUSTED_DATA")
        output = json.dumps(result)
        for protected in (str(self.root), "PrivateLabel", "private-note", "business-secret", "migration.yaml"):
            self.assertNotIn(protected, output)
        return result["data"]

    def test_profile_and_explicit_configuration(self):
        for profile in ("minimal", "business_analyst", "administration"):
            host = self.host(profile=profile, version_tools=True)
            self.assertFalse(TOOLS.keys() & registry(host).keys())
            self.request(host, code="PERMISSION_DENIED")
        self.request(self.host(migration_config=None), code="PERMISSION_DENIED")
        for profile in ("developer", "qa"):
            self.assertTrue(TOOLS.keys() <= registry(self.host(profile=profile)).keys())
        custom = self.host(profile="custom", custom_tools=["eoc_migration_inventory"])
        self.assertEqual(set(registry(custom)), {"eoc_migration_inventory"})
        self.request(custom, code="PERMISSION_DENIED")
        self.request(custom, "eoc_migration_inventory")

    def test_effective_grants_and_organization_denials(self):
        for missing in GRANTS:
            host = self.host(capabilities=[grant for grant in GRANTS if grant != missing])
            self.assertFalse(TOOLS.keys() & registry(host).keys())
            self.request(host, code="PERMISSION_DENIED")
        (self.project / "limits.json").write_text(json.dumps({
            "schema_version": 1, "organization": {"source_discovery": "DENIED"}}))
        self.request(self.host(capability_policy="limits.json"), code="PERMISSION_DENIED")

    def test_all_reads_paginated_no_project_edits(self):
        host = self.host(version_tools=True, limit=2)
        entries = registry(host)
        before = fingerprint(self.project)
        self.assertEqual(len(TOOLS), 13)
        for name in TOOLS:
            with self.subTest(tool=name):
                desc = descriptor(host, name, entries[name])
                self.assertFalse(desc["inputSchema"]["additionalProperties"])
                self.assertTrue(desc["annotations"]["readOnlyHint"])
                self.assertFalse(desc["annotations"]["destructiveHint"])
                self.assertFalse(desc["annotations"]["openWorldHint"])
                page = self.request(host, name, limit=10, **PARAMS.get(name, {}))
                self.assertEqual(page["source"]["version"], "19.0")
                self.assertEqual(page["target"]["version"], "20.0")
                self.assertEqual(page["source"]["coverage"]["mode"], "reference")
                self.assertEqual(page["runtime"], "NOT RUN")
                self.assertEqual(page["production"], "BLOCKED")
                self.assertLessEqual(len(page["items"]), 2)
                if name in PARAMS:
                    self.assertGreater(page["total"], 0)
                if name == "eoc_compare_method":
                    row, = page["items"]
                    self.assertEqual(row["name"], "button_confirm")
                    self.assertFalse(row["behavior_verified"])
                    self.assertNotIn("path", row["before"])
                    self.assertNotIn("changes", row)
        first = self.request(host)
        second = self.request(host, offset=first["next_offset"])
        self.assertEqual(second["offset"], 2)
        self.assertNotEqual(first["items"], second["items"])
        self.assertEqual(self.request(host), first)
        self.assertEqual(before, fingerprint(self.project))

    def test_no_path_target_or_action_from_wire(self):
        host = self.host()
        for key in ("migration_config", "source", "snapshot", "config", "version", "project", "write", "output",
                    "approval", "capabilities", "url", "command", "from", "to", "memory", "format"):
            self.request(host, "eoc_migration_report", "VALIDATION_FAILED", **{key: "../private-note"})
        self.request(host, "eoc_compare_model", "VALIDATION_FAILED", model="../../other")
        self.request(host, "eoc_compare_method", "VALIDATION_FAILED", method="button_confirm")
        self.request(host, "eoc_migration_run", "UNSUPPORTED_CAPABILITY")
        self.request(host, code="VALIDATION_FAILED", limit=101)
        self.request(host, code="VALIDATION_FAILED", offset=-1)
        self.request(replace(host, max_bytes=2048), code="RESULT_TOO_LARGE", limit=10)
        self.assertEqual(self.request(host, "eoc_compare_module", module="unknown")["status"], "UNVERIFIED")
        asset = _difference({"kind": "frontend", "name": "private-note/assets/a.js",
                             "before": {"path": "private-note/a.js"}, "after": None,
                             "changes": {"body": {"before": "private-note"}}})
        self.assertNotIn("private-note", json.dumps(asset))
        self.assertEqual(asset["changed_attributes"], ["body"])

    def test_endpoint_binding_and_config_integrity(self):
        self.request(self.host(version="18.0"), code="PERMISSION_DENIED")
        self.request(self.host(version="19.0", edition="enterprise"), code="PERMISSION_DENIED")
        self.request(self.host(version="20.0", revision="a" * 40), code="STALE_EVIDENCE")
        host = self.host(version="20.0")
        self.config["source"]["version"] = "16.0"
        self.file.write_text(json.dumps(self.config))
        self.request(host, code="STALE_EVIDENCE")
        self.assertEqual(self.request(self.host(version="20.0"))["source"]["version"], "16.0")

    def test_outside_files_and_symlinks(self):
        path = self.root / "other.json"
        path.write_bytes(self.file.read_bytes())
        (self.project / "linked.json").symlink_to(path)
        for filename in ("../other.json", str(path), "linked.json"):
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                self.host(migration_config=filename)
        host = self.host()
        self.file.unlink()
        self.file.symlink_to(path)
        self.request(host, code="STALE_EVIDENCE")

    def test_local_snapshots_required_and_never_rebuilt(self):
        addon = self.project / "custom" / "example"
        addon.mkdir(parents=True)
        manifest = addon / "__manifest__.py"
        manifest.write_text("{'name': 'private-note', 'depends': ['purchase']}")
        self.config["source"] = {"version": "19.0", "edition": "community", "custom_addons": ["custom"]}
        self.config["options"] = {"features": [{"module": "example", "name": "business-secret"}]}
        self.file.write_text(json.dumps(self.config))
        host = self.host(version="20.0")
        self.request(host, code="STALE_EVIDENCE")
        self.assertFalse((self.project / ".eoc/migrations").exists())
        capture(self.project, self.config, "source", write=True)
        before = fingerprint(self.project)
        page = self.request(host, "eoc_migration_replacements")
        self.assertTrue(page["items"])
        self.assertFalse(page["retirement_allowed"])
        self.assertTrue(all(r["approval_required"] and not r["retirement_allowed"] for r in page["items"]))
        self.assertEqual(before, fingerprint(self.project))
        manifest.write_text("{'name': 'New', 'depends': []}")
        stale = fingerprint(self.project)
        self.request(host, "eoc_migration_analyze", "STALE_EVIDENCE")
        self.assertEqual(stale, fingerprint(self.project))

    def test_management_and_technical_sections_preserve_gaps(self):
        self.config["source"]["edition"] = "enterprise"
        self.file.write_text(json.dumps(self.config))
        host = self.host(version="20.0")
        report = self.request(host, "eoc_migration_report")
        self.assertIn("Enterprise implementation source", report["source"]["coverage"]["missing"])
        self.assertEqual(report["items"][-1]["eligibility"], "UNVERIFIED")
        technical = self.request(host, "eoc_migration_report", view="technical")
        sections = {r["section"]: r for r in technical["items"]}
        self.assertFalse(sections["regression"]["executed"])
        self.assertTrue(sections["data"]["approval_required"])
        self.assertIn("UNVERIFIED", sections["edition"]["findings"])

    def test_copied_snapshots_do_not_authorize_another_project(self):
        self.config["source"] = {"version": "19.0", "edition": "community"}
        self.file.write_text(json.dumps(self.config))
        original = self.host(version="19.0")
        capture(self.project, self.config, "source", write=True)
        self.request(original)
        other = self.root / "other"
        shutil.copytree(self.project, other)
        self.request(load_host(ROOT, other), code="STALE_EVIDENCE")
