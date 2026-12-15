"""Exact-series, edition and immutable revision selection for the bundled evidence catalog."""

import re
from copy import deepcopy
from datetime import date
from functools import lru_cache

from .distribution import resource_root
from .rules import read_json, valid_path, valid_series

STATUSES = {"FULLY_VERIFIED", "STATIC_VERIFIED", "PARTIALLY_VERIFIED", "DETECTION_ONLY",
            "EXPERIMENTAL", "UNSUPPORTED", "NOT_VERIFIED"}
CAPABILITIES = {"version_detection", "edition_detection", "source_parsing", "engineering_rules",
                "knowledge", "skills", "agents", "quality_gates", "runtime_installation",
                "runtime_upgrade", "enterprise_source", "migration_analysis"}
CATEGORIES = {"security", "views", "javascript", "orm", "fields", "controllers", "testing", "manifest",
              "decorators", "models", "python", "qweb", "owl", "reports", "cron", "integration", "inheritance"}
PIN = "3cd2912ec1fd23193316157c1fa0001226b5cda0"


@lru_cache(maxsize=12)
def _load(path, stamp, size):
    if path.resolve() != path or size > 8_000_000:
        raise ValueError("Unsafe version catalog file.")
    data = read_json(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Unsupported version catalog format.")
    return data


def _read(name, root=None):
    path = (root or resource_root()) / "versions" / name
    info = path.stat()
    return _load(path, info.st_mtime_ns, info.st_size)


def series():
    return tuple(_read("registry.yaml")["profiles"])


def source(version):
    """Source observation, never the state of a local project."""
    if version not in series():
        return {}
    key = _read("registry.yaml")["profiles"][version]["policy"]
    return deepcopy(_read("sources.json" if key == "sampled" else "legacy.json")["sources"][version])


def facts(version, edition="community", *, revision=None):
    record = _read("registry.yaml")["profiles"].get(version)
    if not record or record["policy"] == "detection" or revision and revision != record["revision"]:
        return []
    return [deepcopy(fact) for fact in _read("facts.json")["facts"] if version in fact["versions"]
            and edition in fact["editions"] and fact["revision"] == record["revision"]]


def explain(identifier):
    matches = [v for v in _read("facts.json")["facts"] if v["id"] == identifier]
    if len(matches) != 1:
        raise ValueError("Unknown compatibility fact. Inspect eoc versions evidence SERIES.")
    return deepcopy(matches[0])


def profile(version, edition="community"):
    if not valid_series(version) or edition not in ("community", "enterprise"):
        raise ValueError("Select a major.minor Odoo series and a known edition.")
    registry = _read("registry.yaml")
    data = registry["profiles"].get(version)
    if not data:
        return {"series": version, "edition": edition, "status": "UNSUPPORTED", "tier": None, "revision": None,
                "capabilities": dict.fromkeys(sorted(CAPABILITIES), "UNSUPPORTED"),
                "limitations": ["Unregistered series. No implementation guidance."], "runtime_verification": "NOT RUN"}
    cap = dict(registry["policies"][data["policy"]])
    limits = list(data["limitations"])
    status = "STATIC_VERIFIED" if data["policy"] == "sampled" else "DETECTION_ONLY"
    if edition == "enterprise":
        status = "NOT_VERIFIED"
        cap = {k: v if k in {"version_detection", "edition_detection"} else "NOT_VERIFIED" for k, v in cap.items()}
        limits.append("Only Community provenance available. Enterprise-specific claims are UNVERIFIED.")
    return {**data, "series": version, "edition": edition, "scope": registry["scope"], "status": status,
            "capabilities": cap, "limitations": limits, "runtime_verification": "NOT RUN"}


def details(version, edition="community"):
    result = profile(version, edition)
    evidence = source(version)
    rows = facts(version, edition)
    result.update(repository=evidence.get("repository"), evidence_date=evidence.get("date"),
                  modules=evidence.get("modules", []), inspected_files=len(evidence.get("files", {})),
                  declarations={row["subject"]: row["id"] for row in rows},
                  migration_references=evidence.get("documentation", []))
    for group in ("rules", "knowledge", "skills"):
        result[group] = sorted({identifier for row in rows for identifier in row[group]})
    return result


def validate(root=None):
    """Check coverage declarations and references, without fetching or executing upstream files."""
    from .knowledge import load_knowledge
    from .rules import load_catalog
    from .skills import load_skill_registry

    root = (root or resource_root()).resolve()
    registry = _read("registry.yaml", root)
    profiles = registry["profiles"]
    sources = _read("sources.json", root)["sources"]
    legacy = _read("legacy.json", root)["sources"]
    rows = _read("facts.json", root)["facts"]
    if (set(sources) & set(legacy) or set(sources) | set(legacy) != set(profiles)
            or profiles["20.0"]["revision"] != PIN):
        raise ValueError("Version inventory or protected pin mismatch.")
    for version, item in profiles.items():
        policy = "sampled" if version in sources else "detection"
        capabilities = registry["policies"][policy]
        origin = (sources if version in sources else legacy)[version]
        if (not valid_series(version) or item["policy"] != policy or item["tier"] not in {"P0", "P1", "P2", "P3"}
                or not item["limitations"] or capabilities.keys() != CAPABILITIES
                or not set(capabilities.values()) <= STATUSES - {"FULLY_VERIFIED"}
                or any(capabilities[k] != "NOT_VERIFIED" for k in ("runtime_upgrade", "runtime_installation", "enterprise_source"))
                or origin["repository"] != "https://github.com/odoo/odoo"
                or not re.fullmatch("[0-9a-f]{40}", origin["revision"]) or origin["revision"] != item["revision"]
                or item["identity"] != "odoo/odoo@" + origin["revision"] or "odoo/release.py" not in origin["files"]
                or any(not valid_path(p) or not re.fullmatch("[0-9a-f]{64}", h) for p, h in origin["files"].items())):
            raise ValueError(f"Invalid capability or source declaration for {version}.")
        date.fromisoformat(origin["date"])
    known = {"rules": {rule.id for rule in load_catalog(root).rules},
             "knowledge": {doc.id for doc in load_knowledge(root).documents},
             "skills": set(load_skill_registry(root).skills)}
    seen, subjects = set(), set()
    for row in rows:
        version, = row["versions"]
        origin = sources.get(version, {})
        if (not origin or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,120}", row["id"]) or row["id"] in seen
                or (version, row["subject"]) in subjects or row["revision"] != origin["revision"]
                or row["editions"] != ["community"] or row["path"] not in origin["files"]
                or row["first_verified"] != version or row["last_verified"] != version
                or row["status"] != "STATIC_VERIFIED" or row["category"] not in CATEGORIES
                or type(row["line"]) is not int or row["line"] < 1 or "value" not in row
                or not all(isinstance(row[k], str) and row[k].strip() for k in ("subject", "symbol", "method", "summary"))
                or not all(isinstance(row[k], list) for k in ("alternatives", "limitations", *known))
                or any(set(row[k]) - known[k] for k in known)):
            raise ValueError(f"Invalid evidence, duplicate or unresolved reference in {row.get('id')}.")
        seen.add(row["id"])
        subjects.add((version, row["subject"]))
    if any((v, key) not in subjects for v in sources for key in ("security.access", "views.list")):
        raise ValueError("Missing security or view evidence.")
    return {"status": "PASS", "versions": len(profiles), "sampled": len(sources),
            "detection_only": len(legacy), "facts": len(seen), "runtime_verification": "NOT RUN"}
