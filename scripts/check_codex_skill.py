"""Check Codex local repository discovery in an isolated temporary project."""

import argparse
import json
import os
import queue
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread


def _messages(workspace: Path) -> str:
    requests = (
        {"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "eoc-local-check", "version": "0.1.0"}}},
        {"method": "initialized"},
        {"id": 1, "method": "skills/list", "params": {"cwds": [str(workspace)], "forceReload": True}},
    )
    return "".join(json.dumps(request) + "\n" for request in requests)


def _response(binary: str, workspace: Path, environment: dict) -> dict:
    responses = queue.Queue()
    with subprocess.Popen([binary, "app-server", "--listen", "stdio://"], cwd=workspace,
                          env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as server:
        def read_response():
            for line in server.stdout:
                response = json.loads(line)
                if response.get("id") == 1:
                    responses.put(response)
                    return
            responses.put({"error": "Codex exited before returning skills/list"})

        reader = Thread(target=read_response, daemon=True)
        reader.start()
        try:
            server.stdin.write(_messages(workspace))
            server.stdin.flush()
            return responses.get(timeout=15)
        except queue.Empty:
            return {"error": "Timed out waiting for Codex skills/list"}
        finally:
            server.terminate()
            try:
                server.wait(timeout=3)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
            reader.join(timeout=2)


def discover(binary: str, sources: list[Path]) -> dict:
    with TemporaryDirectory(prefix="eoc-codex-discovery-") as temporary:
        root = Path(temporary)
        workspace = root / "workspace"
        workspace.mkdir()
        home = root / "home"
        home.mkdir()
        codex_home = root / "codex"
        codex_home.mkdir()
        (codex_home / "config.toml").write_text(
            f'[projects.{json.dumps(str(workspace.resolve()))}]\ntrust_level = "trusted"\n', encoding="utf-8",
        )
        environment = {"HOME": str(home), "CODEX_HOME": str(codex_home), "PATH": os.environ["PATH"],
                       "HTTP_PROXY": "http://127.0.0.1:1", "HTTPS_PROXY": "http://127.0.0.1:1",
                       "ALL_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}
        subprocess.run(["git", "init", "-q", str(workspace)], env=environment, check=True, timeout=10)
        expected = set()
        for source in sources:
            staged = workspace / ".agents" / "skills" / source.name
            staged.mkdir(parents=True)
            shutil.copyfile(source / "SKILL.md", staged / "SKILL.md")
            expected.add(source.name)
        response = _response(binary, workspace, environment)
        seen = set()
        scoped_errors = []
        for row in response.get("result", {}).get("data", []):
            for skill in row.get("skills", []):
                name = skill["name"]
                staged = workspace / ".agents" / "skills" / name / "SKILL.md"
                if (name in expected and Path(skill["path"]).resolve() == staged.resolve()
                        and skill.get("scope") == "repo" and skill.get("enabled")):
                    seen.add(name)
            scoped_errors.extend(row.get("errors", []))
        return {"native_discovery": "PASS" if seen == expected else "FAIL", "expected": len(expected),
                "discovered": len(seen), "missing": sorted(expected - seen),
                "protocol_error": response.get("error"), "discovery_error_count": len(scoped_errors),
                "hosted_invocation": "NOT RUN"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", nargs="*", help="canonical skill names, defaults to all")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / "skills"
    available = {path.name: path for path in root.iterdir() if (path / "SKILL.md").is_file()}
    if set(args.name) - available.keys() or not available:
        parser.error("choose existing canonical skill names")
    binary = shutil.which("codex")
    if binary is None:
        print(json.dumps({"native_discovery": "BLOCKED", "reason": "Codex CLI is unavailable",
                          "hosted_invocation": "NOT RUN"}, indent=2))
        return 2
    result = discover(binary, [available[name] for name in sorted(set(args.name) or available.keys())])
    version = subprocess.run([binary, "--version"], capture_output=True, text=True, check=True, timeout=5)
    print(json.dumps({"codex_version": version.stdout.strip(), **result}, indent=2, sort_keys=True))
    return 0 if result["native_discovery"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
