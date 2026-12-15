"""Load and validate the local EOC rule catalog."""

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from urllib.parse import urlsplit

REGISTRY = "rules/registry.yaml"
LAYERS = ("safety", "organization", "project", "version", "odoo", "general")
SEVERITIES = ("critical", "high", "medium", "low", "informational")
EDITIONS = ("community", "enterprise")
EVIDENCE = ("VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED", "DEPRECATED", "NOT_APPLICABLE")
AUTHORITIES = ("official_odoo", "odoo_behavior", "oca", "eoc", "organization")
MANDATORY = {"MUST", "MUST_NOT"}
POSITIVE = {"MUST", "SHOULD"}
NEGATIVE = {"MUST_NOT", "SHOULD_NOT"}
VERSION = re.compile(r"[1-9]\d*\.(?:0|[1-9]\d*)", re.ASCII)
RULE_ID = re.compile(r"EOC-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]{3,}", re.ASCII)
NAME = re.compile(r"[a-z][a-z0-9_-]*", re.ASCII)
EXTENSION = re.compile(r"\.[a-zA-Z0-9][a-zA-Z0-9_-]*", re.ASCII)
REVISION = re.compile(r"(?:[a-fA-F0-9]{7,64}|sha256:[a-fA-F0-9]{64})", re.ASCII)
REQUIRED = {
    "id", "title", "category", "severity", "enforcement", "versions", "editions",
    "verification", "status", "authority", "evidence", "layer", "global", "sources", "related",
}
OPTIONAL = {"paths", "extensions", "conflicts", "conflict_key"}
SECTIONS = {
    "Purpose", "Applicability", "Requirement", "Rationale", "Compliant example",
    "Non-compliant example", "Exceptions", "Verification procedure", "Related rules",
    "Source references", "Version applicability",
}
ENUMS = {
    "severity": SEVERITIES,
    "enforcement": MANDATORY | POSITIVE | NEGATIVE | {"MAY"},
    "verification": ("static", "runtime", "manual", "source", "hybrid"),
    "status": ("active", "deprecated"),
    "authority": AUTHORITIES,
    "evidence": EVIDENCE,
    "layer": LAYERS,
}


class CatalogError(ValueError):
    """One or more deterministic catalog validation errors."""

    def __init__(self, issues: list[str]):
        self.issues = sorted(set(issues))
        super().__init__("\n".join(self.issues))


@dataclass(frozen=True)
class Rule:
    path: str
    metadata: dict
    body: str

    @property
    def id(self) -> str:
        return self.metadata["id"]

    @property
    def active(self) -> bool:
        return self.metadata["status"] == "active"

    @property
    def protected(self) -> bool:
        return self.metadata["enforcement"] in MANDATORY and (
            self.metadata["global"] or self.metadata["layer"] == "safety"
        )

    @property
    def order(self) -> tuple[int, str]:
        return LAYERS.index(self.metadata["layer"]), self.id

    def applies(self, version: str | None, edition: str | None) -> bool:
        return covers(self.metadata["versions"], version) and (
            edition is None or edition in self.metadata["editions"]
        )

    def record(self, *, body: bool = False) -> dict:
        result = {"path": self.path, **self.metadata}
        if body:
            result["body"] = self.body
        return result


@dataclass(frozen=True)
class Catalog:
    categories: tuple[str, ...]
    tasks: dict[str, list[str]]
    rules: tuple[Rule, ...]
    exceptions: tuple[dict, ...]

    def summary(self) -> dict:
        result = {"total": len(self.rules)}
        groups = (
            ("category", self.categories),
            ("evidence", EVIDENCE),
            ("authority", AUTHORITIES),
            ("status", ("active", "deprecated")),
        )
        for field, labels in groups:
            counts = Counter(rule.metadata[field] for rule in self.rules)
            result[f"by_{field}"] = {label: counts[label] for label in labels}
        return result


