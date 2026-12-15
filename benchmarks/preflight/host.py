"""Local Codex discovery only. No turn, authentication, credential copying or provider transport."""

import hashlib
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path

from eoc.benchmark_experiment import digest

# Operator-reviewed macOS arm64 CLI and 0.2.0a4 installation inventory.
BINARY_SHA = "39acf979729dd290f9a24ee38b2914e036c91b65952872e28ae2a6b88a7db7c1"
INVENTORY_SHA = "f9bfe07024b70e7a836a5c322f3c6aaade15ea147e2418aac71c28a4542b7658"
MODEL_RECORD_SHA = "bce4bff5d5ed4edb00b018d380c94f29b11e02a401914bf4723ffda71032a65d"
PYTHON_SHA = "e401ac7a95cda75dee34a0cfe1e4faf0a6df1a501cf67887f177fb78cd4eb60a"
MODULES_SHA = "e1d61407312e02c8114974ae0029d74b883d738bdedea8e5b4bc8c237e8820aa"
DIAGNOSTIC = "Offline local configuration check. No task execution."
ROLE = re.compile(r"^([a-z0-9_-]+): \{\n(.*?)\n\}$", re.MULTILINE | re.DOTALL)
REQUIRED = ("--json", "--ephemeral", "--sandbox", "--model", "--cd")
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
EFFORT = ("minimal", "low", "medium", "high", "xhigh", "ultra")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_catalog(path, model, effort):
    """Accept only the reviewed, detached single model. Never load a login or ambient cache."""
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 1_000_000,
            "Invalid detached model catalog.")
    value = json.loads(path.read_bytes())
    require(isinstance(value, dict) and set(value) == {"models"} and isinstance(value["models"], list)
            and len(value["models"]) == 1, "Supply a detached single-model catalog.")
    record = value["models"][0]
    require(isinstance(record, dict) and digest(record) == MODEL_RECORD_SHA, "Unreviewed model record.")
    require(record["slug"] == model and effort in {r["effort"] for r in record["supported_reasoning_levels"]},
            "Selected model or effort differs from the reviewed catalog.")
    return record


def _end(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=5)


def _call(cmd, work, env, name, timeout=30):
    with subprocess.Popen(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, start_new_session=True) as proc:
        try:
            data, _ = proc.communicate(timeout=timeout)
            require(proc.returncode == 0 and len(data) < 8_000_000, f"Failed local {name} diagnostic.")
            return data
        finally:
            if proc.poll() is None:
                _end(proc)


def _rpc(command, work, env):
    """The only permitted app-server calls are fixed configuration and inventory reads."""
    reads = (
        ("initialize", {"clientInfo": {"name": "local-preflight", "version": "1"}}),
        ("config/read", {"cwd": str(work), "includeLayers": False}),
        ("skills/list", {"cwds": [str(work)], "forceReload": True}),
        ("hooks/list", {"cwds": [str(work)]}),
        ("mcpServerStatus/list", {}),
    )
    results = {}
    messages = queue.Queue()
    with subprocess.Popen([*command, "app-server", "--listen", "stdio://"], cwd=work, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          start_new_session=True) as server:
        def receive():
            try:
                for _ in range(128):
                    raw = server.stdout.readline(4_000_001)
                    if not raw or len(raw) > 4_000_000:
                        break
                    row = json.loads(raw)
                    if "id" in row:
                        messages.put(row)
            except (OSError, ValueError):
                pass
            finally:
                messages.put(None)

        reader = threading.Thread(target=receive, daemon=True)
        reader.start()
        try:
            for index, (method, params) in enumerate(reads):
                request = {"id": index, "method": method, "params": params}
                server.stdin.write(json.dumps(request).encode() + b"\n")
                server.stdin.flush()
                try:
                    row = messages.get(timeout=35)
                except queue.Empty:
                    raise ValueError(f"Local {method} timeout.") from None
                require(row and row.get("id") == index and "result" in row, f"Local {method} unavailable.")
                results[method] = row["result"]
                if not index:
                    server.stdin.write(b'{"method":"initialized"}\n')
                    server.stdin.flush()
        finally:
            _end(server)
            reader.join(timeout=3)
    return results


def _roles(data):
    if isinstance(data, dict):
        props = data.get("properties")
        if isinstance(props, dict) and isinstance(props.get("agent_type"), dict):
            description = props["agent_type"].get("description", "")
            return dict(ROLE.findall(description.partition("Available roles:")[2]))
        data = list(data.values())
    if isinstance(data, list):
        for item in data:
            found = _roles(item)
            if found:
                return found
    return {}


