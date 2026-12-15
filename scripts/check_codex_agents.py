"""Verify Codex discovers generated project role definitions without a model turn."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
ROLE = re.compile(r"^([a-z0-9_-]+): \{\n(.*?)\n\}$", re.MULTILINE | re.DOTALL)


def _role_descriptions(value):
    if isinstance(value, dict):
        properties = value.get("properties")
        if isinstance(properties, dict) and isinstance(properties.get("agent_type"), dict):
            description = properties["agent_type"].get("description", "")
            return dict(ROLE.findall(description.partition("Available roles:")[2]))
        for found in map(_role_descriptions, value.values()):
            if found:
                return found
    if isinstance(value, list):
        for found in map(_role_descriptions, value):
            if found:
                return found
    return {}


def _read_roles(binary, workspace, environment):
    command = [binary, "debug", "prompt-input", "EOC offline role configuration probe"]
    result = subprocess.run(command, cwd=workspace, env=environment, capture_output=True, text=True, timeout=15, check=False)
    if result.returncode:
        raise RuntimeError("the installed Codex prompt-input diagnostic did not succeed")
    return _role_descriptions(json.loads(result.stdout))


def probe(binary):
    from eoc.agents import load_agent_registry
    from eoc.codex_agent import render_codex_agent

    catalog = load_agent_registry(ROOT, validate_bodies=True)
    with TemporaryDirectory(prefix="eoc-codex-agent-discovery-") as temporary:
        root = Path(temporary).resolve()
        project = root / "workspace"
        roles = project / ".codex" / "agents"
        roles.mkdir(parents=True)
        for folder in ("home", "codex"):
            (root / folder).mkdir()
        (root / "codex" / "config.toml").write_text(
            f'[projects.{json.dumps(str(project))}]\ntrust_level = "trusted"\n', encoding="utf-8",
        )
        environment = {"HOME": str(root / "home"), "CODEX_HOME": str(root / "codex"), "PATH": os.environ["PATH"],
                       "HTTP_PROXY": "http://127.0.0.1:1", "HTTPS_PROXY": "http://127.0.0.1:1",
                       "ALL_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}
        subprocess.run(["git", "init", "-q", str(project)], cwd=project, env=environment, check=True, timeout=10)
        expected = {role.id: role.metadata["description"] for role in catalog.agents.values()}
        before = _read_roles(binary, project, environment)
        for role in catalog.agents.values():
            (roles / f"{role.id}.toml").write_text(render_codex_agent(role, catalog.load_body(role.id)), encoding="utf-8")
        after = _read_roles(binary, project, environment)
        installed = {name for name, description in expected.items() if after.get(name) == description and name not in before}
        return {"canonical_validation": "PASS", "adapter_generation": "PASS", "generated": len(expected),
                "native_configuration_discovery": "PASS" if len(installed) == len(expected) else "FAIL",
                "native_discovered": len(installed), "missing": sorted(expected.keys() - installed),
                "diagnostic": "codex debug prompt-input, agent_type choices before and after project staging",
                "native_agent_invocation": "NOT RUN", "hosted_model_evaluation": "NOT RUN"}


def main():
    sys.path.insert(0, str(ROOT))
    binary = shutil.which("codex")
    if binary is None:
        print(json.dumps({"native_configuration_discovery": "BLOCKED", "reason": "Codex CLI unavailable",
                          "native_agent_invocation": "NOT RUN", "hosted_model_evaluation": "NOT RUN"}, indent=2))
        return 2
    result = probe(binary)
    version = subprocess.run([binary, "--version"], capture_output=True, text=True, check=True, timeout=5)
    print(json.dumps({"codex_version": version.stdout.strip(), **result}, indent=2, sort_keys=True))
    return 0 if result["native_configuration_discovery"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
