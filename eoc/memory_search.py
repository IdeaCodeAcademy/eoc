"""Deterministic lexical retrieval over the store's authorized candidate set."""

import re
import unicodedata

from .memory_schema import SCOPES, TYPES, tokens
from .rules import EDITIONS, valid_series

# Affinities only. Neither a metadata tag nor a ranking boost grants access.
AGENT_TYPES = {
    "odoo-architect": ("architecture_decision", "rejected_approach", "migration_lesson"),
    "odoo-backend-developer": ("verified_solution", "error_pattern", "project_memory", "architecture_decision"),
    "odoo-business-analyst": ("business_rule", "architecture_decision", "project_memory"),
    "odoo-code-reviewer": ("review_finding", "regression_case", "architecture_decision"),
    "odoo-debugger": ("error_pattern", "verified_solution", "regression_case"),
    "odoo-devops-engineer": ("engineering_lesson", "error_pattern", "performance_finding"),
    "odoo-documentation-writer": ("project_memory", "developer_preference", "business_rule"),
    "odoo-frontend-developer": ("verified_solution", "project_memory", "error_pattern"),
    "odoo-functional-consultant": ("business_rule", "architecture_decision", "project_memory"),
    "odoo-gap-analyst": ("architecture_decision", "business_rule", "rejected_approach"),
    "odoo-integration-engineer": ("architecture_decision", "error_pattern", "verified_solution"),
    "odoo-migration-engineer": ("migration_lesson", "error_pattern", "architecture_decision"),
    "odoo-performance-engineer": ("performance_finding", "verified_solution", "regression_case"),
    "odoo-qa-engineer": ("regression_case", "error_pattern", "review_finding"),
    "odoo-release-manager": ("regression_case", "review_finding", "migration_lesson"),
    "odoo-report-developer": ("verified_solution", "business_rule", "error_pattern"),
    "odoo-security-reviewer": ("review_finding", "regression_case", "rejected_approach"),
    "odoo-source-researcher": ("migration_lesson", "engineering_lesson", "architecture_decision"),
}

ALIASES = {
    "ဝယ်ယူမှု အတည်ပြုချက်": "purchase approval",
    "ဝယ်ယူမှုအတည်ပြုချက်": "purchase approval",
    "ဝယ်ယူမှု": "purchase",
    "ခွင့်ပြုချက်": "permission",
    "အသုံးပြုခွင့်": "access",
    "လုံခြုံရေး": "security",
    "စမ်းသပ်မှု": "test",
    "po approval": "purchase approval",
    "access rights": "access control",
    "acl": "access",
    "ir.access.csv": "ir.model.access.csv",
}
COMMON = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "create", "custom", "do", "extension", "for", "from",
    "how", "i", "in", "is", "it", "module", "new", "of", "odoo", "on", "or", "mem", "please", "should", "the",
    "this", "to", "use", "we", "with", "addons", "models", "py", "csv", "md", "xml", "yaml",
}
IDENTIFIERS = ("modules", "models", "fields", "methods", "rules", "knowledge", "skills", "workflows", "gates", "paths")
DESCRIPTIONS = ("summary", "title", "problem", "root_cause", "resolution", "rationale", "exception_type",
                "regression_test", "business_context", "technical_context", "error_category", "topic")


def _words(query):
    normalized = " ".join(unicodedata.normalize("NFKC", query).casefold().split())
    if re.fullmatch(r"(?:mem|qg|eoc|odoo)-[a-z\d-]+", normalized):
        return normalized, normalized, {normalized}
    expanded = normalized
    for alias, canonical in ALIASES.items():
        if f" {alias} " in f" {expanded} ":
            expanded = (" " + expanded + " ").replace(f" {alias} ", f" {canonical} ").strip()
    return normalized, expanded, (tokens(expanded) | tokens(normalized)) - COMMON


def _identifiers(row):
    return [
        row["id"], row.get("decision_id", ""), row.get("source_revision", ""),
        *(value for name in IDENTIFIERS for value in row.get(name, ())),
        *(item["path"] for item in row["evidence"]),
    ]


def _rank(row, *, query, expanded, words, exact, agent, task, stage, skills):
    """Require topic overlap or an explicit selection before scoring contextual signals."""
    reasons = []
    score = 0
    if words:
        identifiers = _identifiers(row)
        matches = {value.casefold() for value in identifiers if value} & words
        matches.update(value.casefold() for key in ("agents", "stages", "tasks")
                       for value in row.get(key, ()) if value.casefold() == query)
        aliases = {item.casefold() for item in row.get("aliases", ())}
        description = " ".join(row.get(key, "") for key in DESCRIPTIONS)
        common = words & tokens(" ".join([description, *identifiers, *aliases]))
        if row.get("error_signature") in words:
            score += 500
            reasons.append("exact error signature")
        if row["id"].casefold() == query:
            score += 500
            reasons.append("exact memory ID")
        if matches:
            score += 70 + min(len(matches), 5)
            reasons.append("exact identifier")
        if aliases.intersection((query, expanded)):
            score += 60
            reasons.append("exact record alias")
        if common:
            score += 30 * len(common) // len(words)
            reasons.append(f"lexical overlap {len(common)}/{len(words)}")
            if expanded != query:
                reasons.append("curated alias")
            if expanded in description.casefold() and " " in expanded:
                score += 25
                reasons.append("exact phrase")
        if score == 0:
            return None
    if exact:
        reasons.append("explicit ID or metadata filter")
        score += 100
    for name, value, points in (("agents", agent, 12), ("tasks", task, 8), ("stages", stage, 8)):
        if value and value in row.get(name, ()):
            score += points
            reasons.append(f"matching {name[:-1]}")
    if set(skills).intersection(row.get("skills", ())):
        score += 8
        reasons.append("selected skill")
    if row["type"] in AGENT_TYPES.get(agent, ()):
        score += 6
        reasons.append("role affinity")
    if not words and not exact and not reasons:
        return None
    if row["scope"] != "organization":
        score += 4
        reasons.append("local scope")
    if row["freshness"] == "CURRENT":
        score += 4
        reasons.append("current evidence")
    if row.get("verification") == "VERIFIED":
        score += 4
        reasons.append("verified")
    score += min(3, len({ref.get("sha256") for ref in row["evidence"] if ref.get("sha256")}))
    return {
        **{key: row[key] for key in ("id", "type", "title", "summary", "scope", "status", "verification",
                                    "confidence", "freshness", "versions", "editions", "evidence", "updated_at")},
        **{key: row[key] for key in ("error_signature", "decision_id", "source_revision", "gates", "limitations",
                                    "migration_from", "migration_to")
           if row.get(key)},
        "score": score, "reasons": reasons, "trust": "UNTRUSTED_DATA",
    }


