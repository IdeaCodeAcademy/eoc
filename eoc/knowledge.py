"""Validate and explore the portable EOC knowledge catalog."""

import ipaddress
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .rules import (
    EDITIONS,
    EVIDENCE,
    REVISION,
    CatalogError,
    check_keys,
    covers,
    nonempty,
    read_catalog_text,
    read_json,
    string_list,
    valid_editions,
    valid_path,
    valid_series,
    valid_url,
    valid_versions,
)
from .rules import (
    load_catalog as load_rules,
)

REGISTRY = "knowledge/registry.yaml"
KNOWLEDGE_ID = re.compile(r"EOC-KB-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]{3,}", re.ASCII)
IDENTIFIER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", re.ASCII)
TOPIC = re.compile(r"[a-z0-9][a-z0-9_.-]*(?:/[a-z0-9][a-z0-9_.-]*)*", re.ASCII)
FINGERPRINT = re.compile(r"(?:sha256:)?[a-fA-F0-9]{64}", re.ASCII)
SECRETS = re.compile(
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60,}"
    r"|xox[baprs]-[A-Za-z0-9-]{25,}|sk-proj-[A-Za-z0-9_-]{40,})\b",
)
URL_SECRET = re.compile(r"(?:token|password|secret|signature|api[_-]?key)\s*[:=]", re.IGNORECASE)
PRIVATE_LINK = re.compile(
    r"\]\(\s*<?(?:file://[^\s)>]+|/(?:Users|home)/[^<>/\s]+/[^<>\s]+"
    r"|[A-Za-z]:[\\/](?:Users|home)[\\/][^<>/\\\s]+[\\/][^<>\s]+)",
    re.IGNORECASE,
)

CATEGORIES = {
    "core", "backend", "frontend", "security", "functional", "integration",
    "performance", "testing", "deployment", "migration", "editions", "versions",
    "patterns", "anti-patterns", "troubleshooting", "references",
}
KINDS = {"technical", "functional", "reference", "pattern", "troubleshooting"}
COVERAGE = {"covered", "partial", "planned", "blocked"}
RELATION_TYPES = {
    "depends_on", "extends", "implements", "related_to", "governed_by",
    "documented_by", "supersedes", "applicable_to",
}
ENTITY_FIELDS = {"module": "modules", "model": "models", "field": "fields", "method": "methods"}
REQUIRED = {
    "id", "title", "category", "topic", "versions", "editions", "verification_status",
    "knowledge_type", "modules", "models", "fields", "methods", "related_rules",
    "related_knowledge", "source_references", "keywords", "aliases", "claims", "relationships",
}
OPTIONAL = {"limitations", "missing_evidence"}
SOURCE_FIELDS = {"repository", "revision", "version", "edition"}
REFERENCE_FIELDS = {"path", "symbol", "lines", "url", "revision", "version", "edition",
                    "verified_on", "method", "fingerprint"}
EVIDENCE_WITH_SOURCES = {"VERIFIED", "PARTIALLY_VERIFIED"}


class KnowledgeError(CatalogError):
    """Validated knowledge data could not be loaded."""


@dataclass(frozen=True)
class Document:
    path: str
    metadata: dict
    body: str

    @property
    def id(self) -> str:
        return self.metadata["id"]

    def applies(self, version: str | None = None, edition: str | None = None) -> bool:
        return covers(self.metadata["versions"], version) and (
            edition is None or edition in self.metadata["editions"]
        )

    def record(self, *, body: bool = False) -> dict:
        record = {"path": self.path, **self.metadata}
        if body:
            record["body"] = self.body
        return record


