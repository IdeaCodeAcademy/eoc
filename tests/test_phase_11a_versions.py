"""Fixed expectations for independent synthetic projects."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc import versions
from eoc.__main__ import main
from eoc.installer import LAUNCHER
from eoc.mcp_dispatch import dispatch, registry
from eoc.mcp_policy import load_host
from eoc.mcp_versions import TOOLS
from eoc.source_index import SourceIndexError, scan
from eoc.source_project import load_project
from eoc.version_detection import detect
from eoc.workflow_catalog import load_workflow_catalog, plan_workflow
from scripts.build_release import build

ROOT = Path(__file__).resolve().parents[1]
PIN = "3cd2912ec1fd23193316157c1fa0001226b5cda0"


class VersionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.env = {"PATH": os.defpath, "HOME": str(self.project), "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull, "PIP_NO_INDEX": "1", "PIP_CONFIG_FILE": os.devnull}

    def write(self, path, text):
        file = self.project / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        return file

    def core(self, major):
        self.write("odoo/odoo/release.py", f"version_info = ({major}, 0, 0, 'final', 0)\nraise RuntimeError()\n")
        self.write("odoo/addons/base/__manifest__.py", "{'name':'Base'}")

    def sample(self, major):
        self.core(major)
        row = detect(self.project)
        self.assertEqual(row["status"], "RESOLVED")
        self.assertEqual(row["version"], f"{major}.0")
        self.assertEqual(row["edition"], "community")
        self.assertEqual(row["confidence_basis"], "release")
        self.assertIsNone(row["runtime_version"])
        self.assertIn("core Git revision", row["missing"])
        self.assertEqual(row["product_version"], "0.2.0a4")

    def test_a_source_20(self):
        self.sample(20)

    def test_b_source_19(self):
        self.sample(19)

    def test_c_source_18(self):
        self.sample(18)

    def test_d_source_17(self):
        self.sample(17)

    def test_e_source_16(self):
        self.sample(16)

    def test_f_legacy(self):
        for major in range(11, 16):
            with self.subTest(series=major):
                self.sample(major)
                version = f"{major}.0"
                self.assertEqual(versions.profile(version)["status"], "DETECTION_ONLY")
                self.assertEqual(versions.facts(version), [])

    def test_g_unknown(self):
        self.assertEqual(detect(self.project)["status"], "UNKNOWN")
        self.core(27)
        self.assertEqual(detect(self.project)["version"], "27.0")
        self.assertEqual(versions.profile("27.0")["status"], "UNSUPPORTED")
        with self.assertRaises(ValueError):
            versions.profile("20.x")

    def test_h_branch_conflict(self):
        subprocess.run(["git", "init", "-q", "-b", "20.0"], cwd=self.project, env=self.env, check=True)
        self.assertIsNone(detect(self.project)["version"])
        self.core(19)
        data = detect(self.project)
        self.assertEqual(data["git_versions"], ["20.0"])
        self.assertEqual(data["status"], "CONFLICT")
        self.assertIsNone(data["version"])
        with self.assertRaises(SourceIndexError):
            scan(load_project(self.project))

    def test_i_docker_conflict(self):
        self.core(19)
        self.write("compose.yaml", "services:\n  app:\n    image: 'odoo:18.0'\n")
        data = detect(self.project)
        self.assertEqual(data["docker_versions"], ["18.0"])
        self.assertEqual(data["status"], "CONFLICT")
        self.assertIsNone(data["version"])
        self.write("compose.yaml", "services:\n  app:\n    image: odoo:$TAG\n")
        self.assertEqual(detect(self.project)["docker_versions"], [])

    def test_j_enterprise_missing(self):
        self.core(17)
        data = detect(self.project, edition="enterprise")
        self.assertIn("authorized Enterprise source", data["missing"])
        self.assertFalse(data["enterprise_source"])
        self.assertEqual(data["license_authorization"], "UNKNOWN")
        self.assertEqual(data["enterprise_claims"], "UNVERIFIED")
        self.assertEqual(versions.facts("17.0", "enterprise"), [])

    def test_k_enterprise_dependency(self):
        self.core(18)
        self.write("custom-addons/b/__manifest__.py", "{'depends': ['web_enterprise']}")
        data = detect(self.project, edition="community")
        self.assertEqual(data["enterprise_dependencies"], ["web_enterprise"])
        self.assertEqual(data["status"], "CONFLICT")
        self.assertEqual(data["enterprise_installed_reported"], [])

    def test_y_mcp(self):
        self.core(19)
        self.assertTrue(set(TOOLS).isdisjoint(registry(load_host(ROOT, self.project, profile="developer"))))
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["init", "--profile", "full", "--project", str(self.project), "--non-interactive",
                                   "--mcp", "local", "--version-tools", "--community", "odoo"]), 0)
        host = load_host(ROOT, self.project)
        self.assertEqual(host.version, "19.0")
        self.assertTrue(set(TOOLS) <= registry(host).keys())

        def read(name, **params):
            result = asyncio.run(dispatch(host, "eoc_" + name, params))
            self.assertTrue(result["ok"], (name, result["code"]))
            return result["data"]

        self.assertEqual(read("version_detect")["version"], "19.0")
        self.assertEqual(read("versions_list")["total"], 10)
        self.assertEqual(read("version_support")["series"], "19.0")
        self.assertEqual(read("version_profile", version="17.0")["runtime_verification"], "NOT RUN")
        self.assertTrue(all(item["versions"] == ["19.0"] for item in read("version_evidence")["items"]))
        self.assertEqual(read("compatibility_explain", id="security.access.20")["revision"], PIN)
        self.assertEqual(read("compatibility_check")["detection"]["version"], "19.0")
        self.assertTrue(read("rules_select", version="19.0")["total"])
        for key in ("eoc_rules_select", "eoc_compatibility_check"):
            self.assertEqual(asyncio.run(dispatch(host, key, {"version": "20.0"}))["code"], "PERMISSION_DENIED")
        self.core(18)
        self.assertEqual(asyncio.run(dispatch(host, "eoc_rules_select", {}))["code"], "STALE_EVIDENCE")

    def test_z_clean_installer(self):
        release, root = self.project / "kit", self.project / "fresh"
        build(release)
        env = {**self.env, "EOC_PYTHON": str(Path(sys._base_executable).resolve())}

        def run(*args):
            return subprocess.check_output(args, cwd=self.project, env=env, timeout=90)

        run("sh", release / "install.sh", "--from", release, "--install-root", root, "--non-interactive")
        command = root / LAUNCHER
        self.assertEqual(json.loads(run(command, "version"))["version"], "0.2.0a4")
        self.assertEqual(json.loads(run(command, "versions", "validate"))["facts"], 236)
        self.assertEqual(json.loads(run(command, "versions", "show", "20.0"))["revision"], PIN)
        self.assertEqual(json.loads(run(command, "compatibility", "explain", "security.access.19"))["versions"], ["19.0"])
        run(command, "uninstall", "--non-interactive", "--yes")
        self.assertFalse(command.exists())

    def test_metadata_and_configuration(self):
        self.core(19)
        self.write("eoc.discovery.yaml", '{"version":"18.0"}')
        self.assertEqual(detect(self.project)["status"], "CONFLICT")
        self.write("eoc.discovery.yaml", '{"version":"19.0"}')
        self.write("runtime.json", '{"version":"19.0","edition":"community"}')
        self.write("mcp.json", '{"version":"18.0"}')
        data = detect(self.project, runtime_metadata="runtime.json", mcp_metadata="mcp.json")
        self.assertEqual(data["status"], "CONFLICT")
        self.assertEqual(data["runtime_verification"], "NOT RUN")
        with self.assertRaises(ValueError):
            detect(self.project, runtime_metadata="../outside.json")
        self.write("unsafe.json", '{"version":"19.0","url":"unnecessary"}')
        with self.assertRaises(ValueError):
            detect(self.project, runtime_metadata="unsafe.json")

    def test_registry_and_provenance(self):
        self.assertEqual(versions.validate()["facts"], 236)
        for version in versions.series():
            entry = versions.profile(version)
            self.assertEqual(entry["capabilities"].keys(), versions.CAPABILITIES)
            self.assertNotIn("FULLY_VERIFIED", entry["capabilities"].values())
        self.assertEqual(versions.profile("20.0")["revision"], PIN)
        self.assertEqual(versions.facts("20.0", revision="c" * 40), [])
        shutil.copytree(ROOT / "versions", self.project / "versions")
        path = self.project / "versions/registry.yaml"
        path.write_text(path.read_text().replace(PIN, "f" * 40))
        with self.assertRaisesRegex(ValueError, "pin mismatch"):
            versions.validate(self.project)

    def test_workflow_requires_scoped_edition(self):
        catalog = load_workflow_catalog(ROOT)
        for version in ("16.0", "19.0"):
            plan = plan_workflow(catalog, {"query": "Write a guide", "version": version, "edition": "community"},
                                 "documentation")
            self.assertEqual(plan["execution"], "NOT RUN")
        with self.assertRaises(ValueError):
            plan_workflow(catalog, {"query": "Write a guide", "version": "15.0", "edition": "community"},
                          "documentation")

    def test_w_addon_only(self):
        self.write("custom-addons/item/__manifest__.py", "{'version':'17.0.1.0.0'}")
        data = detect(self.project)
        self.assertEqual(data["addon_versions"], ["17.0"])
        self.assertEqual(data["confidence_basis"], "HINT_ONLY")
        self.assertEqual(data["edition"], "unknown")
        self.assertIsNone(data["version"])
        self.assertTrue(detect(self.project, version="18.0")["warnings"])

    def test_mixed_authorized_sources(self):
        self.core(18)
        self.write("extra/private_example/__manifest__.py", "{'name':'Synthetic'}")
        self.write("extensions/item/__manifest__.py", "{'depends':['private_example']}")
        sources = [{"name": kind, "type": kind, "path": path} for kind, path in (
            ("community", "odoo"), ("enterprise", "extra"), ("custom", "extensions"))]
        self.write("eoc.local.yaml", json.dumps({"sources": sources}))
        layout = detect(self.project)
        self.assertEqual(layout["source_layout"], "mixed")
        self.assertEqual(layout["enterprise_dependencies"], ["private_example"])
        self.assertEqual(layout["enterprise_installed_reported"], [])
        self.assertEqual(layout["edition"], "unknown")
        self.write("runtime.json", '{"version":"18.0","installed_enterprise_modules":["private_example"]}')
        observed = detect(self.project, runtime_metadata="runtime.json")
        self.assertEqual(observed["edition"], "enterprise")
        self.assertEqual(observed["license_authorization"], "UNKNOWN")
        self.assertEqual(observed["runtime_verification"], "NOT RUN")