def nonempty(value) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def valid_path(value, *, glob: bool = False) -> bool:
    if not nonempty(value) or re.search(r"[:\\\x00-\x1f\x7f]", value):
        return False
    if any(part in {"", ".", ".."} for part in value.split("/")):
        return False
    if glob:
        return all("**" not in part or part == "**" for part in value.split("/"))
    return re.search(r"[*?\[\]]", value) is None


def valid_series(value) -> bool:
    return isinstance(value, str) and VERSION.fullmatch(value) is not None


def string_list(value, *, empty: bool = False) -> bool:
    return (
        isinstance(value, list) and (empty or bool(value))
        and all(nonempty(item) for item in value) and len(set(value)) == len(value)
    )


def valid_versions(value) -> bool:
    return string_list(value) and (value == ["*"] or all(map(valid_series, value)))


def valid_editions(value) -> bool:
    return string_list(value) and set(value) <= set(EDITIONS)


def covers(versions: list[str], version: str | None) -> bool:
    return version is None or "*" in versions or version in versions


def overlap(left: list[str], right: list[str]) -> set[str]:
    if "*" in left:
        return set(right)
    if "*" in right:
        return set(left)
    return set(left) & set(right)


def json_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def invalid_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant {value}")


def read_json(text: str):
    return json.loads(text, object_pairs_hook=json_object, parse_constant=invalid_constant)


def safe_path(root: Path, name: str) -> Path:
    if not valid_path(name):
        raise ValueError("expected a repository-relative path")
    path = root / name
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError, ValueError) as error:
        raise ValueError("cannot resolve catalog path") from error
    if resolved != path or not resolved.is_relative_to(root):
        raise ValueError("catalog paths must remain inside the repository without symlinks")
    return path


def read_catalog_text(root: Path, name: str) -> str:
    path = safe_path(root, name)
    if not path.is_file():
        raise ValueError("missing file")
    return path.read_text(encoding="utf-8")


def check_keys(value, required: set[str], optional: set[str], where: str, issues: list[str]) -> bool:
    if not isinstance(value, dict):
        issues.append(f"{where}: expected an object")
        return False
    for field in sorted(required - value.keys()):
        issues.append(f"{where}: missing field {field}")
    for field in sorted(value.keys() - required - optional):
        issues.append(f"{where}: unknown field {field!r}")
    return required <= value.keys()


def section_issues(body: str, name: str, issues: list[str]) -> None:
    seen = set()
    with_content = set()
    section = None
    fence = ""
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    for line in body.splitlines():
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
            elif section and line.strip():
                with_content.add(section)
            continue
        if match:
            fence = match[1]
            continue
        heading = re.fullmatch(r" {0,3}##\s+(.+?)\s*#*\s*", line)
        if not heading:
            if section and line.strip() and not line.lstrip().startswith("#"):
                with_content.add(section)
            continue
        section = heading[1] if heading[1] in SECTIONS else None
        if section:
            if section in seen:
                issues.append(f"{name}: duplicate section {section!r}")
            seen.add(section)
    for heading in sorted(SECTIONS - seen):
        issues.append(f"{name}: missing H2 section {heading!r}")
    for heading in sorted(seen - with_content):
        issues.append(f"{name}: empty H2 section {heading!r}")


def valid_url(value) -> bool:
    if not nonempty(value) or re.search(r"[\s\x00-\x1f\x7f]", value):
        return False
    try:
        url = urlsplit(value)
        return (
            url.scheme in {"https", "http"} and bool(url.hostname)
            and url.username is None and url.password is None
        )
    except ValueError:
        return False