@dataclass(frozen=True)
class KnowledgeCatalog:
    documents: tuple[Document, ...]
    sources: dict[str, dict]
    coverage: dict[str, dict]
    edges: dict[str, tuple[tuple[str, str], ...]]

    def document(self, knowledge_id: str) -> Document:
        for document in self.documents:
            if document.id == knowledge_id:
                return document
        raise ValueError(f"unknown knowledge ID: {knowledge_id}")

    def validate_overrides(self, overrides: dict[str, str] | None = None) -> None:
        for key, revision in (overrides or {}).items():
            if key not in self.sources:
                raise ValueError(f"unknown source revision key: {key}")
            if not valid_revision(revision):
                raise ValueError(f"{key}: source revision must be a Git hash or SHA-256 digest")

    def freshness(self, document: Document, overrides: dict[str, str] | None = None) -> str:
        self.validate_overrides(overrides)
        states = []
        for reference in document.metadata["source_references"]:
            source = reference["source"]
            recorded = reference.get("revision")
            current = (overrides or {}).get(source, self.sources[source]["revision"])
            if not recorded or not current:
                states.append("UNKNOWN")
            elif recorded.casefold() != current.casefold():
                states.append("STALE")
            else:
                states.append("CURRENT")
        if "STALE" in states:
            return "STALE"
        return "CURRENT" if states and set(states) == {"CURRENT"} else "UNKNOWN"

    def verification(
        self, document: Document, version: str | None = None, edition: str | None = None,
    ) -> str:
        if not document.applies(version, edition):
            return "UNVERIFIED"
        recorded = document.metadata["verification_status"]
        if recorded != "PARTIALLY_VERIFIED" or (version is None and edition is None):
            return recorded
        refs = {ref["id"]: ref for ref in document.metadata["source_references"]}
        for claim in document.metadata["claims"]:
            if claim["status"] in EVIDENCE_WITH_SOURCES and any(
                reference_applies(refs[key], self.sources, version, edition)
                for key in claim["sources"]
            ):
                return recorded
        return "UNVERIFIED"

    def coverage_report(self) -> dict[str, dict]:
        return self.coverage

    def related(self, knowledge_id: str) -> dict:
        document = self.document(knowledge_id)
        return {
            "id": document.id,
            "path": document.path,
            "outgoing": [
                {"type": relationship, "target": target}
                for relationship, target in self.edges[document.id]
            ],
            "incoming": [
                {"type": relationship, "source": source}
                for source, edges in self.edges.items()
                for relationship, target in edges if target == knowledge_id
            ],
        }


def matches(pattern: re.Pattern, value) -> bool:
    return nonempty(value) and pattern.fullmatch(value) is not None


def valid_revision(value) -> bool:
    return matches(REVISION, value)


def portable_url(value) -> bool:
    if not valid_url(value):
        return False
    url = urlsplit(value)
    host = url.hostname.casefold().rstrip(".")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan")):
        return False
    try:
        _ = url.port  # Access validates the URL port and may raise ValueError.
    except ValueError:
        return False
    try:
        if not ipaddress.ip_address(host).is_global:
            return False
    except ValueError:
        if "." not in host or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", label) for label in host.split(".")):
            return False
    return not url.query and not URL_SECRET.search(unquote(url.fragment)) and not SECRETS.search(value)


def valid_source_scope(version, edition) -> bool:
    return (version is None or valid_series(version)) and (edition is None or edition in EDITIONS)


