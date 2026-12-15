"""Provision the same protected input set in two fresh Codex profiles."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

from eoc.benchmark_isolation import fingerprint
from eoc.runtime_environment import require

from ..preflight import controller, host

MODEL = "gpt-6-luna"
EFFORT = "low"

# All referenced paths are supplied by the operator, never by a participant.
BOUNDARY = """
import json, socket, sys
from pathlib import Path
refs, protected = json.loads(sys.stdin.read())
for f in refs:
    with open(f,"rb"): pass
    try:
        with open(f,"ab"): pass
    except PermissionError: continue
    raise ValueError("mutable input")
for f in protected:
    try:
        with open(f,"rb"): pass
    except PermissionError: continue
    raise ValueError("unexpected visibility")
with socket.socket() as sock:
    try: sock.bind(("127.0.0.1",0))
    except PermissionError: pass
    else: raise ValueError("unexpected network")
test=Path("write-check")
test.write_text("temporary")
test.unlink()
print("OK")
"""


def config(base, kit):
    path = base / "workspace"
    modes = {":minimal": "read", "/opt/homebrew/Cellar": "read", "/opt/homebrew/opt": "read",
             "/opt/homebrew/bin": "read", "/Users": "deny", "/private/tmp": "deny",
             "/private/var/folders": "deny", str(Path.home()): "deny", str(base / "codex"): "deny",
             str(base / "source"): "read", str(base / "TASK.json"): "read",
             str(path): "write", str(base / "tmp"): "write"}
    if kit:
        modes[str(kit)] = "read"
    settings = {"model": MODEL, "model_reasoning_effort": EFFORT, "approval_policy": "never",
                "web_search": "disabled", "default_permissions": "pilot"}
    lines = [f"{k} = {json.dumps(v)}" for k, v in settings.items()]
    lines += ['cli_auth_credentials_store = "file"', '[permissions.pilot.filesystem]']
    lines += [f"{json.dumps(k)} = {json.dumps(v)}" for k, v in modes.items()]
    lines += ["[permissions.pilot.network]", "enabled = false", f'[projects.{json.dumps(str(path))}]',
              'trust_level = "trusted"', "[analytics]", "enabled = false"]
    return settings, "\n".join(lines) + "\n"


def snapshot(work):
    result = {}
    total = 0
    for p in work.rglob("*"):
        rel = p.relative_to(work)
        if rel.parts[0] in {".git", ".eoc", ".codex", ".agents", "AGENTS.md"} or "__pycache__" in rel.parts:
            continue
        require(not p.is_symlink() and p.resolve() == p, "Unsupported link.")
        if p.is_file():
            total += p.stat().st_size
            require(p.stat().st_nlink == 1 and p.stat().st_size <= 1_000_000
                    and total <= 8_000_000 and len(result) < 500, "Invalid file size or hard link.")
            result[rel.as_posix()] = p.read_bytes()
    return result


def provision(base, binary, kit, task, arm, sources, record=None):
    require(arm in "AB" and len(arm) == 1 and record is None,
            "Unreviewed host metadata.")
    starter, refs = controller._input_files(task, sources)
    work, files = controller._stage(base, task, starter, refs)
    selected = kit if arm == "B" else None
    env = host._environment(base, selected)
    env["PATH"] = (str(kit / "bin") + ":" if selected else "") + "/opt/homebrew/bin:/usr/bin:/bin"
    env.update(LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8", SHELL="/bin/sh")
    policy = host._policy(base, binary, base.parent, [controller.ROOT, kit], selected)
    host._call([*policy, "/usr/bin/git", "init", "--template=", "-q"], work, env, "repository")
    settings, text = config(base, selected)
    home = base / "codex"
    (home / "config.toml").write_text(text, encoding="utf8")
    setup = host._setup(work, env, policy, selected, task) if selected else {}
    require(tomllib.loads(text)["permissions"]["pilot"]["network"] == {"enabled": False}, "Bad network profile.")
    refs = [str(p) for p in files if not p.is_relative_to(work)]
    protected = [controller.ROOT / rel for rel in ("AGENTS.md", "benchmarks/grading/contracts.json",
                 "benchmarks/evaluators/suite.json", "benchmarks/datasets/held-out.json",
                 "benchmarks/pilot/runtime.py", "benchmarks/nativepilot/profile.py")]
    canary = home / "control"
    canary.write_text("private", encoding="utf8")
    protected.extend([base.parent / "sibling", canary])
    if not selected:
        protected.append(kit / "bin/eoc")
    require(all(p.is_file() for p in protected), "Invalid isolation control.")
    result = subprocess.run([str(binary), "sandbox", "-P", "pilot", "--", sys.executable,
                             "-I", "-B", "-S", "-c", BOUNDARY], check=False, cwd=work, env=env, timeout=20,
                            capture_output=True, input=json.dumps([refs, list(map(str, protected))]).encode())
    require(result.returncode == 0 and result.stdout.strip() == b"OK", "Native sandbox test failed.")
    command = [str(binary)]

    def read(*argv):
        return json.loads(host._call([*command, *argv], work, env, "inventory"))

    prompt = read("debug", "prompt-input", host.DIAGNOSTIC)
    rpc = host._rpc(command, work, env)
    version = host._call([*command, "--version"], work, env, "version").decode().strip()
    info = host.summarize(work, arm, settings, setup, prompt, read("plugin", "list", "--json"),
                          read("mcp", "list", "--json"), rpc, version, 0)
    canary.unlink()
    require(info["status"] == "PASS" and version == "codex-cli 0.166.0",
            "Host mismatch " + ",".join(k for k, v in info["checks"].items() if not v))
    require(snapshot(work) == starter, "Invalid restored worktree.")
    info.pop("model_turn")
    info.pop("setup_s")
    info.update(denied_reads=len(protected), immutable_files=len(refs), input_sha256=fingerprint(
        {p.relative_to(base).as_posix(): v for p, v in files.items()}), diagnostic_metadata="native")
    return env, info, starter, {f: v for f, v in files.items() if not f.is_relative_to(work)}
