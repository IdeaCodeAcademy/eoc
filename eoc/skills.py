"""Offline EOC skill catalog, progressive loader and selector."""

import hashlib
import json
import re
import stat
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .knowledge import load_knowledge
from .rules import (
    EDITIONS,
    CatalogError,
    check_keys,
    covers,
    load_catalog,
    nonempty,
    overlap,
    read_json,
    safe_path,
    string_list,
    valid_editions,
    valid_path,
    valid_series,
    valid_versions,
)

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TAG = re.compile(r"[a-z][a-z0-9_-]*")
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")
FINGERPRINT = re.compile(r"(?:sha256:)?[a-f0-9]{64}")
SKILL_ID = re.compile(r"[A-Z][A-Z0-9-]*-SKILL-[0-9]{3,}")
EXTENSION = re.compile(r"\.[a-z0-9][a-z0-9_-]*")
EFFECTS = {"none", "read_only", "workspace", "offline_index", "test", "approval"}
READ_EFFECTS = {"none", "read_only"}
RESOURCE_KINDS = {"reference", "example", "template", "test"}
RESOURCE_EXTENSIONS = {".md", ".txt", ".yaml", ".yml", ".json", ".xml", ".csv", ".rst"}
PROFILES = {"minimal": 0, "balanced": 3, "comprehensive": 6}
MYANMAR_TEXT = re.compile(r"[\u1000-\u109f\uaa60-\uaa7f\ua9e0-\ua9ff]")
GRAPH_LIMIT = 12
DOCUMENT_LIMIT = 128 * 1024
REQUIRED_FIELDS = {
    "id", "name", "description", "category", "versions", "editions", "triggers",
    "negative_triggers", "aliases", "tasks", "extensions", "models", "modules", "rules",
    "knowledge", "evidence", "depends_on", "optional_dependencies", "conditional_dependencies",
    "incompatible", "related", "inputs", "outputs", "capabilities", "side_effect", "verification",
    "revision", "resources", "fingerprint",
}
CONDITIONS = {"tasks", "versions", "editions", "extensions", "models", "modules", "capabilities"}
LINK_FIELDS = {
    "depends_on": "required", "optional_dependencies": "optional",
    "incompatible": "incompatible", "related": "related",
}
SECRETS = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60,}|sk-proj-[A-Za-z0-9_-]{40,})\b"
)
STOP = {"a", "an", "and", "based", "for", "from", "in", "of", "on", "or", "the", "to", "with"}


class SkillError(CatalogError):
    """One or more malformed or unsafe EOC skill declarations."""


def _match(pattern: re.Pattern, value) -> bool:
    return nonempty(value) and pattern.fullmatch(value) is not None


def _name(value) -> bool:
    return _match(SLUG, value) and len(value) <= 64


def _values(value, pattern=None, *, empty=True) -> bool:
    return string_list(value, empty=empty) and (pattern is None or all(_match(pattern, item) for item in value))


def _public_reference(value: str) -> bool:
    if not nonempty(value) or SECRETS.search(value) or any(char.isspace() for char in value):
        return False
    if value.startswith(("https://", "http://")):
        try:
            url = urlsplit(value)
            return (
                url.scheme == "https" and url.hostname is not None and "." in url.hostname
                and not url.username and not url.password and not url.query
                and not url.hostname.endswith((".local", ".internal", ".localhost"))
                and not re.search(r"(?:token|secret|password|api[_-]?key)=", url.fragment, re.IGNORECASE)
            )
        except ValueError:
            return False
    return _match(re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.:-]*"), value)


def _file(root: Path, location: str, *, text_resource=False) -> Path:
    path = safe_path(root, location)
    if not path.is_file():
        raise ValueError("missing regular file")
    if text_resource and (path.suffix not in RESOURCE_EXTENSIONS or path.stat().st_mode & stat.S_IXUSR
                          or path.stat().st_mode & (stat.S_IXGRP | stat.S_IXOTH)):
        raise ValueError("only non-executable portable text resources are supported")
    return path


def _read_text(path: Path, *, limit: int = DOCUMENT_LIMIT) -> tuple[bytes, str]:
    with path.open("rb") as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError("content exceeds the portable size limit")
    text = data.decode("utf-8")
    if "\x00" in text or SECRETS.search(text):
        raise ValueError("nonportable text or credential-like content")
    return data, text


def _read_json_file(root: Path, location: str) -> dict:
    try:
        _, text = _read_text(_file(root, location), limit=1024 * 1024)
        return read_json(text)
    except (ValueError, OSError, RecursionError) as error:
        raise SkillError([f"{location}: {error}"]) from error


def _verify_bytes(content: bytes, expected: str | None) -> None:
    if expected and hashlib.sha256(content).hexdigest() != expected.removeprefix("sha256:").lower():
        raise ValueError("content fingerprint mismatch")


