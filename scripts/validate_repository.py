"""Validate the EOC Phase 0 repository without external dependencies."""

import argparse
import json
import re
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

REQUIRED_DIRECTORIES = (
    "adapters",
    "adapters/chatgpt",
    "adapters/codex",
    "agents",
    "commands",
    "configurations",
    "docs",
    "evaluations",
    "examples",
    "hooks",
    "knowledge",
    "mcp",
    "memory",
    "rules",
    "scripts",
    "skills",
    "templates",
    "tests",
    "workflows",
)
CONFIG_FILE = "eoc.yaml"
SCHEMA_FILE = "configurations/eoc.schema.json"
PYPROJECT_FILE = "pyproject.toml"
REQUIRED_FILES = (
    ".gitignore",
    "AGENTS.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "ROADMAP.md",
    "SECURITY.md",
    CONFIG_FILE,
    SCHEMA_FILE,
    PYPROJECT_FILE,
    "adapters/chatgpt/instructions.txt",
    "docs/architecture.md",
    "docs/phase-acceptance.md",
    "docs/source-discovery.md",
    "evaluations/cases.md",
    "examples/eoc-prompts.md",
    "scripts/validate_repository.py",
    "templates/handoff.md",
    "templates/ticket.md",
    "tests/test_validate_repository.py",
    *(f"{directory}/README.md" for directory in REQUIRED_DIRECTORIES),
)
SCHEMA_KEYWORDS = {
    "$schema", "title", "type", "const", "properties", "required",
    "additionalProperties", "minLength",
}
SCHEMA_TYPES = {
    "array": list,
    "boolean": bool,
    "integer": int,
    "object": dict,
    "string": str,
}
INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
CODE_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
LINK_DESTINATION = r"(<[^>]*>|(?:[^\s()]|\([^()]*\))+)"
INLINE_LINK = re.compile(r"(?<!\\)\[[^\]]*\]\(\s*" + LINK_DESTINATION)
REFERENCE_LINK = re.compile(r"^ {0,3}\[[^\]]+\]:\s*" + LINK_DESTINATION)
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
PLACEHOLDER = re.compile(r"(?:todo|tbd|placeholder|coming soon)[.!]?", re.IGNORECASE)
DOCUMENTATION_KEYS = ("architecture", "source_discovery", "phase_acceptance")


def confined_path(root: Path, path: Path) -> Path:
    """Resolve a repository path without following any file read outside it."""
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError("cannot resolve the path") from error
    if not resolved.is_relative_to(root):
        raise ValueError("path escapes the repository")
    return resolved


def read_scaffold(root: Path, issues: list[str]) -> dict[str, str]:
    for directory in REQUIRED_DIRECTORIES:
        try:
            if not confined_path(root, root / directory).is_dir():
                issues.append(f"{directory}: missing required directory")
        except ValueError as error:
            issues.append(f"{directory}: {error}")

    files = {}
    for name in REQUIRED_FILES:
        try:
            path = confined_path(root, root / name)
            if not path.is_file():
                issues.append(f"{name}: missing required file")
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError, ValueError) as error:
            message = "file must be valid UTF-8" if isinstance(error, UnicodeError) else str(error)
            issues.append(f"{name}: {message}")
            continue

        if not text.strip():
            issues.append(f"{name}: required file is empty")
            continue
        files[name] = text
        if Path(name).name == "README.md" and not has_description(text):
            issues.append(f"{name}: explain this directory's purpose in the README")
    return files


def has_description(markdown: str) -> bool:
    for line in HTML_COMMENT.sub("", markdown).splitlines():
        line = line.strip()
        if (line and not line.startswith("#") and re.search(r"[A-Za-z]", line)
                and not PLACEHOLDER.fullmatch(line)):
            return True
    return False


def json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant {value!r}")


def read_json(text: str, name: str, issues: list[str]) -> Any:
    try:
        return json.loads(
            text, object_pairs_hook=json_object, parse_constant=reject_json_constant,
        )
    except (ValueError, RecursionError) as error:
        issues.append(f"{name}: expected JSON-compatible data ({error})")
        return None


def check_schema(value: Any, schema: dict[str, Any], where: str, issues: list[str]) -> None:
    """Apply the local schema's limited set of JSON Schema keywords."""
    if not isinstance(schema, dict):
        raise TypeError(f"{where}: expected a schema object")
    unsupported = schema.keys() - SCHEMA_KEYWORDS
    if unsupported:
        raise ValueError(f"{where}: unsupported keywords {', '.join(sorted(unsupported))}")

    expected = schema.get("type")
    if not isinstance(expected, str) or expected not in SCHEMA_TYPES:
        raise ValueError(f"{where}: unsupported or missing JSON type")
    matches_type = type(value) is SCHEMA_TYPES[expected]
    if expected == "integer" and isinstance(value, float):
        matches_type = value.is_integer()
    if not matches_type:
        issues.append(f"{where}: expected {expected}")
        return
    if "const" in schema and value != schema["const"]:
        expected_value = json.dumps(schema["const"], ensure_ascii=True)
        issues.append(f"{where}: expected {expected_value}")
    if expected == "string" and len(value) < schema.get("minLength", 0):
        issues.append(f"{where}: expected a non-empty string")

    if expected == "object":
        properties = schema["properties"]
        for key in schema["required"]:
            if key not in value:
                issues.append(f"{where}.{key}: required key is missing")
        for key in value:
            if key in properties:
                check_schema(value[key], properties[key], f"{where}.{key}", issues)
            elif schema["additionalProperties"] is False:
                issues.append(f"{where}.{key}: unexpected key")


