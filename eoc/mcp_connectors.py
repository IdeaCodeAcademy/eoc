"""Host-owned Phase 9 connector definitions and bounded provider data contracts."""

import base64
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from .distribution import resource_root
from .mcp_contract import SENSITIVE, MCPFault, redact
from .rules import valid_path
from .workflow_store import SECRET, digest, utc_now

PIN = "3cd2912ec1fd23193316157c1fa0001226b5cda0"
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}")
OBJECT = re.compile(r"[A-Za-z0-9_.-]{1,96}")
SHA = re.compile(r"[a-f0-9]{40}")
MUTATING = re.compile(
    r"(^|[_.-])(write|create|update|add|save|post|edit|delete|remove|push|merge(?!_request)|"
    r"notify|execute|approve|deploy|run|send|trigger|assign|move|archive|replace|start|stop|close|cancel)([_.-]|$)",
    re.IGNORECASE,
)
REPOSITORIES = {"github", "gitlab"}
COMMON = {"branch", "commit", "file", "issue"}
OPERATIONS = {
    "odoo": {"server", "version", "model", "fields", "modules", "project", "ticket", "criteria", "stages"},
    "github": COMMON | {"repository", "compare", "pull_request", "changed_files", "ci"},
    "gitlab": COMMON | {"project", "merge_request", "diffs", "pipeline", "test_report"},
    "generic_mcp": {"metadata", "status"},
}
TICKET_KEYS = {"ticket_id", "title", "description", "acceptance_criteria", "stage"}
MODEL_KEYS = {"model", "fields", "installed", "version", "permissions", "company_configuration"}
ODOO_KEYS = {
    "ticket": TICKET_KEYS, "criteria": {"ticket_id", "acceptance_criteria"},
    "model": MODEL_KEYS, "fields": {"model", "fields"}, "modules": {"modules"},
    "project": {"project", "name", "stage"}, "stages": {"project", "stages"},
    "version": {"version"}, "server": {"version", "name"},
}
# Connector mappings are installed by a trusted operator, never supplied through tool arguments.
CONFIG_KEYS = {
    "type", "enabled", "read_only", "transport", "command", "args", "url", "mappings", "allowlist",
    "timeout", "limit", "max_bytes", "retries", "token_env", "token_target", "repository", "revision", "branch",
    "paths", "models", "tickets", "projects", "fields", "fixture", "parameters", "columns", "fixed",
}
FIXTURE = resource_root() / "scripts/phase_9_fixture_server.py"


def _require(test, message="Invalid host connector configuration."):
    if not test:
        raise MCPFault("VALIDATION_FAILED", message)


def _strings(items, match, max_items=50):
    return (isinstance(items, list) and len(items) <= max_items and
            all(isinstance(item, str) and match(item) for item in items) and len(set(items)) == len(items))


def _readable_path(path):
    return (len(path) <= 300 and valid_path(path) and all(not part.startswith(".") for part in path.split("/"))
            and not path.lower().endswith((".key", ".pem", ".env", ".db", ".sqlite3", ".log")))


def _endpoint(raw):
    try:
        url = urlsplit(raw)
        _require(url.hostname and not url.username and not url.password and "@" not in url.netloc
                 and not SECRET.search(raw) and not SENSITIVE.search(raw)
                 and not url.fragment and not url.query and url.port != 0 and "\\" not in raw
                 and all(32 < ord(char) < 127 for char in raw))
        _require(url.scheme == "https" or (url.scheme == "http" and url.hostname in {"127.0.0.1", "::1"}))
    except ValueError as exc:
        raise MCPFault("VALIDATION_FAILED", "Invalid connector endpoint.") from exc


