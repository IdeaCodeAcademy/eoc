"""Optional project-only Git hooks. Content checks read the index or Git objects."""

import ast
import csv
import io
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

from .platform_support import BINARY, git_program, redirected
from .task_status import portable_path

HOOKS = ("pre-commit", "commit-msg", "pre-push")
OID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?\Z")
MAX_FILE = 1024 * 1024


def _git(project, *args, optional=False):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    try:
        result = subprocess.run([git_program(), *args], cwd=project, env=env, capture_output=True,
                                stdin=subprocess.DEVNULL, timeout=15, check=False)
    except subprocess.TimeoutExpired as error:
        raise ValueError("local Git operation timed out") from error
    if optional and result.returncode:
        return None
    if result.returncode:
        raise ValueError("Git could not resolve the requested local object")
    return result.stdout


def _project(project):
    project = Path(project).resolve(strict=True)
    found = _git(project, "rev-parse", "--show-toplevel")
    if Path(os.fsdecode(found).rstrip("\r\n")).resolve() != project:
        raise ValueError("select the root of the project Git checkout")
    return project


def _launcher(root, name):
    # Git for Windows runs shell hooks via sh. Keep drive letters and use forward slashes.
    args = [Path(sys.executable).as_posix(), "-B", "-c",
            "import sys; sys.path.insert(0,sys.argv.pop(1)); from eoc.git_hooks import main; sys.exit(main())",
            root.as_posix(), name]
    return ("#!/bin/sh\n# EOC managed project hook v1\nexec "
            + " ".join(map(shlex.quote, args)) + ' "$@"\n').encode()


def manage_hooks(project, catalog_root, *, install):
    """Create missing hooks or remove only exact EOC launchers."""
    project = _project(project)
    admin = project / ".git"
    directory = admin / "hooks"
    configured = _git(project, "config", "--get", "core.hooksPath", optional=True)
    if (configured is not None or redirected(admin) or not admin.is_dir() or redirected(directory)
            or (directory.exists() and not directory.is_dir())):
        raise ValueError("select a standalone checkout with the default project-local Git hooks directory")
    if install:
        directory.mkdir(exist_ok=True)
    results = {}
    for name in HOOKS:
        path = directory / name
        expected = _launcher(Path(catalog_root).resolve(), name)
        if install:
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | BINARY, 0o755)
            except FileExistsError:
                matches = not redirected(path) and path.is_file() and path.stat().st_size == len(expected)
                results[name] = "ALREADY_INSTALLED" if matches and path.read_bytes() == expected else "PRESERVED_EXISTING"
            else:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(expected)
                results[name] = "INSTALLED"
        elif redirected(path) or (path.exists() and (
                not path.is_file() or path.stat().st_size != len(expected) or path.read_bytes() != expected)):
            results[name] = "PRESERVED_EXISTING"
        elif path.exists():
            path.unlink()
            results[name] = "REMOVED"
        else:
            results[name] = "ABSENT"
    return {"status": "PARTIAL" if "PRESERVED_EXISTING" in results.values() else "PASS", "hooks": results}


def _inspect(path, raw):
    suffix = Path(path).suffix.lower()
    if suffix == ".py":
        tree = ast.parse(raw, filename=path)
        if Path(path).name == "__manifest__.py":
            value = ast.literal_eval(tree.body[0].value) if len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr) else None
            if not isinstance(value, dict):
                raise ValueError("manifest must be one literal dictionary")
    elif suffix == ".xml":
        if b"<!DOCTYPE" in raw.upper():
            raise ValueError("XML DTD is outside this validation scope")
        ElementTree.fromstring(raw)
    elif suffix == ".csv":
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        width = len(next(reader, ()))
        if not width or any(len(row) != width for row in reader if row):
            raise ValueError("CSV header or row width is invalid")


def _blobs(project, data, prefix):
    paths = sorted({os.fsdecode(raw) for raw in data.split(b"\x00") if raw})
    if len(paths) > 4096 or any(not portable_path(path) for path in paths):
        raise ValueError("the Git hook scope has too many or unsupported paths")
    failures = []
    for path in paths:
        if Path(path).suffix.lower() not in {".py", ".xml", ".csv"}:
            continue
        try:
            obj = f"{prefix}:{path}"
            if int(_git(project, "cat-file", "-s", obj)) > MAX_FILE:
                raise ValueError("validation blob exceeds 1 MiB")
            _inspect(path, _git(project, "cat-file", "blob", obj))
        except (SyntaxError, ValueError, TypeError, UnicodeError, csv.Error, ElementTree.ParseError) as error:
            failures.append(f"{path}: {type(error).__name__}: {error}")
    return failures


def validate_hook(project, name, *, message=None, references=()):
    """Verify bounded content from the Git index or the exact pushed commit."""
    project = _project(project)
    if name == "pre-commit":
        raw = _git(project, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMRT", "--")
        return _blobs(project, raw, "")
    if name == "commit-msg":
        if message is None:
            raise ValueError("Git did not supply a commit message")
        path = project / message
        if path.is_symlink() or not path.resolve().is_relative_to(project) or path.stat().st_size > MAX_FILE:
            raise ValueError("commit message is outside the local hook scope")
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
        return [] if any(line and not line.startswith("#") for line in lines) else ["commit message has no title"]
    if name != "pre-push":
        raise ValueError("unsupported Git hook")
    failures = []
    seen = set()
    for number, record in enumerate(references, 1):
        parts = record.split()
        if number > 128 or len(parts) != 4:
            raise ValueError("Git supplied an invalid pushed ref list")
        _, local, _, remote = parts
        if not OID.fullmatch(local) or not OID.fullmatch(remote):
            raise ValueError("Git supplied an invalid pushed object ID")
        if set(local) == {"0"} or (local, remote) in seen:
            continue
        seen.add((local, remote))
        head = _git(project, "rev-parse", "--verify", f"{local}^{{commit}}").decode().strip()
        if set(remote) != {"0"} and _git(project, "cat-file", "-e", f"{remote}^{{commit}}", optional=True) is not None:
            changes = _git(project, "diff", "--name-only", "-z", "--diff-filter=ACMRT", remote, head, "--")
        else:
            changes = _git(project, "ls-tree", "-rz", "--name-only", head, "--")
        failures.extend(_blobs(project, changes, head))
    return failures


def main():
    if len(sys.argv) < 2:
        return 2
    name = sys.argv[1]
    try:
        findings = validate_hook(Path.cwd(), name, message=sys.argv[2] if len(sys.argv) > 2 else None,
                                 references=sys.stdin if name == "pre-push" else ())
    except (OSError, ValueError, UnicodeError) as error:
        print(f"EOC Git hook blocked: {error}", file=sys.stderr)
        return 2
    for finding in findings:
        print(f"EOC Git hook: {finding}", file=sys.stderr)
    return int(bool(findings))