def check_sources(metadata: dict, name: str, issues: list[str]) -> None:
    sources = metadata["sources"]
    if not isinstance(sources, list):
        issues.append(f"{name}: sources must be a list")
        return
    exact_sources = set()
    pinned_sources = set()
    for index, source in enumerate(sources):
        where = f"{name}: sources[{index}]"
        if not check_keys(source, {"url"}, {"kind", "version", "revision", "path", "symbol"}, where, issues):
            continue
        if not valid_url(source["url"]):
            issues.append(f"{where}: expected an HTTP(S) source URL without credentials")
        version = source.get("version")
        if "version" in source:
            if valid_series(version):
                exact_sources.add(version)
            else:
                issues.append(f"{where}: invalid source version")
        if "revision" in source and (
            not nonempty(source["revision"]) or not REVISION.fullmatch(source["revision"])
        ):
            issues.append(f"{where}: revision must be a Git hash or SHA-256 digest")
        if "path" in source and not valid_path(source["path"]):
            issues.append(f"{where}: expected a source-relative path")
        for key in {"kind", "symbol"} & source.keys():
            if not nonempty(source[key]):
                issues.append(f"{where}: {key} must be a nonempty string")
        if valid_series(version) and nonempty(source.get("revision")) and valid_path(source.get("path")):
            pinned_sources.add(version)

    evidence = metadata["evidence"]
    if evidence in ("VERIFIED", "PARTIALLY_VERIFIED") and not sources:
        issues.append(f"{name}: {evidence} evidence requires a source")
    versions = metadata["versions"]
    if evidence != "VERIFIED" or not valid_versions(versions) or versions == ["*"]:
        return
    authority = metadata["authority"]
    if authority == "official_odoo" and not set(versions) <= exact_sources:
        issues.append(f"{name}: verified official Odoo guidance requires sources for every declared series")
    if authority == "odoo_behavior" and not set(versions) <= pinned_sources:
        issues.append(f"{name}: verified Odoo behavior requires a source version, revision and path for every declared series")


def check_rule(metadata, body: str, name: str, categories: set[str], issues: list[str]) -> None:
    if not check_keys(metadata, REQUIRED, OPTIONAL, name, issues):
        return
    if not nonempty(metadata["id"]) or not RULE_ID.fullmatch(metadata["id"]):
        issues.append(f"{name}: invalid rule ID")
    if not nonempty(metadata["title"]):
        issues.append(f"{name}: title must be a nonempty string")
    if not nonempty(metadata["category"]) or metadata["category"] not in categories:
        issues.append(f"{name}: invalid category")
    for key, choices in ENUMS.items():
        if not isinstance(metadata[key], str) or metadata[key] not in choices:
            issues.append(f"{name}: invalid {key}")
    if not valid_versions(metadata["versions"]):
        issues.append(f"{name}: versions must be exact major.minor series or ['*']")
    if not valid_editions(metadata["editions"]):
        issues.append(f"{name}: invalid editions")
    if not isinstance(metadata["global"], bool):
        issues.append(f"{name}: global must be a boolean")
    elif metadata["global"] and metadata["enforcement"] not in ("MUST", "MUST_NOT"):
        issues.append(f"{name}: global rules must use MUST or MUST_NOT enforcement")
    for field in ("related", "conflicts"):
        if field in metadata and (
            not string_list(metadata[field], empty=True)
            or not all(RULE_ID.fullmatch(item) for item in metadata[field])
        ):
            issues.append(f"{name}: invalid {field} rule IDs")
    if "paths" in metadata and (
        not string_list(metadata["paths"]) or not all(valid_path(path, glob=True) for path in metadata["paths"])
    ):
        issues.append(f"{name}: invalid repository-relative glob paths")
    if "extensions" in metadata and (
        not string_list(metadata["extensions"])
        or not all(EXTENSION.fullmatch(ext) for ext in metadata["extensions"])
    ):
        issues.append(f"{name}: invalid extensions")
    if "conflict_key" in metadata and not nonempty(metadata["conflict_key"]):
        issues.append(f"{name}: conflict_key must be a nonempty string")
    check_sources(metadata, name, issues)
    section_issues(body, name, issues)


def load_rule(root: Path, name: str, categories: set[str], issues: list[str]) -> Rule | None:
    start = len(issues)
    try:
        text = read_catalog_text(root, name)
        lines = text.splitlines(keepends=True)
        if not lines or lines[0].strip() != "---":
            raise ValueError("expected opening --- front matter delimiter")
        end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
        if end is None:
            raise ValueError("expected closing --- front matter delimiter")
        metadata = read_json("".join(lines[1:end]))
        body = "".join(lines[end + 1:]).strip()
    except (OSError, ValueError, RecursionError) as error:
        issues.append(f"{name}: {error}")
        return None
    check_rule(metadata, body, name, categories, issues)
    if len(issues) == start:
        return Rule(name, metadata, body)
    return None