def _yaml_value(value: str) -> str:
    part = value.strip()
    if part.startswith('"'):
        decoded = read_json(part)
        if not isinstance(decoded, str):
            raise ValueError("frontmatter values must be strings")
        return decoded
    if part.startswith("'"):
        if len(part) < 2 or not part.endswith("'"):
            raise ValueError("invalid quoted frontmatter scalar")
        return part[1:-1].replace("''", "'")
    return part


def _parse_body(text: str, name: str, description: str) -> str:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("expected opening portable frontmatter delimiter")
    end = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
    if end is None:
        raise ValueError("expected closing portable frontmatter delimiter")
    fields: dict[str, list[str]] = {}
    current = None
    for raw in lines[1:end]:
        if not raw.strip():
            continue
        key = re.fullmatch(r"(name|description):\s*(.*)", raw.rstrip("\n\r"))
        if key:
            current, value = key.groups()
            if current in fields:
                raise ValueError(f"duplicate frontmatter field {current}")
            fields[current] = [value]
        elif current == "description" and raw.startswith(("  ", "\t")):
            fields[current].append(raw.strip())
        else:
            raise ValueError("portable frontmatter requires only name and description")
    if set(fields) != {"name", "description"}:
        raise ValueError("portable frontmatter requires name and description")
    pieces = fields["description"]
    if pieces[0] in {">", ">-", "|", "|-"}:
        pieces = pieces[1:]
    actual_description = _yaml_value(" ".join(pieces))
    if _yaml_value(fields["name"][0]) != name or " ".join(actual_description.split()) != " ".join(description.split()):
        raise ValueError("frontmatter name or description differs from the registry")

    body = "".join(lines[end + 1:]).strip()
    if not any(line.strip() and not line.lstrip().startswith(("#", "<!--")) for line in body.splitlines()):
        raise ValueError("skill instructions must contain prose or a procedure")
    return body + "\n"


@dataclass(frozen=True)
class Skill:
    metadata: dict
    path: str
    root: Path
    trust: str = "canonical"

    @property
    def name(self) -> str:
        return self.metadata["name"]

    @property
    def id(self) -> str:
        return self.metadata["id"]

    def record(self) -> dict:
        return {**self.metadata, "path": self.path, "trust": self.trust}

    def applies(self, version: str | None, edition: str | None) -> bool:
        return covers(self.metadata["versions"], version) and (
            edition is None or edition in self.metadata["editions"]
        )


@dataclass(frozen=True)
class SkillCatalog:
    skills: dict[str, Skill]
    overrides: dict[str, str]

    def _skill(self, name: str) -> Skill:
        if name not in self.skills:
            raise ValueError(f"unknown skill: {name}")
        return self.skills[name]

    def load_body(self, name: str, *, references: bool = True) -> str:
        from .target_selection import scoped_body

        skill = self._skill(name)
        if not skill.metadata["versions"]:
            raise ValueError("Incompatible target skill.")
        try:
            data, text = _read_text(_file(skill.root, skill.path, text_resource=True))
            _verify_bytes(data, skill.metadata["fingerprint"])
            return scoped_body(skill.metadata, _parse_body(text, name, skill.metadata["description"]),
                               references=references)
        except (ValueError, OSError, RecursionError) as error:
            raise SkillError([f"{skill.path}: {error}"]) from error

    def load_resource(self, name: str, path: str) -> str:
        skill = self._skill(name)
        resource = next((item for item in skill.metadata["resources"] if item["path"] == path), None)
        if resource is None:
            raise ValueError("resource must be registered for the selected skill")
        location = f"{Path(skill.path).parent.as_posix()}/{path}"
        try:
            data, text = _read_text(_file(skill.root, location, text_resource=True))
            _verify_bytes(data, resource.get("fingerprint"))
            if not text.strip():
                raise ValueError("empty resource")
            return text
        except (ValueError, OSError) as error:
            raise SkillError([f"{location}: {error}"]) from error

    def dependencies(self, name: str) -> dict:
        skill = self._skill(name)
        return {
            "name": name,
            **{kind: list(skill.metadata[field]) for field, kind in LINK_FIELDS.items()},
            "conditional": list(skill.metadata["conditional_dependencies"]),
        }

    def graph(self, name: str | None = None, *, depth: int = GRAPH_LIMIT) -> dict:
        if type(depth) is not int or not 0 <= depth <= GRAPH_LIMIT:
            raise ValueError(f"depth must be between 0 and {GRAPH_LIMIT}")
        if name is not None:
            self._skill(name)
        full = []
        for key in self.skills:
            links = self.dependencies(key)
            for kind in LINK_FIELDS.values():
                full.extend({"from": key, "to": target, "kind": kind} for target in links[kind])
            full.extend({"from": key, "to": row["skill"], "kind": "conditional", "when": row["when"]}
                        for row in links["conditional"])
        if name is None:
            nodes = set(self.skills)
        else:
            nodes = {name}
            frontier = {name}
            for _ in range(depth):
                adjacent = {edge["to"] for edge in full if edge["from"] in frontier}
                frontier = adjacent - nodes
                if not frontier:
                    break
                nodes.update(frontier)
        return {
            "root": name, "nodes": sorted(nodes),
            "edges": sorted((edge for edge in full if {edge["from"], edge["to"]} <= nodes),
                            key=lambda edge: (edge["from"], edge["to"], edge["kind"])),
        }