def _validate_mapping(spec):
    mappings = spec["mappings"]
    _require(isinstance(mappings, dict) and mappings.keys() <= OPERATIONS[spec["type"]])
    _require(_strings(spec["allowlist"], NAME.fullmatch))
    for tool in mappings.values():
        _require(isinstance(tool, str) and NAME.fullmatch(tool) and not MUTATING.search(tool))
    _require(set(spec["allowlist"]) <= set(mappings.values()), "Every allowed tool needs a reviewed mapping.")
    for kind in ("parameters", "columns", "fixed"):
        overrides = spec.get(kind, {})
        _require(isinstance(overrides, dict) and overrides.keys() <= mappings.keys())
        for values in overrides.values():
            _require(isinstance(values, dict) and len(values) <= 24)
            for key, value in values.items():
                _require(isinstance(key, str) and NAME.fullmatch(key))
                _require(isinstance(value, str) and NAME.fullmatch(value) and not SECRET.search(value))
                if kind == "fixed":
                    _require(value in {"get", "read", "list", "get_files", "get_status", "get_diff", "get_checks"})
    for key in ("paths", "models", "tickets", "projects"):
        _require(_strings(spec.get(key, []), _readable_path if key == "paths" else OBJECT.fullmatch))
    fields = spec.get("fields", {})
    _require(isinstance(fields, dict) and fields.keys() <= mappings.keys())
    for operation, names in fields.items():
        _require(spec["type"] == "odoo" and _strings(names, NAME.fullmatch)
                 and names and set(names) <= ODOO_KEYS[operation])
    for model in spec.get("models", []):
        _require(not model.casefold().startswith(("hr.", "payroll.", "res.users", "res.partner")))
    if spec["enabled"] and spec["type"] in REPOSITORIES:
        repository = spec.get("repository")
        _require(isinstance(repository, str) and valid_path(repository)
                 and 2 <= len(repository.split("/")) <= (2 if spec["type"] == "github" else 10)
                 and all(OBJECT.fullmatch(item) for item in repository.split("/")))
        _require(isinstance(spec.get("branch"), str) and valid_path(spec["branch"])
                 and all(OBJECT.fullmatch(item) for item in spec["branch"].split("/")))
        _require(isinstance(spec.get("revision"), str) and SHA.fullmatch(spec["revision"]))
        if repository.lower() == "odoo/odoo":
            _require(spec["revision"] == PIN, "The public Odoo source pin must remain unchanged.")