def check_inventory(root: Path, files: list[str], issues: list[str]) -> None:
    directory = safe_path(root, "rules")
    if not directory.is_dir():
        issues.append("rules: missing rule directory")
        return
    registered = set(files)

    def directory_error(error: OSError) -> None:
        issues.append(f"rules: unable to inspect inventory ({error.strerror})")

    for parent, folders, names in os.walk(directory, onerror=directory_error):
        for name in folders:
            folder = Path(parent) / name
            if folder.is_symlink():
                issues.append(f"{folder.relative_to(root).as_posix()}: rule directory may not be a symlink")
        for name in names:
            if name.lower() != "readme.md" and name.endswith(".md"):
                file = (Path(parent) / name).relative_to(root).as_posix()
                if file not in registered:
                    issues.append(f"{file}: missing from rule registry inventory")


def read_registry(root: Path) -> tuple[list[str], dict[str, list[str]], list[str], list[dict]]:
    try:
        registry = read_json(read_catalog_text(root, REGISTRY))
    except (OSError, ValueError, RecursionError) as error:
        raise CatalogError([f"{REGISTRY}: {error}"]) from error
    issues: list[str] = []
    if not check_keys(registry, {"schema_version", "categories", "tasks", "rules", "exceptions"}, set(), REGISTRY, issues):
        raise CatalogError(issues)
    if type(registry["schema_version"]) is not int or registry["schema_version"] != 1:
        issues.append(f"{REGISTRY}: schema_version must be 1")
    categories = registry["categories"]
    if not string_list(categories) or not all(NAME.fullmatch(category) for category in categories):
        issues.append(f"{REGISTRY}: categories must be unique names")
        categories = []
    tasks = registry["tasks"]
    if not isinstance(tasks, dict) or not tasks:
        issues.append(f"{REGISTRY}: tasks must map names to category lists")
    else:
        for name, profile in tasks.items():
            if not NAME.fullmatch(name) or not string_list(profile) or not set(profile) <= set(categories):
                issues.append(f"{REGISTRY}: invalid task profile {name!r}")
    files = registry["rules"]
    if not string_list(files):
        issues.append(f"{REGISTRY}: rules must be a nonempty list of unique rule file paths")
    else:
        for name in files:
            if not valid_path(name) or not name.startswith("rules/") or not name.endswith(".md"):
                issues.append(f"{REGISTRY}: invalid rule file path {name!r}")
    exceptions = registry["exceptions"]
    if not isinstance(exceptions, list):
        issues.append(f"{REGISTRY}: exceptions must be a list")
    if issues:
        raise CatalogError(issues)
    return categories, tasks, files, exceptions


def rule_pair(left: str, right: str) -> tuple[str, str]:
    first, second = sorted((left, right))
    return first, second


def conflicting(left: Rule, right: Rule) -> bool:
    first, second = left.metadata, right.metadata
    if right.id in first.get("conflicts", []) or left.id in second.get("conflicts", []):
        return True
    if not first.get("conflict_key") or first["conflict_key"] != second.get("conflict_key"):
        return False
    one, other = first["enforcement"], second["enforcement"]
    return (one in POSITIVE and other in NEGATIVE) or (one in NEGATIVE and other in POSITIVE)