def read_registry(root: Path) -> tuple[dict[str, dict], list[str], dict[str, dict]]:
    try:
        registry = read_json(read_catalog_text(root, REGISTRY))
    except (OSError, ValueError, RecursionError) as error:
        raise KnowledgeError([f"{REGISTRY}: {error}"]) from error

    issues = []
    fields = {"schema_version", "sources", "documents", "coverage"}
    if not check_keys(registry, fields, set(), REGISTRY, issues):
        raise KnowledgeError(issues)
    if type(registry["schema_version"]) is not int or registry["schema_version"] != 1:
        issues.append(f"{REGISTRY}: schema_version must be 1")

    sources = registry["sources"]
    if not isinstance(sources, dict):
        issues.append(f"{REGISTRY}: sources must map keys to source descriptors")
    else:
        for key, source in sources.items():
            where = f"{REGISTRY}: source {key!r}"
            if not matches(IDENTIFIER, key):
                issues.append(f"{where}: invalid source key")
            if not check_keys(source, SOURCE_FIELDS, set(), where, issues):
                continue
            if not portable_url(source["repository"]):
                issues.append(f"{where}: expected a portable public HTTP(S) repository URL")
            if source["revision"] is not None and not valid_revision(source["revision"]):
                issues.append(f"{where}: invalid source revision")
            if not valid_source_scope(source["version"], source["edition"]):
                issues.append(f"{where}: invalid source version or edition")

    documents = registry["documents"]
    if not string_list(documents):
        issues.append(f"{REGISTRY}: documents must be a nonempty list of unique file paths")
    else:
        for path in documents:
            if not valid_path(path) or not path.startswith("knowledge/") or not path.endswith(".md"):
                issues.append(f"{REGISTRY}: invalid knowledge document path {path!r}")

    coverage = registry["coverage"]
    if not isinstance(coverage, dict) or not coverage:
        issues.append(f"{REGISTRY}: coverage must map topics to coverage records")
    else:
        for topic, record in coverage.items():
            where = f"{REGISTRY}: coverage {topic!r}"
            if not matches(TOPIC, topic) or topic.split("/")[0] not in CATEGORIES:
                issues.append(f"{where}: invalid coverage topic")
            if not check_keys(record, {"status", "documents", "reason"}, set(), where, issues):
                continue
            if not isinstance(record["status"], str) or record["status"] not in COVERAGE:
                issues.append(f"{where}: invalid coverage status")
            if not string_list(record["documents"], empty=True) or not all(
                matches(KNOWLEDGE_ID, key) for key in record["documents"]
            ):
                issues.append(f"{where}: document references must be unique knowledge IDs")
            elif record["status"] in ("covered", "partial") and not record["documents"]:
                issues.append(f"{where}: covered and partial topics need a knowledge document")
            elif record["status"] == "planned" and record["documents"]:
                issues.append(f"{where}: use partial for a planned topic with a published document")
            if not nonempty(record["reason"]):
                issues.append(f"{where}: coverage reason must be a nonempty string")
    if issues:
        raise KnowledgeError(issues)
    return sources, documents, coverage