def _check_metadata(row, where: str, issues: list[str], namespace: str | None) -> bool:
    start = len(issues)
    if not check_keys(row, REQUIRED_FIELDS, set(), where, issues):
        return False
    name = row["name"]
    prefix = f"{namespace.upper()}-SKILL-" if namespace else "EOC-SKILL-"
    if not _match(SKILL_ID, row["id"]) or not row["id"].startswith(prefix):
        issues.append(f"{where}: invalid skill ID for this namespace")
    if not _name(name) or (namespace is not None and not name.startswith(f"{namespace}-")):
        issues.append(f"{where}: invalid name for this namespace")
    if not nonempty(row["description"]) or len(row["description"]) > 1024:
        issues.append(f"{where}: description must be a nonempty portable scalar")
    if not _match(TAG, row["category"]):
        issues.append(f"{where}: invalid category")
    if not valid_versions(row["versions"]) or not valid_editions(row["editions"]):
        issues.append(f"{where}: invalid versions or editions")
    if not isinstance(row["side_effect"], str) or row["side_effect"] not in EFFECTS:
        issues.append(f"{where}: invalid side_effect")
    revision = row["revision"]
    if not ((type(revision) is int and revision > 0) or _match(re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*"), revision)):
        issues.append(f"{where}: invalid revision")
    if not _match(FINGERPRINT, row["fingerprint"]):
        issues.append(f"{where}: expected SHA-256 fingerprint")

    patterns = {
        "tasks": TAG, "extensions": EXTENSION, "models": IDENTIFIER, "modules": IDENTIFIER,
        "capabilities": TAG, "triggers": None, "negative_triggers": None, "inputs": None,
        "outputs": None, "verification": None, "rules": None, "knowledge": None,
        **dict.fromkeys(LINK_FIELDS, SLUG),
    }
    for key, pattern in patterns.items():
        if not _values(row[key], pattern, empty=key not in {"triggers", "inputs", "outputs", "verification"}):
            issues.append(f"{where}: invalid {key} list")
    aliases = row["aliases"]
    if not isinstance(aliases, dict) or not set(aliases) <= {"en", "my"} or not all(_values(v) for v in aliases.values()):
        issues.append(f"{where}: aliases must map en/my to string lists")
    for item in row["evidence"] if isinstance(row["evidence"], list) else [None]:
        if isinstance(item, str) and _public_reference(item):
            continue
        if (isinstance(item, dict) and set(item) == {"kind", "reference"}
                and _match(TAG, item["kind"]) and _public_reference(item["reference"])):
            continue
        issues.append(f"{where}: invalid or nonportable evidence reference")
        break

    conditional = row["conditional_dependencies"]
    if not isinstance(conditional, list):
        issues.append(f"{where}: conditional_dependencies must be a list")
    else:
        seen = set()
        for index, item in enumerate(conditional):
            label = f"{where}: conditional_dependencies[{index}]"
            if not check_keys(item, {"skill", "when"}, set(), label, issues):
                continue
            if not _name(item["skill"]):
                issues.append(f"{label}: invalid target skill name")
            when = item["when"]
            if not isinstance(when, dict) or not when or not set(when) <= CONDITIONS:
                issues.append(f"{label}: invalid condition keys")
                continue
            for field, values in when.items():
                checks = {
                    "editions": valid_editions,
                    "versions": valid_versions,
                    "extensions": lambda value: _values(value, EXTENSION, empty=False),
                }
                if not checks.get(field, lambda value: _values(value, empty=False))(values):
                    issues.append(f"{label}: invalid {field} condition")
            marker = json.dumps(item, sort_keys=True)
            if marker in seen:
                issues.append(f"{label}: duplicate condition")
            seen.add(marker)

    resources = row["resources"]
    if not isinstance(resources, list):
        issues.append(f"{where}: resources must be a list")
    else:
        seen = set()
        for index, item in enumerate(resources):
            label = f"{where}: resources[{index}]"
            if not check_keys(item, {"path", "kind"}, {"description", "fingerprint"}, label, issues):
                continue
            path, kind = item["path"], item["kind"]
            if not valid_path(path) or Path(path).suffix not in RESOURCE_EXTENSIONS or Path(path).name == "SKILL.md":
                issues.append(f"{label}: resource must use a safe skill-relative text path")
            elif path in seen:
                issues.append(f"{label}: duplicate resource path")
            else:
                seen.add(path)
            if not isinstance(kind, str) or kind not in RESOURCE_KINDS:
                issues.append(f"{label}: invalid resource kind")
            if "description" in item and not nonempty(item["description"]):
                issues.append(f"{label}: invalid resource description")
            if "fingerprint" in item and not _match(FINGERPRINT, item["fingerprint"]):
                issues.append(f"{label}: invalid resource fingerprint")
    return len(issues) == start


def _registry(root: Path, location: str, namespace: str | None, issues: list[str]) -> list[Skill]:
    data = _read_json_file(root, location)
    if not check_keys(data, {"schema_version", "skills"}, set(), location, issues):
        return []
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        issues.append(f"{location}: schema_version must be 1")
    if not isinstance(data["skills"], list) or not data["skills"]:
        issues.append(f"{location}: skills must be a nonempty array")
        return []
    result = []
    for index, row in enumerate(data["skills"]):
        where = f"{location}: skills[{index}]"
        if not _check_metadata(row, where, issues, namespace):
            continue
        directory = f"{Path(location).parent.as_posix()}/{row['name']}"
        skill_path = f"{directory}/SKILL.md"
        for name in [skill_path, *(f"{directory}/{item['path']}" for item in row["resources"])]:
            try:
                _file(root, name, text_resource=True)
            except (ValueError, OSError) as error:
                issues.append(f"{name}: {error}")
        result.append(Skill(row, skill_path, root, "canonical" if namespace is None else "untrusted_extension"))
    return result


def _extension_entries(project: Path, config: str) -> list[dict]:
    data = _read_json_file(project, config)
    issues: list[str] = []
    if not check_keys(data, {"schema_version", "registries"}, set(), config, issues):
        raise SkillError(issues)
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        issues.append(f"{config}: schema_version must be 1")
    registries = data["registries"]
    if not isinstance(registries, list):
        issues.append(f"{config}: registries must be an array")
    else:
        namespaces = set()
        paths = set()
        for index, row in enumerate(registries):
            where = f"{config}: registries[{index}]"
            if not check_keys(row, {"namespace", "scope", "path"}, {"overrides"}, where, issues):
                continue
            namespace, location = row["namespace"], row["path"]
            if not _name(namespace) or namespace == "eoc" or namespace in namespaces:
                issues.append(f"{where}: invalid or duplicate namespace")
            else:
                namespaces.add(namespace)
            if not valid_path(location) or location in paths or location == "skills/registry.yaml":
                issues.append(f"{where}: invalid or duplicate extension registry path")
            else:
                paths.add(location)
            if row["scope"] not in ("organization", "project"):
                issues.append(f"{where}: invalid extension scope")
            overrides = row.get("overrides", {})
            if not isinstance(overrides, dict) or any(not _name(key) or not _name(value) for key, value in overrides.items()):
                issues.append(f"{where}: overrides must map canonical names to extension skill names")
    if issues:
        raise SkillError(issues)
    return registries


def _optional_scope(skill: Skill, dependency: Skill, when: dict | None = None) -> bool:
    editions = set(skill.metadata["editions"]) & set(dependency.metadata["editions"])
    versions = overlap(skill.metadata["versions"], dependency.metadata["versions"])
    if when:
        editions &= set(when.get("editions", EDITIONS))
        versions = overlap(list(versions), when.get("versions", ["*"]))
    return bool(editions and versions)


def _check_links(skills: dict[str, Skill], issues: list[str]) -> None:
    graph = defaultdict(set)
    for name, skill in skills.items():
        meta = skill.metadata
        for field in LINK_FIELDS:
            for target in meta[field]:
                if target == name or target not in skills:
                    issues.append(f"{skill.path}: invalid {field} target {target!r}")
                elif field == "depends_on":
                    if not _optional_scope(skill, skills[target]):
                        issues.append(f"{skill.path}: incompatible version or edition for required dependency {target}")
                    graph[name].add(target)
                elif field == "optional_dependencies":
                    graph[name].add(target)
        for clause in meta["conditional_dependencies"]:
            target = clause["skill"]
            if target == name or target not in skills:
                issues.append(f"{skill.path}: invalid conditional dependency target {target!r}")
            else:
                if not _optional_scope(skill, skills[target], clause["when"]):
                    issues.append(f"{skill.path}: incompatible conditional dependency {target}")
                graph[name].add(target)
        for target in meta["depends_on"]:
            if target in meta["incompatible"]:
                issues.append(f"{skill.path}: required dependency {target} is also incompatible")

    pending = set(skills)
    while pending:
        leaves = {name for name in pending if not graph[name] & pending}
        if not leaves:
            issues.append("skill dependency cycle affects " + ", ".join(sorted(pending)))
            break
        pending -= leaves


def _check_external_references(root: Path, skills: dict[str, Skill], issues: list[str]) -> None:
    rule_ids = {rule.id for rule in load_catalog(root).rules}
    knowledge_ids = {document.id for document in load_knowledge(root).documents}
    for skill in skills.values():
        for field, known in (("rules", rule_ids), ("knowledge", knowledge_ids)):
            for key in skill.metadata[field]:
                if key not in known:
                    issues.append(f"{skill.path}: unknown {field} reference {key!r}")
        for entry in skill.metadata["evidence"]:
            if not isinstance(entry, dict):
                continue
            if entry["kind"] in {"rule", "knowledge"}:
                allowed = rule_ids if entry["kind"] == "rule" else knowledge_ids
                if entry["reference"] not in allowed:
                    issues.append(f"{skill.path}: unknown {entry['kind']} evidence reference")


def _check_overrides(
    registry_overrides: list[tuple[dict, set[str]]], skills: dict[str, Skill], issues: list[str],
) -> dict[str, str]:
    overrides = {}
    for mapping, scoped_names in registry_overrides:
        for base, replacement in mapping.items():
            if base in overrides or base not in skills or skills[base].trust != "canonical" or replacement not in scoped_names:
                issues.append(f"invalid or duplicate explicit skill override {base!r}")
                continue
            original, candidate = skills[base].metadata, skills[replacement].metadata
            if not set(original["rules"]) <= set(candidate["rules"]):
                issues.append(f"override of {base} must preserve its engineering rule references")
                continue
            if candidate["side_effect"] != original["side_effect"] and candidate["side_effect"] not in READ_EFFECTS:
                issues.append(f"override of {base} cannot widen its side effects")
                continue
            if not _optional_scope(skills[base], skills[replacement]):
                issues.append(f"override of {base} does not overlap the original target scope")
                continue
            overrides[base] = replacement
    return overrides


def load_skill_registry(
    root: Path, *, project: Path | None = None, extension_config: str | Path | None = None,
    validate_bodies: bool = False,
) -> SkillCatalog:
    """Load catalog metadata; open instructions and resources only when requested."""
    root = Path(root).resolve()
    issues: list[str] = []
    entries = _registry(root, "skills/registry.yaml", None, issues)
    scoped_overrides = []
    if extension_config is not None:
        if project is None:
            raise ValueError("extension configuration requires an explicitly authorized project")
        home = Path(project).resolve()
        config = Path(extension_config)
        if config.is_absolute():
            try:
                config = config.relative_to(home)
            except ValueError as error:
                raise ValueError("extension configuration must remain inside the project") from error
        for record in _extension_entries(home, config.as_posix()):
            local = _registry(home, record["path"], record["namespace"], issues)
            scoped_overrides.append((record.get("overrides", {}), {skill.name for skill in local}))
            entries.extend(local)

    skills = {}
    identifiers = {}
    for skill in entries:
        if skill.name in skills:
            issues.append(f"{skill.path}: duplicate skill name {skill.name!r}")
        elif skill.id in identifiers:
            issues.append(f"{skill.path}: duplicate skill ID {skill.id!r}")
        else:
            skills[skill.name] = skill
            identifiers[skill.id] = skill.name
    skills = dict(sorted(skills.items()))
    _check_links(skills, issues)
    overrides = _check_overrides(scoped_overrides, skills, issues)
    catalog = SkillCatalog(skills, overrides)
    if validate_bodies and not issues:
        _check_external_references(root, skills, issues)
        for name, skill in skills.items():
            try:
                catalog.load_body(name)
                for resource in skill.metadata["resources"]:
                    catalog.load_resource(name, resource["path"])
            except SkillError as error:
                issues.extend(error.issues)
    if issues:
        raise SkillError(issues)
    return catalog


@dataclass(frozen=True)
class SkillRequest:
    task: str | None = None
    query: str = ""
    version: str | None = None
    edition: str | None = None
    paths: tuple[str, ...] = ()
    extensions: tuple[str, ...] = ()
    models: tuple[str, ...] = ()
    modules: tuple[str, ...] = ()
    skills: tuple[str, ...] = ()
    evidence: tuple[str | dict, ...] = ()
    capabilities: tuple[str, ...] = ()
    changed_files: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    profile: str = "balanced"


def _extensions(request: SkillRequest) -> set[str]:
    return set(request.extensions) | {
        Path(path).suffix.lower() for path in (*request.paths, *request.changed_files) if Path(path).suffix
    }


def _validate_request(request: SkillRequest) -> None:
    if not isinstance(request.query, str) or not all(isinstance(error, str) for error in request.errors):
        raise ValueError("query and error signals must be text")
    if request.version is not None and not valid_series(request.version):
        raise ValueError("version must be an exact major.minor Odoo series")
    if request.edition is not None and request.edition not in EDITIONS:
        raise ValueError("edition must be community or enterprise")
    if request.profile not in PROFILES:
        raise ValueError("unknown skill context profile")
    if any(not valid_path(path) for path in (*request.paths, *request.changed_files)):
        raise ValueError("relevant file paths must be repository-relative")
    for label, choices, pattern in (
        ("extension", request.extensions, EXTENSION), ("model", request.models, IDENTIFIER),
        ("module", request.modules, IDENTIFIER), ("capability", request.capabilities, TAG),
    ):
        if any(not _match(pattern, value) for value in choices):
            raise ValueError(f"invalid {label} selector")


def _condition(when: dict, request: SkillRequest) -> bool:
    scopes = {
        "tasks": {request.task} - {None, ""},
        "versions": {request.version} - {None}, "editions": {request.edition} - {None},
        "extensions": _extensions(request), "models": set(request.models),
        "modules": set(request.modules), "capabilities": set(request.capabilities),
    }
    for field, expected in when.items():
        if field == "versions" and expected == ["*"]:
            continue
        if not scopes[field] & set(expected):
            return False
    return True


def _incompatible(catalog: SkillCatalog, first: str, second: str) -> bool:
    return (
        first in catalog.skills[second].metadata["incompatible"]
        or second in catalog.skills[first].metadata["incompatible"]
    )


def resolve_dependencies(catalog: SkillCatalog, names, request: SkillRequest) -> dict:
    """Resolve required and applicable conditional dependencies in stable order."""
    from .target_selection import skills_for

    _validate_request(request)
    catalog = skills_for(catalog, request.version, request.edition)
    if isinstance(names, str):
        names = [names]
    roots = tuple(dict.fromkeys(names))
    if any(name not in catalog.skills for name in roots):
        raise ValueError("unknown skill in dependency request")
    ordering, required, optional, warnings, excluded = [], set(), set(), [], []
    checked = {}

    def visit(name: str, trail: tuple[str, ...]) -> bool:
        if name in checked:
            return checked[name]
        skill = catalog.skills[name]
        if name in trail or len(trail) > GRAPH_LIMIT:
            warnings.append(f"{name}: recursive or over-depth dependency path")
            checked[name] = False
            return False
        if not skill.applies(request.version, request.edition):
            excluded.append({"name": name, "reason": "incompatible with the requested version or edition"})
            checked[name] = False
            return False

        links = catalog.dependencies(name)
        dependency_names = set(links["required"]) | {
            clause["skill"] for clause in links["conditional"] if _condition(clause["when"], request)
        }
        states = [visit(target, (*trail, name)) for target in sorted(dependency_names)]
        if not all(states):
            warnings.append(f"{name}: one or more required dependencies are unavailable for the requested scope")
            checked[name] = False
            return False
        conflicts = sorted(other for other in ordering if _incompatible(catalog, name, other))
        if conflicts:
            warnings.append(f"{name}: incompatible with {', '.join(conflicts)}")
            excluded.append({"name": name, "reason": "incompatible with a selected or required skill"})
            checked[name] = False
            return False
        checked[name] = True
        ordering.append(name)
        required.update(dependency_names)
        optional.update(target for target in links["optional"] if catalog.skills[target].applies(request.version, request.edition))
        return True

    resolved = []
    for name in roots:
        # Failed roots must not leave unrelated dependencies in a later plan.
        size, previous = len(ordering), (required.copy(), optional.copy(), checked.copy())
        if visit(name, ()):
            resolved.append(name)
        else:
            del ordering[size:]
            required, optional, checked = previous
    used = set()
    active = list(resolved)
    while active:
        name = active.pop()
        if name in used:
            continue
        used.add(name)
        links = catalog.dependencies(name)
        active.extend(links["required"])
        active.extend(item["skill"] for item in links["conditional"] if _condition(item["when"], request))
    return {
        "ordering": [name for name in ordering if name in used],
        "required_dependencies": [name for name in ordering if name in used and name in required and name not in roots],
        "optional": sorted(target for target in optional - used if not any(_incompatible(catalog, target, name) for name in used)),
        "warnings": list(dict.fromkeys(warnings)),
        "excluded": [item for item in excluded if item["name"] not in used],
        "status": "BLOCKED" if len(resolved) != len(roots) else "RESOLVED",
    }


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value.casefold()).split())