def check_conflicts(rules: dict[str, Rule], exceptions: list[dict], issues: list[str]) -> None:
    pairs = {}
    for left, right in combinations(rules.values(), 2):
        if not (left.active and right.active and conflicting(left, right)):
            continue
        versions = overlap(left.metadata["versions"], right.metadata["versions"])
        editions = set(left.metadata["editions"]) & set(right.metadata["editions"])
        if versions and editions:
            pairs[rule_pair(left.id, right.id)] = (versions, editions)

    resolutions = {}
    for index, exception in enumerate(exceptions):
        where = f"{REGISTRY}: exceptions[{index}]"
        fields = {"prefer", "waive", "versions", "editions", "rationale", "approved_by"}
        if not check_keys(exception, fields, set(), where, issues):
            continue
        prefer, waive = exception["prefer"], exception["waive"]
        if not nonempty(prefer) or not nonempty(waive) or prefer not in rules or waive not in rules:
            issues.append(f"{where}: preferred and waived rule IDs must both exist")
            continue
        pair = rule_pair(prefer, waive)
        if pair not in pairs:
            issues.append(f"{where}: {prefer} and {waive} do not have an active overlapping conflict")
            continue
        if rules[waive].protected:
            issues.append(f"{where}: cannot waive protected mandatory rule {waive}")
            continue
        versions, editions = exception["versions"], exception["editions"]
        if not valid_versions(versions) or not valid_editions(editions):
            issues.append(f"{where}: invalid exception versions or editions")
            continue
        if not nonempty(exception["rationale"]) or not nonempty(exception["approved_by"]):
            issues.append(f"{where}: rationale and approved_by must be nonempty strings")
            continue
        overlap_versions, overlap_editions = pairs[pair]
        if ("*" not in overlap_versions and not set(versions) <= overlap_versions) or not set(editions) <= overlap_editions:
            issues.append(f"{where}: exception scope extends beyond the conflict")
            continue
        siblings = resolutions.setdefault(pair, [])
        if any(overlap(versions, sibling["versions"]) and set(editions) & set(sibling["editions"]) for sibling in siblings):
            issues.append(f"{where}: conflicting or duplicate exception scopes for {prefer} and {waive}")
            continue
        siblings.append(exception)

    for pair, (versions, editions) in pairs.items():
        for version in sorted(versions):
            for edition in sorted(editions):
                if not any(
                    covers(scope["versions"], version) and edition in scope["editions"]
                    for scope in resolutions.get(pair, [])
                ):
                    left, right = pair
                    issues.append(f"unresolved conflict: {left} and {right} overlap for {version}/{edition}")

    # A resolution cannot remove a preferred rule through a circular chain.
    all_resolutions = [scope for scopes in resolutions.values() for scope in scopes]
    versions = {version for scope in all_resolutions for version in scope["versions"]} | {"*"}
    for version in sorted(versions):
        for edition in EDITIONS:
            graph = {}
            for scope in all_resolutions:
                if covers(scope["versions"], version) and edition in scope["editions"]:
                    graph.setdefault(scope["waive"], set()).add(scope["prefer"])
            pending = set(graph) | {winner for targets in graph.values() for winner in targets}
            while pending:
                winners = {node for node in pending if not graph.get(node, set()) & pending}
                if not winners:
                    issues.append(f"circular conflict exceptions for {version}/{edition}: {', '.join(sorted(pending))}")
                    break
                pending -= winners


def load_catalog(root: Path) -> Catalog:
    root = root.resolve()
    categories, tasks, files, exceptions = read_registry(root)
    issues: list[str] = []
    check_inventory(root, files, issues)
    rules = {}
    for name in sorted(files):
        rule = load_rule(root, name, set(categories), issues)
        if rule is None:
            continue
        if rule.id in rules:
            issues.append(f"{name}: duplicate rule ID {rule.id} also used by {rules[rule.id].path}")
        else:
            rules[rule.id] = rule
    for rule in rules.values():
        for field in ("related", "conflicts"):
            for reference in rule.metadata.get(field, []):
                if reference == rule.id:
                    issues.append(f"{rule.path}: self-reference in {field}: {reference}")
                elif reference not in rules:
                    issues.append(f"{rule.path}: unknown rule reference {reference} in {field}")
    check_conflicts(rules, exceptions, issues)
    if issues:
        raise CatalogError(issues)
    return Catalog(tuple(sorted(categories)), tasks, tuple(sorted(rules.values(), key=lambda rule: rule.order)), tuple(exceptions))
