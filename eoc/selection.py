"""Select rule references using target scope and relevance hints."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import cache
from pathlib import PurePosixPath

from .rules import (
    EDITIONS,
    EXTENSION,
    MANDATORY,
    SEVERITIES,
    Catalog,
    Rule,
    covers,
    valid_path,
    valid_series,
)
from .target_selection import apply_policy, rules_for


@dataclass(frozen=True)
class Criteria:
    version: str | None = None
    edition: str | None = None
    tasks: tuple[str, ...] = ()
    paths: tuple[str, ...] = ()
    extensions: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    severities: tuple[str, ...] = ()
    ids: tuple[str, ...] = ()
    organization: tuple[dict, ...] = ()
    project: tuple[dict, ...] = ()
    community_revision: str | None = None


def path_matches(path: str, pattern: str) -> bool:
    parts = path.split("/")
    globs = pattern.split("/")

    @cache
    def matches(part: int, glob: int) -> bool:
        if glob == len(globs):
            return part == len(parts)
        if globs[glob] == "**":
            return matches(part, glob + 1) or (part < len(parts) and matches(part + 1, glob))
        return (
            part < len(parts) and fnmatchcase(parts[part], globs[glob])
            and matches(part + 1, glob + 1)
        )

    return matches(0, 0)


def validate_criteria(catalog: Catalog, criteria: Criteria) -> None:
    if criteria.version is not None and not valid_series(criteria.version):
        raise ValueError("version must be an exact major.minor series")
    if criteria.edition is not None and criteria.edition not in EDITIONS:
        raise ValueError("edition must be community or enterprise")
    fields = (
        ("task", criteria.tasks, catalog.tasks),
        ("category", criteria.categories, catalog.categories),
        ("severity", criteria.severities, SEVERITIES),
        ("rule ID", criteria.ids, {rule.id for rule in catalog.rules}),
    )
    for label, candidates, allowed in fields:
        invalid = sorted(set(candidates) - set(allowed))
        if invalid:
            raise ValueError(f"unknown {label}: {', '.join(invalid)}")
    if any(not valid_path(path) for path in criteria.paths):
        raise ValueError("file paths must be repository-relative without traversal")
    if any(not EXTENSION.fullmatch(ext) for ext in criteria.extensions):
        raise ValueError("file extensions must start with a dot, such as .py")


def relevant(rule: Rule, catalog: Catalog, criteria: Criteria) -> list[str]:
    metadata = rule.metadata
    category = metadata["category"]
    if criteria.categories and category not in criteria.categories:
        return []
    if criteria.severities and metadata["severity"] not in criteria.severities:
        return []
    if criteria.ids:
        return ["explicit rule ID"] if rule.id in criteria.ids else []

    reasons = [
        f"task {task}: {category}"
        for task in sorted(set(criteria.tasks)) if category in catalog.tasks[task]
    ]
    patterns = metadata.get("paths", [])
    file_extensions = metadata.get("extensions", [])
    for path in sorted(set(criteria.paths)):
        if any(path_matches(path, pattern) for pattern in patterns):
            reasons.append(f"path {path}")
        suffix = PurePosixPath(path).suffix
        if suffix in file_extensions:
            reasons.append(f"extension {suffix} from {path}")
    for extension in sorted(set(criteria.extensions) & set(file_extensions)):
        reasons.append(f"extension {extension}")
    if not (criteria.tasks or criteria.paths or criteria.extensions):
        if criteria.categories:
            reasons.append(f"category {category}")
        if criteria.severities:
            reasons.append(f"severity {metadata['severity']}")
        if not reasons:
            reasons.append("active rule in target scope")
    return reasons


def resolve_selection(
    catalog: Catalog, criteria: Criteria, selected: dict[str, list[str]],
) -> list[dict]:
    scopes = sorted(
        (scope for scope in catalog.exceptions if covers(scope["versions"], criteria.version)
         and (criteria.edition is None or criteria.edition in scope["editions"])),
        key=lambda scope: (scope["waive"], scope["prefer"], sorted(scope["versions"]), sorted(scope["editions"])),
    )
    applicable = set(selected)
    applied = set()
    if criteria.version is not None and criteria.edition is not None:
        while True:
            next_scopes = [
                (index, scope) for index, scope in enumerate(scopes)
                if index not in applied and scope["waive"] in applicable
            ]
            if not next_scopes:
                break
            for index, scope in next_scopes:
                preferred, waived = scope["prefer"], scope["waive"]
                reasons = selected.setdefault(preferred, [])
                reasons.append(f"preferred over {waived} by scoped exception")
                applicable.add(preferred)
                applied.add(index)
        for index in sorted(applied):
            selected.pop(scopes[index]["waive"], None)

    return [
        {**scope, "applied": index in applied}
        for index, scope in enumerate(scopes)
        if scope["waive"] in applicable or scope["prefer"] in applicable
    ]


def select(catalog: Catalog, criteria: Criteria) -> dict:
    validate_criteria(catalog, criteria)
    catalog = rules_for(catalog, criteria.version, criteria.edition, revision=criteria.community_revision)
    selected = {}
    for rule in catalog.rules:
        if not rule.active or not rule.applies(criteria.version, criteria.edition):
            continue
        reasons = relevant(rule, catalog, criteria)
        if rule.metadata["global"] and rule.metadata["enforcement"] in MANDATORY:
            reasons.insert(0, "mandatory global rule")
        if reasons:
            selected[rule.id] = reasons

    decisions = apply_policy(catalog, criteria, selected)
    exceptions = resolve_selection(catalog, criteria, selected)
    if any((action == "require") != (key in selected) for key, action in decisions.items()):
        raise ValueError("A registered exception contradicts the requested rule policy.")
    return {
        "selected": [
            {**rule.record(), "reasons": selected[rule.id]}
            for rule in catalog.rules if rule.id in selected
        ],
        "exceptions": exceptions,
    }