def _phrase(query: str, value: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(value)}(?!\w)", query) is not None


def _terms(value: str) -> set[str]:
    terms = set(re.findall(r"[a-z0-9]+", value)) - STOP
    return {item.removesuffix("s") if len(item) > 4 and item.endswith("s") else item for item in terms}


def _usable_evidence(request: SkillRequest) -> list[dict | str]:
    result = []
    for entry in request.evidence:
        if isinstance(entry, str) and _public_reference(entry):
            result.append(entry)
        elif isinstance(entry, dict) and entry.get("state", entry.get("freshness")) == "CURRENT":
            values = {}
            for field in ("id", "name", "model", "module", "kind"):
                if _public_reference(entry.get(field)):
                    values[field] = entry[field]
            if values:
                result.append({**values, "state": "CURRENT"})
    return result


def _rank(skill: Skill, request: SkillRequest, evidence: list[dict | str]) -> tuple[int, list[str], str | None]:
    from .target_selection import INTENTS

    metadata = skill.metadata
    query = _normalize(request.query)
    errors = _normalize(" ".join(request.errors))
    text = " ".join(value for value in (query, errors) if value)
    if skill.name in request.skills:
        return 10000, ["explicit skill name"], None
    negative = next((trigger for trigger in metadata["negative_triggers"] if _phrase(text, _normalize(trigger))), None)
    if negative:
        return 0, [], f"negative trigger: {negative}"
    if query == skill.name or _phrase(query, skill.name):
        return 1000, ["exact skill name"], None

    signals = []
    if skill.trust == "canonical":
        signals.extend((110, f"target task: {item}") for item in INTENTS.get(skill.name, ()) if _phrase(text, item))
    terms = _terms(text)
    aliases = [alias for values in metadata["aliases"].values() for alias in values]
    for family, values in (("alias", aliases), ("trigger", metadata["triggers"])):
        for value in values:
            term = _normalize(value)
            words = _terms(term)
            if text == term:
                signals.append((120 + min(len(words), 8) * 5, f"exact {family}: {value}"))
            elif _phrase(text, term):
                signals.append((72 + min(len(words), 8) * 7, f"matched {family}: {value}"))
            elif not MYANMAR_TEXT.search(term) and len(words) >= 2 and words <= terms:
                signals.append((60 + min(len(words), 8) * 6, f"matched {family} terms: {value}"))
    score, reason = max(signals, default=(0, ""))
    reasons = [reason] if reason else []
    if request.task and request.task in metadata["tasks"]:
        score += 18
        reasons.append(f"task: {request.task}")
    extensions = sorted(_extensions(request) & set(metadata["extensions"]))
    if extensions:
        score += 14
        reasons.append("file extension: " + ", ".join(extensions))
    models = set(request.models) | {
        model for model in metadata["models"] if _phrase(text, _normalize(model))
    }
    modules = set(request.modules) | {
        module for module in metadata["modules"] if _phrase(text, _normalize(module))
    }
    for key, matches in (("model", models & set(metadata["models"])), ("module", modules & set(metadata["modules"]))):
        if matches:
            score += 12
            reasons.append(f"{key}: {', '.join(sorted(matches))}")
    matching_evidence = {
        entry["id"] for entry in evidence if isinstance(entry, dict) and "id" in entry and (
            entry.get("model") in metadata["models"] or entry.get("module") in metadata["modules"]
        )
    }
    if matching_evidence:
        score += 8
        reasons.append("current indexed symbol matches source affinity")
    return score, reasons, None