def check_config(root: Path, files: dict[str, str], issues: list[str]) -> None:
    if CONFIG_FILE not in files or SCHEMA_FILE not in files:
        return
    start = len(issues)
    config = read_json(files[CONFIG_FILE], CONFIG_FILE, issues)
    schema = read_json(files[SCHEMA_FILE], SCHEMA_FILE, issues)
    if len(issues) != start:
        return
    try:
        check_schema(config, schema, CONFIG_FILE, issues)
    except (KeyError, RecursionError, TypeError, ValueError) as error:
        issues.append(f"{SCHEMA_FILE}: invalid schema ({error})")
        return

    if len(issues) != start:
        return
    paths = config.get("paths") if isinstance(config, dict) else None
    if not isinstance(paths, dict):
        issues.append(f"{CONFIG_FILE}.paths: expected an object of documentation paths")
        return
    for key in DOCUMENTATION_KEYS:
        name = paths.get(key)
        try:
            if not isinstance(name, str) or not name.strip():
                raise ValueError("expected a non-empty documentation path")
            if Path(name).is_absolute() or re.search(r"[:\\\x00-\x1f]", name):
                raise ValueError("expected a portable repository-relative path")
            path = confined_path(root, root / name)
            if path.suffix != ".md" or not path.is_file():
                raise ValueError("expected an existing Markdown file")
        except (ValueError, OSError) as error:
            issues.append(f"{CONFIG_FILE}.paths.{key}: {error}")


def check_pyproject(text: str, issues: list[str]) -> str | None:
    try:
        project = tomllib.loads(text).get("project")
    except (ValueError, RecursionError) as error:
        issues.append(f"{PYPROJECT_FILE}: invalid TOML ({error})")
        return
    if not isinstance(project, dict):
        issues.append(f"{PYPROJECT_FILE}: missing [project] table")
        return
    expected = {
        "name": "everything-odoo-code",
        "readme": "README.md",
        "requires-python": ">=3.11",
        "dependencies": [],
    }
    for key, value in expected.items():
        if project.get(key) != value:
            issues.append(f"{PYPROJECT_FILE}.project.{key}: expected {value!r}")
    version = project.get("version")
    # The scaffold check is standalone and never imports the repository being checked.
    n = r"(?:0|[1-9][0-9]*)"
    if not isinstance(version, str) or len(version) > 64 or not re.fullmatch(rf"{n}\.{n}\.{n}(?:(?:a|b|rc){n})?", version):
        issues.append(f"{PYPROJECT_FILE}.project.version: expected a canonical EOC release")
        return None
    return version


def markdown_links(text: str) -> Iterator[tuple[int, str]]:
    """Yield line numbers and link destinations from the supported Markdown subset."""
    fence = ""
    for number, line in enumerate(
        HTML_COMMENT.sub(lambda match: "\n" * match[0].count("\n"), text).splitlines(), 1,
    ):
        opening = CODE_FENCE.match(line)
        if fence:
            if opening and opening[1].startswith(fence) and not opening[2].strip():
                fence = ""
            continue
        if opening:
            fence = opening[1]
            continue
        if line.startswith(("    ", "\t")):
            continue

        line = INLINE_CODE.sub("", line)
        for match in INLINE_LINK.finditer(line):
            yield number, match[1].removeprefix("<").removesuffix(">")
        reference = REFERENCE_LINK.match(line)
        if reference:
            yield number, reference[1].removeprefix("<").removesuffix(">")


def check_links(root: Path, files: dict[str, str], issues: list[str]) -> None:
    for name, text in files.items():
        if not name.endswith(".md"):
            continue
        for line, link in markdown_links(text):
            location = f"{name}:{line}"
            try:
                url = urlsplit(link)
                if url.scheme == "file":
                    raise ValueError("use a repository-relative file link")
                if url.scheme or url.netloc or not url.path:
                    continue
                local = unquote(url.path)
                if Path(local).is_absolute() or "\\" in local:
                    raise ValueError("use a repository-relative file link")
                target = confined_path(root, root / Path(name).parent / local)
                if not target.exists():
                    issues.append(f"{location}: missing local link destination {local!r}")
            except (ValueError, OSError) as error:
                issues.append(f"{location}: {error}")


def validate(root: Path) -> list[str]:
    root = root.resolve()
    issues: list[str] = []
    files = read_scaffold(root, issues)
    check_config(root, files, issues)
    if PYPROJECT_FILE in files:
        version = check_pyproject(files[PYPROJECT_FILE], issues)
        if version and not issues:
            config = json.loads(files[CONFIG_FILE])
            project = config.get("project")
            if not isinstance(project, dict) or project.get("version") != version:
                issues.append(f"{CONFIG_FILE}.project.version: must match {PYPROJECT_FILE}")
    check_links(root, files, issues)
    return sorted(issues)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parent.parent,
        help="repository root (defaults to this script's checkout)",
    )
    args = parser.parse_args(argv)
    try:
        issues = validate(args.root)
    except (OSError, RuntimeError, ValueError) as error:
        issues = [f"repository root: {error}"]
    if issues:
        for issue in issues:
            print(f"error: {issue}", file=sys.stderr)
        return 1
    print("EOC Phase 0 repository validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