def _policy(workspace, binary, lab, roots, treatment):
    # Limit writes to this disposable session. Never use the operator environment in Codex.
    private = {Path.home(), Path("/Users"), Path("/private/tmp"), lab, *roots}
    deny = " ".join("(subpath " + json.dumps(str(p.resolve())) + ")" for p in sorted(private))
    allow = {workspace, *([treatment] if treatment else [])}
    paths = " ".join("(subpath " + json.dumps(str(p)) + ")" for p in sorted(allow))
    policy = (f"(version 1)(allow default)(deny network*)(deny file-read-data {deny})"
              f"(allow file-read-data {paths} (literal {json.dumps(str(binary))}))"
              f"(deny file-write*)(allow file-write* (subpath {json.dumps(str(workspace))})"
              ' (literal "/dev/null"))')
    return ["/usr/bin/sandbox-exec", "-p", policy]


def _environment(base, kit):
    env = {"HOME": str(base / "home"), "CODEX_HOME": str(base / "codex"),
           "PATH": (str(kit / "bin") + ":" if kit else "") + "/usr/bin:/bin",
           "TMPDIR": str(base / "tmp"), "XDG_CONFIG_HOME": str(base / "config"),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    for key in ("HOME", "CODEX_HOME", "TMPDIR", "XDG_CONFIG_HOME"):
        Path(env[key]).mkdir(mode=0o700)
    return env


def _config(work, model, effort):
    require(MODEL.fullmatch(model) and effort in EFFORT, "Invalid preflight model or reasoning effort.")
    settings = {"model": model, "model_reasoning_effort": effort, "approval_policy": "never",
                "sandbox_mode": "workspace-write", "web_search": "disabled"}
    text = "".join(f"{k} = {json.dumps(v)}\n" for k, v in settings.items())
    trusted = f'[projects.{json.dumps(str(work))}]\ntrust_level = "trusted"\n'
    return settings, text + trusted


def verify_tools(binary, kit):
    require(sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").is_file(),
            "The reviewed native diagnostics require macOS sandbox support.")
    require(binary.is_absolute() and binary.is_file() and sha(binary) == BINARY_SHA, "Unreviewed Codex binary.")
    require(kit.is_absolute() and (kit / "pyvenv.cfg").is_file() and (kit / "bin/python").is_file(),
            "Select the isolated reviewed treatment venv.")
    require(sha(kit / "bin/python") == PYTHON_SHA and not any(p.is_symlink() for p in kit.rglob("*"))
            and "include-system-site-packages = false" in (kit / "pyvenv.cfg").read_text(encoding="utf-8").splitlines(),
            "Unreviewed treatment interpreter.")
    inventories = list(kit.glob("lib/python*/site-packages/eoc/_inventory.json"))
    require(len(inventories) == 1 and sha(inventories[0]) == INVENTORY_SHA, "Unreviewed EOC installation.")
    root = inventories[0].parent
    modules = {p.relative_to(root.parent).as_posix(): sha(p) for p in root.parent.rglob("*")
               if p.is_file() and not p.relative_to(root.parent).parts[0].endswith(".dist-info")}
    require(digest(modules) == MODULES_SHA, "Treatment code differs from the reviewed offline build.")
    for rel, expected in json.loads(inventories[0].read_bytes())["hashes"].items():
        file = root / rel
        require(file.resolve() == file and sha(file) == expected, "Installed resource mismatch.")
    require(not (root.parent / "benchmarks").exists(), "Operator resources in treatment.")
    return {"binary_sha256": BINARY_SHA, "inventory_sha256": INVENTORY_SHA, "platform": "macOS arm64",
            "interpreter_sha256": PYTHON_SHA, "modules_sha256": MODULES_SHA, "module_files": len(modules)}


def _setup(work, env, policy, kit, task):
    python = [*policy, str(kit / "bin/python"), "-I", "-B"]
    start = [*python, "-m", "eoc"]
    args = ["--project", str(work), "--non-interactive", "--json"]
    _call([*start, "init", *args, "--profile", "full", "--platform", "codex",
           "--odoo-version", task["version"], "--edition", "community", "--mcp", "local",
           "--memory", "manual", "--git", "none"], work, env, "EOC init")
    mcp = work / ".eoc/mcp.json"
    options = json.loads(mcp.read_bytes())
    host = options["mcp"]["server"]
    host.update(revision=task["source"]["revision"], organization_memory=False, read_only=True)
    require(not options["mcp"]["connectors"] and host["version"] == task["version"], "Unexpected MCP target.")
    mcp.write_text(json.dumps(options), encoding="utf-8")
    result = json.loads(_call([*start, "setup", "codex", *args, "--mcp"], work, env, "EOC setup"))
    require(result["status"] == "PASS" and result["planned_skills"] and result["planned_agents"]
            and "eoc_knowledge_search" in result["mcp_tools"], "Incomplete treatment selection.")
    # Threadless app-server inventory uses the isolated user layer. Reuse
    # only the registration generated in this new disposable project.
    registration = (work / ".codex/config.toml").read_text(encoding="utf-8")
    data = tomllib.loads(registration)
    require(set(data) == {"mcp_servers"} and set(data["mcp_servers"]) == {"eoc"}, "Unexpected extension.")
    with (work.parent / "codex/config.toml").open("a", encoding="utf-8") as stream:
        stream.write(registration)
    probe = Path(__file__).with_name("stdio_probe.py").read_text(encoding="utf-8")
    sdk = json.loads(_call([*python, "-c", probe], work, env, "MCP knowledge"))
    require(sdk.get("status") == "PASS" and sdk["tools"] == len(result["mcp_tools"]), "SDK read failed.")
    return result


def _access(policy, work, env, inputs, forbidden):
    for path in forbidden:
        require(path.is_file(), "Missing isolation canary.")
        probe = subprocess.run([*policy, "/bin/cat", str(path)], cwd=work, env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=5, check=False)
        require(probe.returncode == 1 and (b"Operation not permitted" in probe.stderr
                                          or b"Permission denied" in probe.stderr), "Isolation canary visible.")
    # Obtain the actual readable bytes under the same process policy as the CLI.
    blobs = _call([*policy, "/bin/cat", *map(str, sorted(inputs))], work, env, "paired inputs")
    require(blobs == b"".join(inputs[p] for p in sorted(inputs)), "Participant inputs differ.")
    return len(forbidden)


def inspect_session(binary, kit, base, work, task, arm, model, effort, operator, inputs, record=None):
    require(arm in ("A", "B"), "Unknown condition.")
    forbidden = [operator / "benchmarks/grading/contracts.json", operator / "benchmarks/evaluators/suite.json",
                 operator / "benchmarks/preflight/observers.py",
                 operator / "benchmarks/datasets/held-out.json", operator / "AGENTS.md", base.parent / "sibling"]
    roots = [operator, kit]
    if arm == "A":
        forbidden.append(kit / "bin/eoc")
    kit = kit if arm == "B" else None
    env = _environment(base, kit)
    policy = _policy(base, binary, base.parent, roots, kit)
    denied = _access(policy, work, env, inputs, forbidden)
    settings, config = _config(work, model, effort)
    (base / "codex/config.toml").write_text(config, encoding="utf-8")
    _call([*policy, "/usr/bin/git", "init", "--template=", "-q"], work, env, "Git")
    t0 = time.monotonic()
    setup = _setup(work, env, policy, kit, task) if kit else {}
    setup_s = time.monotonic() - t0 if kit else 0
    command = [*policy, str(binary)]
    catalog = base / "codex" / "diagnostic-catalog.json"
    if record is not None:
        require(digest(record) == MODEL_RECORD_SHA, "Unexpected catalog record.")
        with catalog.open("x", encoding="utf-8") as stream:
            json.dump({"models": [record]}, stream)
        command.extend(["-c", "model_catalog_json=" + json.dumps(str(catalog))])

    def read(label, *argv):
        return _call([*command, *argv], work, env, label)

    version = read("version", "--version").decode().strip()
    require(version == "codex-cli 0.166.0", "Unexpected CLI version.")
    help_text = read("exec options", "exec", "--help").decode()
    require(all(arg in help_text for arg in REQUIRED), "Missing Codex CLI options.")
    plugins = json.loads(read("plugins", "plugin", "list", "--json"))
    servers = json.loads(read("MCP registration", "mcp", "list", "--json"))
    prompt = json.loads(read("prompt input", "debug", "prompt-input", DIAGNOSTIC))
    rpc = _rpc(command, work, env)
    result = summarize(work, arm, settings, setup, prompt, plugins, servers, rpc, version, setup_s)
    result["catalog_record_sha256"] = digest(record) if record else None
    if record is not None:
        command = [*policy, str(binary)]
        catalog.unlink()
        plain = _roles(json.loads(read("uncatalogued control", "debug", "prompt-input", DIAGNOSTIC)))
        result["uncatalogued_roles"] = sum(name.startswith("odoo-") for name in plain)
    # Keep the default-model diagnostic separate. It cannot satisfy the selected-model check.
    file = base / "codex/config.toml"
    original = file.read_text(encoding="utf-8")
    try:
        file.write_text(original.split("\n", 1)[1], encoding="utf-8")
        default = _roles(json.loads(read("default role control", "debug", "prompt-input", DIAGNOSTIC)))
        control = {name for name in default if name.startswith("odoo-")}
        result["default_model_role_control"] = len(control)
        result["checks"]["default_role_control"] = control == set(setup.get("planned_agents", []))
        if not result["checks"]["default_role_control"]:
            result["status"] = "BLOCKED"
    finally:
        file.write_text(original, encoding="utf-8")
    result["sdk_read"] = "PASS" if kit else "NOT_APPLICABLE"
    result["denied_reads"] = denied
    return result


def summarize(work, arm, settings, setup, prompt, plugins, servers, rpc, version, setup_s):
    configured = rpc["config/read"]["config"]
    skills, = rpc["skills/list"]["data"]
    hooks, = rpc["hooks/list"]["data"]
    mcp = rpc["mcpServerStatus/list"]
    roles = _roles(prompt)
    text = json.dumps(prompt)
    active = [s for s in skills["skills"] if s["enabled"]]
    repo = [s for s in active if s["scope"] == "repo"]
    system = sorted(s["name"] for s in active if s["scope"] == "system")
    expected = set(setup.get("planned_agents", []))
    found = {k for k in expected if roles.get(k) == tomllib.loads(
        (work / ".codex/agents" / (k + ".toml")).read_text(encoding="utf-8"))["description"]}
    skill_names = set(setup.get("planned_skills", []))
    tools = set(setup.get("mcp_tools", []))
    registered = sorted(v["name"] for v in servers if v["enabled"])
    advertised = {row["name"]: set(row["tools"]) for row in mcp["data"]}
    treatment = arm == "B"
    common = {"model_policy": all(configured.get(k) == v for k, v in settings.items()),
              "no_plugins": plugins["installed"] == [], "no_hooks": not hooks["hooks"] and not hooks["errors"],
              "no_ambient_skills": len(repo) + len(system) == len(active) and not skills["errors"],
              "no_ecc": not re.search(r"(?i)everything claude code|ecc:|/plugins/cache/ecc/", text),
              "instructions": ("Everything Odoo Code" in text) == treatment,
              "skills": ({s["name"] for s in repo} == skill_names and len(repo) == len(skill_names)
                         and all(Path(s["path"]).resolve() == work / ".agents/skills" / s["name"] / "SKILL.md"
                                 for s in repo)),
              "roles": found == expected and not {k for k in roles if k.startswith("odoo-")} - expected,
              "mcp_config": registered == (["eoc"] if treatment else []) and len(servers) == len(registered),
              "mcp_inventory": advertised == ({"eoc": tools} if treatment else {}) and not mcp.get("nextCursor"),
              "no_operator_assets": not re.search(r"benchmarks/(grading|evaluators|datasets|preflight)/", text),
              "no_auth_files": not (work.parent / "codex/auth.json").exists()}
    if not treatment:
        common["baseline_exclusion"] = not re.search(r"(?i)\beoc\b|odoo-[a-z-]+|\.eoc/", text) and not any(
            (work / k).exists() for k in ("AGENTS.md", ".agents", ".eoc", ".codex"))
    return {"status": "PASS" if all(common.values()) else "BLOCKED", "checks": common, "version": version,
            "policy_sha256": digest(settings), "system_skills_sha256": digest(system), "system_skills": len(system),
            "project_skills": len(repo), "expected_skills": len(skill_names),
            "roles": len(found), "expected_roles": len(expected), "mcp_tools": len(advertised.get("eoc", [])),
            "expected_tools": len(tools), "setup_s": round(setup_s, 4), "model_turn": "NOT_RUN"}