def validate_connectors(raw):
    """Check the complete named registry without contacting hosts or resolving environment secrets."""
    _require(isinstance(raw, dict) and len(raw) <= 32)
    result = {}
    references = set()
    for name, values in raw.items():
        _require(isinstance(name, str) and NAME.fullmatch(name))
        _require(isinstance(values, dict) and values.keys() <= CONFIG_KEYS)
        spec = {"read_only": True, "enabled": False, "allowlist": [], "mappings": {}, "timeout": 8,
                "limit": 10, "max_bytes": 65536, "retries": 0, "fixture": False, **values}
        _require(isinstance(spec.get("type"), str) and spec["type"] in OPERATIONS)
        _require(type(spec["enabled"]) is bool and type(spec["fixture"]) is bool and spec["read_only"] is True)
        for key, low, high in (("limit", 1, 100), ("max_bytes", 256, 1048576), ("retries", 0, 2)):
            _require(type(spec[key]) is int and low <= spec[key] <= high)
        _require(type(spec["timeout"]) in (float, int) and 0.05 <= spec["timeout"] <= 60)
        spec.setdefault("transport", "streamable-http")
        _require(spec["transport"] in ("streamable-http", "stdio"))
        _validate_mapping(spec)
        if "token_env" in spec:
            ref = spec["token_env"]
            _require(isinstance(ref, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{1,80}", ref)
                     and ref != "EOC_MCP_HTTP_TOKEN" and ref not in references and not spec["fixture"])
            references.add(ref)
        if spec["transport"] == "streamable-http":
            _require(not spec.keys() & {"command", "args", "token_target"})
            if spec["enabled"] or "url" in spec:
                _require(isinstance(spec.get("url"), str))
                _endpoint(spec["url"])
                if spec["fixture"]:
                    _require(urlsplit(spec["url"]).hostname in {"127.0.0.1", "::1"})
        else:
            _require("url" not in spec)
            if spec["enabled"] or "command" in spec:
                cmd = spec.get("command")
                _require(isinstance(cmd, str) and Path(cmd).is_absolute() and not SECRET.search(cmd))
                _require(Path(cmd).name not in {"sh", "bash", "dash", "zsh", "env", "cmd", "powershell", "npx", "uvx"})
                args = spec.get("args", [])
                _require(isinstance(args, list) and len(args) <= 32)
                _require(all(isinstance(v, str) and len(v) <= 1024 and not SECRET.search(v) and "\x00" not in v
                             and not re.search(r"(?i)(?:--(?:token|password|secret|api[-_]key)=|bearer\s|://[^/]*@)", v)
                             and v not in ("-c", "-e", "--eval", "--command", "--token", "--password") for v in args))
                if str(FIXTURE) in args:
                    _require(spec["fixture"])
            if "token_target" in spec:
                _require("token_env" in spec and isinstance(spec["token_target"], str)
                         and not spec["token_target"].startswith(("PYTHON", "PATH", "LD_", "DYLD_", "EOC_MCP_HTTP_"))
                         and re.fullmatch("[A-Z][A-Z0-9_]{1,80}(TOKEN|KEY)", spec["token_target"]))
        result[name] = spec
    return result


def connector_info(connectors):
    """Safe local status. Enabled is not evidence of reachability."""
    return [{"name": name, "provider": spec["type"], "transport": spec["transport"],
             "enabled": spec["enabled"], "fixture": spec["fixture"], "read_only": True,
             "status": "CONFIGURED" if spec["enabled"] else "DISABLED",
             "operations": sorted(op for op, tool in spec["mappings"].items() if tool in spec["allowlist"])}
            for name, spec in sorted(validate_connectors(connectors).items())]


def _authorized(condition):
    if not condition:
        raise MCPFault("PERMISSION_DENIED", "The requested target is outside the connector grant.")


def _odoo_arguments(spec, operation, args):
    allowed = {"ticket": "ticket_id", "criteria": "ticket_id", "model": "model",
               "fields": "model", "project": "project", "stages": "project"}.get(operation)
    _require(args.keys() == ({allowed} if allowed else set()), "Invalid metadata selectors.")
    if allowed:
        group = {"ticket_id": "tickets", "project": "projects", "model": "models"}[allowed]
        _authorized(args[allowed] in spec.get(group, []))
    fields = spec.get("fields", {}).get(operation, sorted(ODOO_KEYS[operation]))
    return {**args, "fields": fields, "limit": spec["limit"]}


def _repository_arguments(spec, operation, args):
    key = {"file": "path", "issue": "number", "pull_request": "number", "merge_request": "number",
           "changed_files": "number", "diffs": "number", "pipeline": "number", "test_report": "number",
           "compare": "base"}.get(operation)
    _require(args.keys() == ({key} if key else set()), "Invalid repository selectors.")
    if key == "path":
        _authorized(args[key] in spec.get("paths", []))
    if key == "number":
        _require(type(args[key]) is int and 1 <= args[key] <= 2147483647)
    if key == "base":
        _require(isinstance(args[key], str) and SHA.fullmatch(args[key]))
    return {**args, "repository": spec["repository"], "branch": spec["branch"],
            "revision": spec["revision"], "limit": spec["limit"]}


def request_arguments(spec, operation, args):
    """Translate a narrow logical operation into the operator-reviewed server parameter layout."""
    _require(isinstance(args, dict) and isinstance(operation, str))
    provider = spec["type"]
    if operation not in OPERATIONS[provider]:
        raise MCPFault("UNSUPPORTED_CAPABILITY", "No such read operation for this provider.")
    _authorized(operation in spec["mappings"] and spec["mappings"][operation] in spec["allowlist"])
    if provider == "odoo":
        selected = _odoo_arguments(spec, operation, args)
    elif provider in REPOSITORIES:
        selected = _repository_arguments(spec, operation, args)
    else:
        _require(not args)
        selected = {}
    parameters = spec.get("parameters", {}).get(operation)
    if parameters is None:
        return selected
    if provider == "github":
        selected["owner"], selected["repo"] = spec["repository"].split("/")
    _require(set(parameters.values()) <= selected.keys())
    _require(set(args) <= set(parameters.values()))
    if provider in REPOSITORIES:
        _require("repository" in parameters.values() or {"owner", "repo"} <= set(parameters.values()))
        if operation in ("file", "commit", "compare"):
            _require("revision" in parameters.values())
    if provider == "odoo":
        _require({"limit", "fields"} <= set(parameters.values()))
    fixed = spec.get("fixed", {}).get(operation, {})
    _require(not fixed.keys() & parameters.keys())
    return {**{key: selected[source] for key, source in parameters.items()}, **fixed}


def _repository_data(spec, operation, args, raw):
    if not raw:
        raise MCPFault("MISSING_EVIDENCE")
    supplied = raw.get("repository")
    if supplied and isinstance(supplied, str):
        _authorized(supplied == spec["repository"])
    revision = raw.get("revision") or (raw.get("commit_id") if operation == "file" else None)
    if operation == "commit":
        revision = revision or raw.get("sha") or raw.get("id")
    if revision is not None and revision != spec["revision"]:
        raise MCPFault("STALE_EVIDENCE", "Returned repository revision differs from the host pin.")
    data = {"repository": spec["repository"], "branch": spec["branch"], "revision": spec["revision"],
            "revision_evidence": "RETURNED" if revision else "REQUESTED_ONLY"}
    if operation == "file":
        _authorized(raw.get("path", raw.get("file_path", args["path"])) == args["path"])
        content = raw.get("content")
        _require(isinstance(content, str), "The file response needs a supported text or base64 body.")
        if raw.get("encoding") == "base64":
            try:
                content = base64.b64decode("".join(content.split()), validate=True).decode("utf-8")
            except (ValueError, UnicodeError) as exc:
                raise MCPFault("VALIDATION_FAILED", "Invalid repository file encoding.") from exc
        data.update(path=args["path"], content=content, content_sha256=hashlib.sha256(content.encode()).hexdigest())
    for key in ("title", "description", "status", "state", "number", "changes", "files", "branches", "commits",
                "tests", "diff", "conclusion", "sha", "id", "name"):
        if key in raw:
            data[key] = raw[key]
    if "number" in args and "number" in data:
        _authorized(str(data["number"]) == str(args["number"]))
    if len(data) == 4 and not supplied and not revision:
        raise MCPFault("MISSING_EVIDENCE")
    return data


def normalize_result(spec, name, operation, args, raw, *, secrets=()):
    """Limit retained columns and compute provenance only after secret screening."""
    _require(isinstance(raw, dict), "Expected an object-shaped tool result.")
    columns = spec.get("columns", {}).get(operation)
    if columns is not None:
        raw = {canonical: raw[source] for canonical, source in columns.items() if source in raw}
    if spec["type"] in REPOSITORIES:
        data = _repository_data(spec, operation, args, raw)
    elif spec["type"] == "odoo":
        names = spec.get("fields", {}).get(operation, sorted(ODOO_KEYS[operation]))
        data = {key: raw[key] for key in names if key in raw}
        for key, selector in args.items():
            _authorized(data.get(key) == selector)
        if not data or any(isinstance(v, dict) or (isinstance(v, list) and not all(isinstance(s, str) for s in v))
                           for v in data.values()):
            raise MCPFault("VALIDATION_FAILED", "Unexpected Odoo metadata shape.")
    else:
        data = {key: raw[key] for key in ("name", "status", "version") if key in raw}
    if not data:
        raise MCPFault("MISSING_EVIDENCE", "No approved fields were returned.")
    if any(isinstance(val, list) and len(val) > spec["limit"] for val in data.values()):
        raise MCPFault("RESULT_TOO_LARGE", "Connector record limit exceeded.")
    safe = redact(data, secrets=secrets)
    if len(json.dumps(safe, ensure_ascii=False).encode()) > spec["max_bytes"]:
        raise MCPFault("RESULT_TOO_LARGE", "Connector response exceeds its byte limit.")
    return {"connector": name, "provider": spec["type"], "tool": spec["mappings"][operation],
            "operation": operation, "trust": "UNTRUSTED_DATA", "fixture": spec["fixture"],
            "sha256": digest(safe), "fetched_at": utc_now(), "data": safe}


def compare_odoo(project, model_result):
    """Compare runtime metadata to scoped Phase 3 field declarations, without reading bodies."""
    from .source_index import entities, status

    _require(model_result["provider"] == "odoo" and model_result["operation"] == "model"
             and model_result["sha256"] == digest(model_result["data"]))
    data = model_result["data"]
    _require(isinstance(data.get("fields"), list) and isinstance(data.get("model"), str))
    state = status(project)["state"]
    declared = entities(project, kinds="model", name=data["model"]) if state == "CURRENT" else []
    static = {item["name"] for item in entities(project, kinds="field", model=data["model"])} if declared else set()
    runtime = set(data["fields"])
    return {"index": state, "source_model": bool(declared) if state == "CURRENT" else "UNKNOWN",
            "runtime_model": data["model"], "runtime_version": data.get("version", "UNKNOWN"),
            "static_version": project.version, "installed": data.get("installed", "UNKNOWN"),
            "permissions": data.get("permissions", "UNKNOWN"),
            "company_configuration": data.get("company_configuration", "UNKNOWN"),
            "fixture": model_result["fixture"], "scope": "Partial metadata only. Absence does not establish removal.",
            "both": sorted(static & runtime), "runtime_not_seen_in_source": sorted(runtime - static) if declared else [],
            "static_fields_outside_sample": len(static - runtime)}


def compare_repository(project, file_result, source):
    """Bind a file observation to a named, authorized Phase 3 source without installing remote files."""
    from .source_index import _snapshot, status

    _require(file_result["provider"] in REPOSITORIES and file_result["operation"] == "file"
             and file_result["sha256"] == digest(file_result["data"]))
    data = file_result["data"]
    target = next((s for s in project.sources if s.name == source), None)
    _authorized(target is not None)
    state = status(project)["state"]
    same_revision = bool(target.revision and target.revision == data["revision"])
    record = None
    if state == "CURRENT":
        with _snapshot(project) as (db, _):
            record = db.execute("SELECT fingerprint FROM files WHERE source=? AND path=?",
                                (source, data["path"])).fetchone()
    return {"index": state, "source": source, "fixture": file_result["fixture"], "path": data["path"],
            "observed_pin": data["revision_evidence"], "same_revision": same_revision if target.revision else "UNKNOWN",
            "same_content": record[0] == data["content_sha256"] if record and record[0] else "UNKNOWN"}

