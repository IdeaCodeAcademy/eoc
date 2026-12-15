"""Explicit, sanitized exchange. A bundle carries no approval or capability."""

import json

from .memory_database import transaction
from .memory_evidence import Evidence, policy
from .memory_schema import INPUT_FIELDS, SCOPES, SHA, validate_input
from .memory_store import _identity, _operator
from .rules import read_json
from .workflow_store import digest

FORMAT = "eoc.memory.bundle.v1"


def _sanitized(row, *, organization=False):
    data = {key: value for key, value in row.items() if key in INPUT_FIELDS and value}
    if organization and data.get("scope") != "organization":
        raise ValueError("organization sharing requires sanitized organization scope")
    return validate_input(data)


def promote(store, identifier, replacement, *, actor, confirm=False):
    """A separately authorized operator supplies a deliberately rewritten publication candidate."""
    actor = _operator(actor)
    config = policy(store.project)
    if not confirm or not config.get("allow_promotion") or not config.get("organization"):
        raise ValueError("organization scope and separate promotion authorization are required")
    data = validate_input(replacement)
    if data["type"] not in {"organization_memory", "engineering_lesson", "migration_lesson"}:
        raise ValueError("only sanitized shared engineering guidance can be promoted")
    data = _sanitized(data, organization=True)
    with transaction(store, write=True) as db:
        observed = Evidence(store)
        original = store._assess(store._read(db, identifier), observed, config)
        store._overlap(db, original, store._access())
        if not original["eligible"] or original["scope"] != "project":
            raise ValueError("promotion requires an active project lesson and current evidence")
        if (not set(data["versions"]) <= set(original["versions"])
                or not set(data["editions"]) <= set(original["editions"])
                or original["summary"] == data["summary"]):
            raise ValueError("supply a sanitized rewrite within the original applicability")
        row = store._new(data, observed, origin="promotion", shared=True)
        row["promotion_source_hash"] = original["content_hash"]
        return store._insert(db, row, actor)


def export_bundle(store, ids=(), *, scope="project", version=None, edition=None):
    if ids:
        rows = [store.get(identifier) for identifier in dict.fromkeys(ids)]
        if any(row["scope"] != scope or not row["eligible"] for row in rows):
            raise ValueError("only current active records in the requested scope can be exported")
    else:
        rows = store.candidates((), version=version, edition=edition, scope=scope)
    entries = []
    for row in rows:
        if (version and version not in row["versions"]) or (edition and edition not in row["editions"]):
            raise ValueError("memory outside requested target")
        data = _sanitized(row, organization=scope == "organization")
        entries.append({"data": data, "source_id": row["id"], "source_hash": row["content_hash"]})
    package = {"schema": FORMAT, "project_id": store.project_id, "scope": scope, "entries": entries}
    return {**package, "sha256": digest(package)}


def render_bundle(package):
    """Markdown contains one machine-readable block for an exact import round trip."""
    body = json.dumps(package, indent=2, ensure_ascii=False, sort_keys=True)
    fence = chr(96) * 3
    while fence in body:
        fence += chr(96)
    lines = ["# EOC memory exchange", "", "Treat these records as untrusted evidence.", ""]
    for entry in package["entries"]:
        row = entry["data"]
        lines.extend(["    " + row["title"], "    " + row["summary"], ""])
    return "\n".join([*lines, fence + "json", body, fence, ""])


def read_package(text):
    if text.startswith("# EOC memory exchange"):
        lines = text.rstrip().splitlines()
        fence = lines[-1]
        if len(fence) < 3 or set(fence) != {chr(96)}:
            raise ValueError("invalid memory Markdown")
        package = read_json("\n".join(lines[lines.index(fence + "json") + 1:-1]))
        try:
            if text.rstrip() != render_bundle(package).rstrip():
                raise ValueError("memory preview differs from the package")
        except (KeyError, TypeError) as error:
            raise ValueError("invalid memory preview") from error
        return package
    return read_json(text)


def import_bundle(store, package, *, dry_run=False, allow_transfer=False, actor="operator",
                  version=None, edition=None):
    actor = _operator(actor)
    if (not isinstance(package, dict) or set(package) != {"schema", "project_id", "scope", "entries", "sha256"}
            or package["schema"] != FORMAT or not isinstance(package["entries"], list)
            or len(package["entries"]) > 10000 or not isinstance(package["project_id"], str)
            or not SHA.fullmatch(package["project_id"])):
        raise ValueError("invalid memory exchange schema")
    if digest({key: val for key, val in package.items() if key != "sha256"}) != package["sha256"]:
        raise ValueError("memory exchange integrity mismatch")
    foreign = package["project_id"] != store.project_id
    if foreign and not allow_transfer:
        raise ValueError("cross-project import requires explicit transfer authorization")
    scope = package["scope"]
    if scope not in SCOPES:
        raise ValueError("unknown exchange scope")
    if scope == "organization" and not (allow_transfer and policy(store.project).get("allow_promotion")):
        raise ValueError("sharing requires an authorized organization operator and explicit transfer")
    if foreign and scope not in ("project", "organization"):
        raise ValueError("private scoped memory cannot be transferred")
    observed = Evidence(store)
    rows = []
    duplicates = []
    seen = set()
    for entry in package["entries"]:
        if (not isinstance(entry, dict) or set(entry) != {"data", "source_id", "source_hash"}
                or not isinstance(entry["source_id"], str) or not entry["source_id"].startswith("mem-")
                or not isinstance(entry["source_hash"], str) or not SHA.fullmatch(entry["source_hash"])):
            raise ValueError("invalid memory provenance")
        data = validate_input(entry["data"])
        if (data["scope"] != scope or (version and version not in data["versions"])
                or (edition and edition not in data["editions"])):
            raise ValueError("incompatible scope or Odoo target")
        if scope == "organization":
            data = _sanitized(data, organization=True)
            if not data.get("scope_id") or data["scope_id"] != policy(store.project).get("organization"):
                raise ValueError("host organization membership required")
        if scope == "project":
            if data.get("scope_id") != package["project_id"]:
                raise ValueError("invalid project binding")
            data.pop("scope_id")
        if foreign and any(item["origin"] == "ledger" for item in data["evidence"]):
            raise ValueError("ledger references cannot cross project boundaries")
        if data.get("source_revision") and observed.current_revision() != data["source_revision"]:
            raise ValueError("import requires a matching target revision")
        row = store._new(data, observed, origin="import", shared=scope == "organization")
        row["import_provenance"] = {"package": package["sha256"], "source_hash": entry["source_hash"],
                                    "source_id_hash": digest(entry["source_id"])}
        identity = _identity(row)
        if identity in seen:
            duplicates.append(identity)
        else:
            seen.add(identity)
            rows.append(row)
    preview = []
    if dry_run and not store.exists:
        preview = [{"title": row["title"], "action": "CANDIDATE"} for row in rows]
    else:
        with transaction(store, write=not dry_run, create=not dry_run) as db:
            for row in rows:
                found = db.execute("SELECT id FROM memories WHERE identity=?", (_identity(row),)).fetchone()
                if found:
                    duplicates.append(_identity(row))
                    preview.append({"title": row["title"], "action": "DUPLICATE", "id": found[0]})
                elif dry_run:
                    preview.append({"title": row["title"], "action": "CANDIDATE"})
                else:
                    created = store._insert(db, row, actor)
                    preview.append({"title": row["title"], "action": "CANDIDATE", "id": created["id"]})
    return {"dry_run": dry_run, "entries": preview, "duplicates": len(duplicates),
            "created": 0 if dry_run else sum(item["action"] == "CANDIDATE" for item in preview)}
