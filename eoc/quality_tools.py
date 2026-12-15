"""Fixed, optional adapters for already installed validation tools."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from time import monotonic

from .change_detection import _git_environment, _git_project
from .knowledge import load_knowledge
from .quality_operations import observation
from .rules import CatalogError, load_catalog
from .skills import load_skill_registry

VERSION = re.compile(r"\b\d+\.\d+(?:\.\d+)?\b")
ADAPTER_GATES = {"ruff": "QG-03", "pylint": "QG-03", "pylint-odoo": "QG-03", "git": "QG-03",
                 "eoc": "QG-03", "eslint": "QG-05"}
PYTHON = {".py"}
FRONTEND = {".js", ".mjs", ".cjs", ".jsx"}
MAX_TOOL_INPUT = 1024 * 1024


def _env(home):
    environment = {name: os.environ[name] for name in ("PATH", "SYSTEMROOT", "TMPDIR") if name in os.environ}
    environment.update(HOME=home, LC_ALL="C", PYTHONNOUSERSITE="1", NO_COLOR="1",
                       NODE_NO_WARNINGS="1", XDG_CONFIG_HOME=home, XDG_CACHE_HOME=home)
    if "PATH" in environment:
        environment["PATH"] = os.pathsep.join(path for path in environment["PATH"].split(os.pathsep)
                                             if os.path.isabs(path))
    return environment


def _tool_call(arguments, *, cwd, env, timeout, data=None):
    if timeout <= 0:
        return None
    try:
        return subprocess.run(arguments, cwd=cwd, env=env, timeout=timeout, check=False, input=data,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _report(tool, status, explanation, **evidence):
    return observation("tool", status, explanation, method=tool, evidence=[evidence])


def _version(executable, directory, env, timeout):
    run = _tool_call([executable, "--version"], cwd=directory, env=env, timeout=timeout)
    if run is None or run.returncode:
        return None
    match = VERSION.search(run.stdout[:512].decode("ascii", errors="ignore"))
    return match.group() if match else None


def _git(scope, executable, version, timeout):
    if not _git_project(scope.project) or not scope.paths:
        return [_report("git", "NOT_APPLICABLE", "No selected Git changes for diff checking.", version=version)]
    command = [executable, "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
               "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", "--check"]
    if scope.staged:
        command.append("--cached")
    elif scope.change_set is None or scope.change_set.source == "git-worktree":
        command.append("HEAD")
    if not scope.staged:
        head = _tool_call([executable, "rev-parse", "--verify", "HEAD"], cwd=scope.project,
                          env=_git_environment(), timeout=min(timeout, 3))
        if (head is None or head.returncode) and "HEAD" in command:
            command.remove("HEAD")
            command.append("--cached")
    path_batches = [scope.paths[i:i + 50] for i in range(0, len(scope.paths), 50)]
    started = monotonic()
    findings = []
    for paths in path_batches:
        run = _tool_call([*command, "--", *paths], cwd=scope.project, env=_git_environment(),
                         timeout=timeout - (monotonic() - started))
        if run is None:
            return [*findings, _report("git", "NOT_RUN", "Git diff checker could not complete.", version=version)]
        state = "PASS" if run.returncode == 0 else "FAIL" if run.returncode in {1, 2, 3} else "NOT_RUN"
        findings.append(_report("git", state, "Git diff --check executed for selected paths.",
                                version=version, exit_code=run.returncode, diagnostic_lines=len(run.stdout.splitlines())))
    return findings


def _eoc(root):
    issues = 0
    for loader in (load_catalog, load_knowledge, load_skill_registry):
        try:
            loader(root)
        except CatalogError as error:
            issues += len(error.issues)
    return [_report("eoc", "FAIL" if issues else "PASS", "Rules, knowledge and skill catalog validators executed.",
                    diagnostic_count=issues)]


def _lint_args(tool, path, directory, version):
    if tool == "ruff":
        return ["check", "--isolated", "--output-format", "concise", "--stdin-filename", path, "-"]
    if tool == "eslint":
        if int(version.split(".", 1)[0]) < 9:
            return None
        return ["--no-config-lookup", "--stdin", "--stdin-filename", path, "--format", "json", "--rule",
                "no-unreachable:error", "--rule", "no-dupe-keys:error"]
    config = Path(directory) / "eoc-pylint.ini"
    config.touch()
    arguments = [f"--rcfile={config}", "--jobs=1", "--persistent=no", "--output-format=text",
                 "--reports=no", "--score=no"]
    if tool == "pylint-odoo":
        arguments.append("--load-plugins=pylint_odoo")
    return [*arguments, "--from-stdin", path]


def execute_tool(tool, scope, root, timeout):
    """Use a fixed binary and flags and never load project executable configuration."""
    start = monotonic()
    if tool == "eoc":
        return _eoc(root)
    if tool != "git":
        extensions = FRONTEND if tool == "eslint" else PYTHON
        selected = [path for path in scope.paths if path in scope.data and PurePosixPath(path).suffix in extensions]
        if not selected:
            return [_report(tool, "NOT_APPLICABLE", "No files of the adapter's supported types were selected.")]
    command = "pylint" if tool == "pylint-odoo" else tool
    with TemporaryDirectory(prefix="eoc-quality-") as directory:
        env = _env(directory)
        executable = shutil.which(command, path=env.get("PATH", os.defpath))
        if executable is None:
            return [_report(tool, "NOT_RUN", "Optional validator is unavailable.", available=False)]
        version = _version(executable, directory, env, min(timeout, 4))
        if version is None:
            return [_report(tool, "NOT_RUN", "Installed validator version could not be determined.", available=True)]
        if tool == "git":
            return _git(scope, executable, version, timeout - (monotonic() - start))
        result = []
        for path in selected:
            remaining = timeout - (monotonic() - start)
            display_path = PurePosixPath(path).name
            arguments = _lint_args(tool, display_path, directory, version)
            if arguments is None or len(scope.data[path]) > MAX_TOOL_INPUT:
                result.append(_report(tool, "NOT_RUN", "Tool version or input size is outside adapter support.",
                                      available=True, version=version, path=path))
                continue
            run = _tool_call([executable, *arguments], cwd=directory, env=env, timeout=remaining, data=scope.data[path])
            if run is None:
                result.append(_report(tool, "NOT_RUN", "Tool could not complete within its validation budget.",
                                      available=True, version=version, path=path))
                break
            output = run.stdout.lower()
            no_plugin = tool == "pylint-odoo" and (b"bad-plugin-value" in output or b"no module named" in output)
            invalid = tool in {"ruff", "eslint"} and run.returncode != 1 or (
                tool in {"pylint", "pylint-odoo"} and (run.returncode < 0 or run.returncode & 32)
            ) or no_plugin
            state = "PASS" if not run.returncode and not no_plugin else "NOT_RUN" if invalid else "FAIL"
            report = _report(tool, state, "Installed validator invoked with isolated fixed arguments.",
                             available=not no_plugin, version=version, exit_code=run.returncode,
                             diagnostic_lines=len(run.stdout.splitlines()))
            result.append({**report, "path": path})
        return result
