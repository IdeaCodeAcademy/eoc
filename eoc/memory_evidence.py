"""Resolve authorized references without copying evidence content into memory."""

from datetime import UTC, datetime
from hashlib import sha256

from .memory_schema import IDENTITY, clean_text
from .platform_support import private
from .rules import read_json, safe_path
from .workflow_store import digest


def policy(project):
    path = safe_path(project, ".eoc/memory-policy.json")
    if not path.exists():
        return {}
    info = path.stat()
    if (not path.is_file() or info.st_nlink != 1 or not private(path, info, 0o077) or info.st_size > 32768):
        raise ValueError("invalid local memory policy file")
    config = read_json(path.read_text(encoding="utf-8"))
    keys = {"schema_version", "organization", "allow_promotion", "repository", "review_days", "expiry_days",
            "blocked_topics", "organization_blocks", "requirements", "denied_agents", "blocked_rules"}
    if (not isinstance(config, dict) or config.keys() - keys
            or type(config.get("schema_version")) is not int or config["schema_version"] != 1):
        raise ValueError("invalid memory policy")
    for name in ("organization", "repository"):
        if name in config and not IDENTITY.fullmatch(clean_text(config[name], 128)):
            raise ValueError("invalid membership identity")
    if type(config.get("allow_promotion", False)) is not bool:
        raise ValueError("invalid promotion policy")
    for name in ("review_days", "expiry_days"):
        days = config.get(name, 90)
        if type(days) is not int or not 1 <= days <= 3650:
            raise ValueError("invalid retention or review limit")
    for name in ("blocked_topics", "blocked_rules", "organization_blocks", "denied_agents"):
        items = config.get(name, [])
        if not isinstance(items, list) or not all(clean_text(item, 180) for item in items):
            raise ValueError("invalid policy filter")
    requirements = config.get("requirements", {})
    if not isinstance(requirements, dict):  # report invalid local configuration consistently
        raise ValueError("invalid requirements mapping")  # noqa: TRY004
    for key, value in requirements.items():
        clean_text(key)
        clean_text(value)
    return config


def constraints(row, config):
    topic = row.get("decision_id") or row.get("topic") or row["title"]
    problems = []
    for name in ("blocked_topics", "organization_blocks"):
        if topic in config.get(name, []):
            problems.append(name)
    if set(row["rules"]) & set(config.get("blocked_rules", [])):
        problems.append("rule restriction")
    requirement = config.get("requirements", {}).get(topic)
    if requirement and requirement != row.get("resolution", row["summary"]):
        problems.append("updated requirement")
    return problems


def _file_hash(root, name):
    path = safe_path(root, name)
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("evidence must resolve to a bounded regular file")
    with path.open("rb") as handle:
        import hashlib
        return hashlib.file_digest(handle, "sha256").hexdigest()


class Evidence:
    """A cache limited to one operation, including source and catalog observations."""

    def __init__(self, store):
        self.store = store
        self.catalog = {}
        self.source = None
        self.verified = {}

    def _source(self):
        from .source_project import load_project

        if not self.store.allow_source:
            raise ValueError("authorized source scope required")
        if self.source is None:
            self.source = load_project(self.store.project, config=self.store.source_config)
        return self.source

    def _registry(self, category):
        if category in self.catalog:
            return self.catalog[category]
        root = self.store.root
        if category == "gates":
            value = read_json(safe_path(root, "configurations/quality-registry.yaml").read_text())
            mapping = {item["id"]: digest(item) for item in value["gates"]}
        else:
            value = read_json(safe_path(root, f"{category}/registry.yaml").read_text())
            mapping = {}
            for item in value["documents" if category == "knowledge" else category]:
                if category == "skills":
                    body = _file_hash(root, f"skills/{item['name']}/SKILL.md")
                    mapping[item["id"]] = mapping[item["name"]] = digest([item, body])
                    continue
                data = safe_path(root, item).read_bytes()
                parsed = read_json(data.decode().split("---", 2)[1] if data.startswith(b"---") else data.decode())
                mapping[parsed["id"]] = sha256(data).hexdigest()
        self.catalog[category] = mapping
        return mapping

    def _resolve(self, origin, path):
        key = (origin, path)
        if key in self.verified:
            return self.verified[key]
        if origin == "ledger":
            from .memory_learning import resolve_evidence

            if not self.store.allow_source and path.startswith(("runner:", "checkpoint:")):
                raise ValueError("source capability required to verify local evidence")
            hashed = resolve_evidence(self.store.project, path)
        elif origin == "source":
            name, _, relative = path.partition("/")
            source = next((item for item in self._source().sources if item.name == name), None)
            if not source or not relative:
                raise ValueError("unavailable authorized source")
            hashed = _file_hash(source.path, relative)
        elif origin == "catalog":
            hashed = _file_hash(self.store.root, path)
        else:
            if not self.store.allow_source:
                raise ValueError("project file access required")
            hashed = _file_hash(self.store.project, path)
        self.verified[key] = hashed
        return hashed

    def inspect(self, row, *, enforce=False):
        bindings = {}
        for ref in row["evidence"]:
            origin, path = ref["origin"], ref["path"]
            hashed = self._resolve(origin, path)
            if enforce and ref.get("sha256", hashed) != hashed:
                raise ValueError("evidence fingerprint mismatch")
            bindings[origin + ":" + path] = hashed
        for name in ("rules", "knowledge", "skills", "agents", "workflows", "gates"):
            for item in row[name]:
                mapped = self._registry(name).get(item)
                if not mapped:
                    raise ValueError(f"unknown {name} reference")
                bindings[name + ":" + item] = mapped
        if self.store.source_config and (row["methods"] or row["modules"]):
            from .source_index import entities

            for kind, items in (("module", row["modules"]), ("method", row["methods"])):
                for name in items:
                    matches = entities(self._source(), kinds=kind, name=name)
                    if kind == "method" and row["models"]:
                        matches = [entry for entry in matches if entry["model"] in row["models"]]
                    if any(entry["evidence"]["freshness"] != "CURRENT" for entry in matches):
                        raise ValueError("stale source declaration")
                    if matches:
                        bindings[kind + ":" + name] = digest(sorted(
                            (entry["source"], entry["path"], entry["evidence"]["fingerprint"],
                             entry.get("signature", "")) for entry in matches))
        return bindings

    def current_revision(self):
        if self.store.source_config:
            revisions = {source.revision for source in self._source().sources
                         if source.type == "community" and source.revision and source.dirty is False}
            return next(iter(revisions)) if len(revisions) == 1 else None
        return self.store.revision

    def freshness(self, row):
        problems = []
        if min(row["review_due"], row["expires_at"]) <= datetime.now(UTC).isoformat():
            problems.append("review or expiration deadline reached")
        try:
            if row.get("source_revision"):
                revision = self.current_revision()
                if not revision:
                    return "UNKNOWN", ["current source revision unavailable"]
                if row["source_revision"] != revision:
                    problems.append("source revision changed")
            observed = self.inspect(row)
            for item, value in row["fingerprints"].items():
                if observed.get(item) != value:
                    problems.append(f"changed evidence {item}")
        except (OSError, RuntimeError, ValueError, KeyError):
            return "UNKNOWN", ["authorized evidence unavailable or invalid"]
        return ("STALE", problems) if problems else ("CURRENT", [])