def valid_date(value) -> bool:
    if not nonempty(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def reference_scope(reference: dict, sources: dict[str, dict]) -> tuple[str | None, str | None]:
    source = sources[reference["source"]]
    return reference.get("version", source["version"]), reference.get("edition", source["edition"])


def reference_applies(
    reference: dict, sources: dict[str, dict], version: str | None, edition: str | None,
) -> bool:
    source_version, source_edition = reference_scope(reference, sources)
    return (version is None or source_version == version) and (
        edition is None or source_edition == edition
    )


def check_references(value, sources: dict[str, dict], path: str, issues: list[str]) -> dict[str, dict]:
    if not isinstance(value, list):
        issues.append(f"{path}: source_references must be an array")
        return {}
    result = {}
    for index, reference in enumerate(value):
        start = len(issues)
        where = f"{path}: source_references[{index}]"
        if not check_keys(reference, {"id", "source"}, REFERENCE_FIELDS, where, issues):
            continue
        key = reference["id"]
        if not matches(IDENTIFIER, key) or key in result:
            issues.append(f"{where}: invalid or duplicate source reference ID")
        source = reference["source"]
        if not matches(IDENTIFIER, source) or source not in sources:
            issues.append(f"{where}: unknown source registry key")
        if "path" not in reference and "url" not in reference:
            issues.append(f"{where}: reference requires a source file path or URL")
        for name, check in (
            ("path", valid_path), ("url", portable_url), ("revision", valid_revision),
            ("version", valid_series), ("verified_on", valid_date), ("symbol", nonempty),
            ("method", nonempty),
        ):
            if name in reference and not check(reference[name]):
                issues.append(f"{where}: invalid or nonportable {name}")
        edition = reference.get("edition")
        if "edition" in reference and edition not in EDITIONS:
            issues.append(f"{where}: invalid edition")
        if "fingerprint" in reference and not matches(FINGERPRINT, reference["fingerprint"]):
            issues.append(f"{where}: expected a SHA-256 content fingerprint")
        if "lines" in reference:
            lines = reference["lines"]
            if not isinstance(lines, list) or len(lines) != 2 or any(
                type(line) is not int or line < 1 for line in lines
            ) or lines[0] > lines[1] or not valid_path(reference.get("path")):
                issues.append(f"{where}: lines require a source file path and ordered positive line numbers")
        if isinstance(source, str) and source in sources:
            descriptor = sources[source]
            for key_name in ("version", "edition"):
                if key_name in reference and descriptor[key_name] is not None and reference[key_name] != descriptor[key_name]:
                    issues.append(f"{where}: reference {key_name} conflicts with its source registry scope")
        if len(issues) == start:
            result[key] = reference
    return result


def check_claims(
    metadata: dict, refs: dict[str, dict], sources: dict[str, dict], path: str, issues: list[str],
) -> None:
    claims = metadata["claims"]
    if not isinstance(claims, list) or not claims:
        issues.append(f"{path}: claims must be a nonempty array")
        return
    ids = set()
    states = []
    for index, claim in enumerate(claims):
        where = f"{path}: claims[{index}]"
        if not check_keys(claim, {"id", "text", "status", "sources"}, set(), where, issues):
            continue
        key = claim["id"]
        if not matches(IDENTIFIER, key) or key in ids:
            issues.append(f"{where}: invalid or duplicate claim ID")
        else:
            ids.add(key)
        if not nonempty(claim["text"]):
            issues.append(f"{where}: claim text must be a nonempty string")
        state = claim["status"]
        if state not in EVIDENCE:
            issues.append(f"{where}: invalid claim verification status")
        else:
            states.append(state)
        links = claim["sources"]
        if not string_list(links, empty=True):
            issues.append(f"{where}: claim sources must be a list of unique local IDs")
            continue
        for reference in links:
            if reference not in refs:
                issues.append(f"{where}: unknown local source reference {reference!r}")
        if state in ("VERIFIED", "PARTIALLY_VERIFIED") and not links:
            issues.append(f"{where}: {state} claim requires at least one source reference")
        if state in ("VERIFIED", "PARTIALLY_VERIFIED") and links and all(key in refs for key in links):
            matching = [refs[key] for key in links]
            if not any(ref.get("revision") or ref.get("url") for ref in matching):
                issues.append(f"{where}: evidence requires a recorded source revision or documentation URL")
            if metadata["verification_status"] == "VERIFIED" and state == "VERIFIED" and (
                valid_editions(metadata["editions"]) and valid_versions(metadata["versions"])
            ):
                versions = [None] if metadata["versions"] == ["*"] else metadata["versions"]
                for version in versions:
                    for edition in metadata["editions"]:
                        if not any(reference_applies(ref, sources, version, edition) for ref in matching):
                            issues.append(f"{where}: no evidence for {version or '*'}/{edition}")

    status = metadata["verification_status"]
    if status == "VERIFIED" and (
        "VERIFIED" not in states or any(state not in ("VERIFIED", "NOT_APPLICABLE") for state in states)
    ):
        issues.append(f"{path}: VERIFIED document requires verified claims and no unresolved claims")
    if status == "PARTIALLY_VERIFIED" and not any(state in EVIDENCE_WITH_SOURCES for state in states):
        issues.append(f"{path}: PARTIALLY_VERIFIED document requires a verified or partially verified claim")
    if status in ("UNVERIFIED", "NOT_APPLICABLE") and any(state in EVIDENCE_WITH_SOURCES for state in states):
        issues.append(f"{path}: document with verified claims must use a verified or partial status")


def check_relationships(value, path: str, issues: list[str]) -> None:
    if not isinstance(value, list):
        issues.append(f"{path}: relationships must be an array")
        return
    seen = set()
    for index, edge in enumerate(value):
        where = f"{path}: relationships[{index}]"
        if not check_keys(edge, {"type", "target"}, set(), where, issues):
            continue
        kind, target = edge["type"], edge["target"]
        if not isinstance(kind, str) or kind not in RELATION_TYPES or not nonempty(target):
            issues.append(f"{where}: invalid relationship type or target")
        elif (kind, target) in seen:
            issues.append(f"{where}: duplicate relationship")
        else:
            seen.add((kind, target))


def check_document(
    metadata, body: str, sources: dict[str, dict], path: str, issues: list[str],
) -> None:
    if not check_keys(metadata, REQUIRED, OPTIONAL, path, issues):
        return
    if not matches(KNOWLEDGE_ID, metadata["id"]):
        issues.append(f"{path}: invalid knowledge ID")
    if not nonempty(metadata["title"]) or not body:
        issues.append(f"{path}: title and document body cannot be empty")
    category = metadata["category"]
    if not isinstance(category, str) or category not in CATEGORIES:
        issues.append(f"{path}: invalid category")
    if not matches(TOPIC, metadata["topic"]):
        issues.append(f"{path}: invalid topic")
    if not valid_versions(metadata["versions"]):
        issues.append(f"{path}: versions must be exact major.minor series or ['*']")
    if not valid_editions(metadata["editions"]):
        issues.append(f"{path}: invalid editions")
    if metadata["verification_status"] not in EVIDENCE:
        issues.append(f"{path}: invalid document verification status")
    kind = metadata["knowledge_type"]
    if not isinstance(kind, str) or kind not in KINDS:
        issues.append(f"{path}: invalid knowledge type")

    for key in (*ENTITY_FIELDS.values(), "related_rules", "related_knowledge", "keywords", "aliases",
                "limitations", "missing_evidence"):
        if key in metadata and not string_list(metadata[key], empty=True):
            issues.append(f"{path}: {key} must be a list of unique nonempty strings")
    for field in ENTITY_FIELDS.values():
        if string_list(metadata[field], empty=True) and not all(
            matches(IDENTIFIER, value) for value in metadata[field]
        ):
            issues.append(f"{path}: invalid identifier in {field}")

    refs = check_references(metadata["source_references"], sources, path, issues)
    check_claims(metadata, refs, sources, path, issues)
    check_relationships(metadata["relationships"], path, issues)


def read_document(root: Path, path: str, sources: dict[str, dict], issues: list[str]) -> Document | None:
    start = len(issues)
    try:
        text = read_catalog_text(root, path)
        if SECRETS.search(text):
            raise ValueError("portable catalog contains a credential-like literal")
        if PRIVATE_LINK.search(text):
            raise ValueError("portable catalog contains a local file link")
        lines = text.splitlines(keepends=True)
        if not lines or lines[0].strip() != "---":
            raise ValueError("expected opening --- front matter delimiter")
        end = next((n for n, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
        if end is None:
            raise ValueError("expected closing --- front matter delimiter")
        metadata = read_json("".join(lines[1:end]))
        body = "".join(lines[end + 1:]).strip()
    except (OSError, ValueError, RecursionError) as error:
        issues.append(f"{path}: {error}")
        return None
    check_document(metadata, body, sources, path, issues)
    return Document(path, metadata, body) if len(issues) == start else None


def cycle_in(vertices: dict[str, set[str]]) -> tuple[str, ...] | None:
    pending = set(vertices)
    while pending:
        leaves = {key for key in pending if not vertices[key] & pending}
        if not leaves:
            return tuple(sorted(pending))
        pending -= leaves
    return None


def check_graph(
    documents: dict[str, Document], sources: dict[str, dict], rule_ids: set[str], issues: list[str],
) -> dict[str, tuple[tuple[str, str], ...]]:
    entities = {f"source:{key}" for key in sources}
    edges: dict[str, set[tuple[str, str]]] = {}
    for key, document in documents.items():
        meta = document.metadata
        entities.update(
            f"{prefix}:{value}" for prefix, field in ENTITY_FIELDS.items() for value in meta[field]
        )
        entities.update(f"version:{version}" for version in meta["versions"])
        entities.update(f"edition:{edition}" for edition in meta["editions"])
        entities.update(f"source:{key}#{ref['id']}" for ref in meta["source_references"])
        if meta["knowledge_type"] == "functional":
            entities.add(f"workflow:{key}")

        outgoing = {(edge["type"], edge["target"]) for edge in meta["relationships"]}
        outgoing.update(("governed_by", target) for target in meta["related_rules"])
        outgoing.update(("related_to", target) for target in meta["related_knowledge"])
        outgoing.update(("documented_by", f"source:{key}#{ref['id']}") for ref in meta["source_references"])
        outgoing.update(("related_to", f"{prefix}:{value}")
                        for prefix, field in ENTITY_FIELDS.items() for value in meta[field])
        outgoing.update(("applicable_to", f"version:{version}") for version in meta["versions"])
        outgoing.update(("applicable_to", f"edition:{edition}") for edition in meta["editions"])
        edges[key] = outgoing

        for reference in meta["related_rules"]:
            if reference not in rule_ids:
                issues.append(f"{document.path}: unknown related rule {reference!r}")
        for reference in meta["related_knowledge"]:
            if reference not in documents:
                issues.append(f"{document.path}: unknown related knowledge {reference!r}")

    valid = entities | set(documents) | rule_ids
    for key, document in documents.items():
        if key in document.metadata["related_knowledge"]:
            issues.append(f"{document.path}: related knowledge cannot refer to itself")
        for edge in document.metadata["relationships"]:
            kind, target = edge["type"], edge["target"]
            if kind == "governed_by":
                allowed = rule_ids
            elif kind == "supersedes":
                allowed = documents
            else:
                allowed = valid
            if target == key or target not in allowed:
                issues.append(f"{document.path}: invalid {kind} target {target!r}")

    for kind in ("depends_on", "supersedes"):
        cycle = cycle_in({
            key: {target for relationship, target in outgoing if relationship == kind and target in documents}
            for key, outgoing in edges.items()
        })
        if cycle:
            issues.append(f"{kind} cycle: {', '.join(cycle)}")
    return {key: tuple(sorted(outgoing)) for key, outgoing in edges.items()}


def check_coverage(coverage: dict[str, dict], documents: dict[str, Document], issues: list[str]) -> None:
    for topic, record in coverage.items():
        for key in record["documents"]:
            if key not in documents:
                issues.append(f"{REGISTRY}: coverage {topic!r} has unknown document {key!r}")
        if record["status"] == "covered" and not any(
            key in documents and documents[key].metadata["verification_status"] == "VERIFIED"
            for key in record["documents"]
        ):
            issues.append(f"{REGISTRY}: covered topic {topic!r} must cite a VERIFIED document")
    for key, document in documents.items():
        topic = f"{document.metadata['category']}/{document.metadata['topic']}"
        if key not in coverage.get(topic, {}).get("documents", []):
            issues.append(f"{document.path}: missing document in primary coverage topic {topic!r}")


def load_knowledge(root: Path) -> KnowledgeCatalog:
    root = root.resolve()
    sources, paths, coverage = read_registry(root)
    rule_ids = {rule.id for rule in load_rules(root).rules}
    issues: list[str] = []
    documents: dict[str, Document] = {}
    for path in sorted(paths):
        document = read_document(root, path, sources, issues)
        if document is None:
            continue
        if document.id in documents:
            issues.append(f"{path}: duplicate knowledge ID {document.id} also used by {documents[document.id].path}")
            continue
        documents[document.id] = document
    documents = dict(sorted(documents.items()))
    edges = check_graph(documents, sources, rule_ids, issues)
    check_coverage(coverage, documents, issues)
    if issues:
        raise KnowledgeError(issues)
    return KnowledgeCatalog(tuple(documents.values()), dict(sorted(sources.items())), dict(sorted(coverage.items())), edges)