def select_skills(catalog: SkillCatalog, request: SkillRequest, *, limit: int = 12) -> dict:
    """Recommend scoped metadata without reading skill instructions or resources."""
    from .target_selection import guidance_gaps, skills_for

    _validate_request(request)
    catalog = skills_for(catalog, request.version, request.edition)
    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    if request.skills:
        unknown = sorted(set(request.skills) - catalog.skills.keys())
        if unknown:
            raise ValueError(f"unknown skill: {', '.join(unknown)}")
    evidence = _usable_evidence(request)
    excluded = []
    scores = {}
    compatible = set()
    for name, skill in catalog.skills.items():
        if not skill.applies(request.version, request.edition):
            excluded.append({"name": name, "reason": "incompatible with requested version or edition"})
            continue
        score, reasons, negative = _rank(skill, request, evidence)
        if negative:
            excluded.append({"name": name, "reason": negative})
            continue
        compatible.add(name)
        if score:
            scores[name] = (score, reasons)
    for base, replacement in catalog.overrides.items():
        if base in scores and base not in request.skills and replacement in compatible:
            original_score, original_reasons = scores.pop(base)
            score, reasons = scores.get(replacement, (0, []))
            scores[replacement] = (
                max(score, original_score + 1),
                [*reasons, f"explicit project override for {base}", *original_reasons],
            )
            excluded.append({"name": base, "reason": f"explicit project override recommends {replacement}"})

    ranked = sorted(scores, key=lambda name: (-scores[name][0], name))
    explicit = list(dict.fromkeys(request.skills))
    seeds = []
    clarification = None
    warnings = []
    if request.version and not compatible:
        warnings.append(f"No applicable procedure for {request.version} in this scope. Verify sources manually.")
    if explicit:
        seeds = [name for name in explicit if name in compatible]
        if not seeds:
            clarification = "Choose a skill compatible with the requested Odoo version and edition."
    elif not ranked:
        clarification = "Which outcome is needed: source discovery, implementation, debugging, review, migration, or documentation?"
    elif len(ranked) > 1 and (scores[ranked[0]][0] == scores[ranked[1]][0] or scores[ranked[0]][0] < 50):
        choices = ", ".join(ranked[: min(limit, 3)])
        clarification = f"Which procedure fits the task: {choices}? Provide the intended result or a specific Odoo symbol."
    else:
        seeds = ranked[:1]

    resolution = resolve_dependencies(catalog, seeds, request)
    ordering = resolution["ordering"]
    primary = next((name for name in seeds if name in ordering), None)
    supporting = [name for name in seeds if name != primary and name in ordering]
    if primary and not explicit and PROFILES[request.profile] > 0:
        # Recommended support only fits when its dependencies are already selected.
        for name in ranked:
            if name in ordering or len(supporting) >= min(PROFILES[request.profile], limit - 1):
                continue
            score, _ = scores[name]
            if score < max(50, scores[primary][0] // 2):
                continue
            support = resolve_dependencies(catalog, [name], request)
            if support["status"] != "RESOLVED" or not set(support["required_dependencies"]) <= set(ordering):
                continue
            if any(_incompatible(catalog, name, other) for other in ordering):
                excluded.append({"name": name, "reason": "incompatible with a selected skill"})
                continue
            ordering.append(name)
            supporting.append(name)
    required = resolution["required_dependencies"]
    warnings.extend(resolution["warnings"])
    excluded.extend(resolution["excluded"])
    if request.evidence and not evidence:
        warnings.append("Source evidence is stale, incomplete, or unrecognized. Revalidate the authorized index before relying on it.")
    missing = set()
    selected = []
    dependency_reasons = defaultdict(list)
    for name in ordering:
        links = catalog.dependencies(name)
        for target in links["required"]:
            dependency_reasons[target].append(f"required by {name}")
        for item in links["conditional"]:
            if _condition(item["when"], request):
                dependency_reasons[item["skill"]].append(f"applicable conditional dependency of {name}")

    for name in ordering:
        skill = catalog.skills[name]
        unavailable = sorted(set(skill.metadata["capabilities"]) - set(request.capabilities))
        missing.update(unavailable)
        score, reasons = scores.get(name, (0, []))
        gaps = guidance_gaps(skill.metadata)
        warnings.extend(gaps)
        selected.append({
            **skill.record(), "score": score,
            "reasons": list(dict.fromkeys([*reasons, *dependency_reasons[name]])),
            "load_status": "GUIDE_ONLY" if unavailable or gaps else "READY",
            "missing_capabilities": unavailable,
        })
    if missing:
        warnings.append("Selected procedures are guides until the missing capabilities are available and authorized.")
    blocked_resolution = resolution["status"] == "BLOCKED" or bool(set(explicit) - set(seeds))
    status = (
        "BLOCKED" if blocked_resolution else "CLARIFICATION_REQUIRED" if clarification
        else "GUIDE_ONLY" if missing or any(s.get("guide_series") for s in selected) else "RECOMMENDED"
    )
    remaining = set(ordering)
    return {
        "status": status, "primary": primary, "supporting": supporting, "required_dependencies": required,
        "optional": [name for name in resolution["optional"] if name not in remaining], "ordering": ordering,
        "selected": selected, "excluded": sorted(excluded, key=lambda item: (item["name"], item["reason"])),
        "warnings": list(dict.fromkeys(warnings)), "clarification": clarification,
        "missing_capabilities": sorted(missing), "relevant_evidence": evidence,
        "confidence_basis": "Deterministic lexical terms, curated aliases, target scope, and available indexed signals.",
        "candidates": [{**catalog.skills[name].record(), "score": scores[name][0], "reasons": scores[name][1]}
                       for name in ranked[:limit]],
        "dependencies": {name: catalog.dependencies(name) for name in ordering},
        "execution": "NOT RUN",
    }