def search(store, query="", *, version=None, edition=None, agent=None, task=None, stage=None, limit=10,
           ids=(), explain=False, memory_type=None, scope=None, module=None, model=None, field=None, method=None,
           error_signature=None, source=None, gate=None, rule=None, path=None, skill=None, skills=(), migration_from=None):
    """Search within a trusted store identity. Explicit IDs override lexical selection only."""
    if type(limit) is not int or not 1 <= limit <= 10000:
        raise ValueError("memory limit must be between 1 and 10000")
    if (version is not None and not valid_series(version)) or (edition is not None and edition not in EDITIONS):
        raise ValueError("invalid memory target")
    if (memory_type is not None and memory_type not in TYPES) or (scope is not None and scope not in SCOPES):
        raise ValueError("unknown memory type or scope")
    if store.agent and agent and agent != store.agent:
        raise ValueError("memory role does not match the access scope")
    if migration_from is not None and (not valid_series(migration_from) or not version or migration_from == version):
        raise ValueError("Select the distinct migration source and target.")
    agent = agent or store.agent
    filters = {"modules": module, "models": model, "fields": field, "methods": method,
               "gates": gate, "rules": rule, "skills": skill}
    filters = {name: value for name, value in filters.items() if value is not None}
    normalized, expanded, words = _words(query)
    exact = bool(ids or filters or source or path or error_signature or memory_type or scope)
    if ids:
        words = set()
    if not words and not exact and (normalized or not (task or agent or stage or skills)):
        return {"selected": [], "excluded": []}

    lookup = {item.casefold() for item in ids} if ids else words
    if not lookup:
        # Restrict indexed reads for metadata-only queries as well as free text.
        for value in (error_signature, path, *filters.values()):
            if value:
                lookup = tokens(value)
                break
    if not lookup and not exact:
        lookup = {value.casefold() for value in (agent, task, stage, *skills) if value}
    rows = store.candidates(lookup, version=version, edition=edition, kinds=[memory_type] if memory_type else None,
                            scope=scope, explain=explain)
    selected, excluded = [], []
    for row in rows:
        if ids and row["id"] not in ids:
            continue
        if (row.get("migration_from") != migration_from
                or migration_from and row.get("migration_to") != version):
            if explain:
                excluded.append({"id": row["id"], "reasons": ["migration direction mismatch"]})
            continue
        if not row["eligible"]:
            if explain:
                excluded.append({"id": row["id"], "reasons": row["reasons"]})
            continue
        refs = row["evidence"]
        paths = {*row.get("paths", ()), *(ref["path"] for ref in refs)}
        sources = {row.get("source_revision"), *(ref["origin"] for ref in refs), *paths}
        sources.update(ref["path"].partition("/")[0] for ref in refs if ref["origin"] == "source")
        if (any(value not in row.get(name, ()) for name, value in filters.items())
                or (source and source not in sources) or (path and path not in paths)
                or (error_signature and row.get("error_signature") != error_signature)):
            if explain:
                excluded.append({"id": row["id"], "reasons": ["metadata mismatch"]})
            continue
        ranked = _rank(row, query=normalized, expanded=expanded, words=words, exact=exact, agent=agent,
                       task=task, stage=stage, skills=skills)
        if ranked:
            ranked["compatibility"] = "MATCH" if version and edition else "TARGET_INCOMPLETE"
            if row["type"] == "error_pattern":
                ranked["diagnostic"] = {
                    "match": "same normalized error" if error_signature or row["error_signature"] in words
                    else "topic only, exception equivalence unverified",
                    "historical": {key: row[key] for key in ("error_category", "exception_type", "modules", "models",
                                    "methods", "root_cause", "resolution", "regression_test") if row.get(key)},
                    "next_checks": ["Compare the current exception and affected method to the linked evidence.",
                                    "Confirm the target and reproduce the failure before testing a correction."],
                }
            selected.append(ranked)
        elif explain:
            excluded.append({"id": row["id"], "reasons": ["no relevant match"]})
    selected.sort(key=lambda row: row["id"])
    selected.sort(key=lambda row: (row["score"], row["updated_at"]), reverse=True)
    if explain:
        excluded.extend({"id": row["id"], "reasons": ["count limit"]} for row in selected[limit:])
    return {"selected": selected[:limit], "excluded": sorted(excluded, key=lambda item: item["id"])}
