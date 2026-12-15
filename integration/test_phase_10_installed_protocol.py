"""Exercise installed EOC against the operator-provided SDK, offline over STDIO."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import eoc_build
import mcp


class InstalledProtocolTests(unittest.TestCase):
    def test_installed_stdio(self):
        with TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            wheel = project / eoc_build.build_wheel(project)
            prefix = project / "client"
            subprocess.run([Path(sys._base_executable).resolve(), "-I", "-B", "-m", "venv", "--copies", prefix],
                           check=True, timeout=120)
            python = prefix / "bin/python"
            env = {"HOME": temp, "PATH": os.defpath, "PIP_CONFIG_FILE": os.devnull, "PIP_NO_INDEX": "1"}
            subprocess.run([python, "-I", "-B", "-m", "pip", "install", "--no-index", "--no-deps",
                            "--no-compile", "--no-cache-dir", wheel], check=True, env=env,
                           cwd=project, stdout=subprocess.PIPE, timeout=120)
            # The wheel was installed first. Reuse only the integration environment's SDK dependencies.
            site, = prefix.glob("lib/python*/site-packages")
            sdk = Path(mcp.__file__).resolve().parents[1]
            self.assertNotIn("\n", str(sdk))
            (site / "sdk.pth").write_text(f"{sdk}\n", encoding="utf-8")
            info = subprocess.check_output([python, "-I", "-B", "-c", "import eoc;print(eoc.__file__)"],
                                           cwd=project, env=env, timeout=20, text=True)
            self.assertTrue(Path(info.strip()).is_relative_to(site))
            session = json.loads(subprocess.check_output(
                [prefix / "bin/eoc", "mcp", "test", "--transport", "stdio", "--json"],
                cwd=project, env=env, timeout=60))
            self.assertEqual(session["status"], "PASS")
            self.assertEqual(session["tools"], 4)
            self.assertEqual(session["calls"]["eoc_project_status"], "PASS")
