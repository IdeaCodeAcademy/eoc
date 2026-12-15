"""Shared MCP contracts without an SDK dependency. Only the host constructs a scope."""

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .workflow_store import PRIVATE_PATH, SECRET, SENSITIVE_KEY

SDK = "1.30.0"
PROTOCOL = "2025-11-25"
PROFILES = ("minimal", "developer", "business_analyst", "qa", "administration", "custom")
OPERATIONS = ("READ_ONLY", "LOCAL_ARTIFACT", "LOCAL_MUTATION", "EXTERNAL_READ",
              "EXTERNAL_WRITE", "TEST_EXECUTION", "DEPLOYMENT")
CAPS = frozenset({"knowledge_read", "source_read", "source_discovery", "workflow_read",
                  "quality_read", "memory_read", "memory_review", "test_read", "connector_read", "external_read"})
ERRORS = {
    "VALIDATION_FAILED": "Check the input and result contract.",
    "PERMISSION_DENIED": "Access is outside the active project, role or profile.",
    "UNSUPPORTED_CAPABILITY": "The operation is not available on this host.",
    "MISSING_CONFIGURATION": "An operator must configure this capability first.",
    "MISSING_EVIDENCE": "No matching authorized evidence was found.",
    "STALE_EVIDENCE": "Recheck the target and refresh the evidence outside MCP.",
    "APPROVAL_REQUIRED": "A separate human decision is required.",
    "TIMEOUT": "The request exceeded its deadline.",
    "CONNECTOR_UNAVAILABLE": "The configured peer could not complete the request.",
    "RESULT_TOO_LARGE": "Narrow the request or reduce its page size.",
    "INTERNAL_ERROR": "The service could not safely complete the request.",
}


class MCPFault(ValueError):
    def __init__(self, code, message=None):
        self.code = code
        self.message = message or ERRORS.get(code, ERRORS["INTERNAL_ERROR"])
        super().__init__(self.message)


@dataclass(frozen=True)
class Host:
    root: Path
    project: Path
    profile: str = "minimal"
    version: str = "20.0"
    edition: str = "community"
    source_config: str | None = None
    revision: str | None = None
    agent: str | None = None
    capabilities: frozenset[str] = frozenset({"knowledge_read"})
    timeout: float = 15.0
    limit: int = 25
    connectors: dict = field(default_factory=dict, repr=False)
    organization_memory: bool = False
    custom_tools: tuple[str, ...] = ()
    max_bytes: int = 98304
    audit: bool = False
    transport: str = "stdio"
    version_tools: bool = False
    community_revision: str | None = None
    target_known: bool = True
    migration_config: str | None = field(default=None, repr=False)
    migration_digest: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Tool:
    description: str
    capability: str
    schema: dict
    paginated: bool = False


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


SENSITIVE = re.compile(
    r"(?i)(?:\b(?:bearer|basic)\s+\S+|(?:password|passwd|secret|api[_ -]?key|(?:access[_ -]?)?token|"
    r"""authorization|cookie|session[_ -]?id|customer[_ -]?(?:name|phone|address|email))['"]?\s*[:=]\s*[^\n,;]+"""
    r"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\beyJ[\w-]+\.[\w-]+\.[\w-]+"
    r"|\b(?:gh[pousr]_|github_pat_|glpat-|sk-(?:proj-)?|xox[baprs]-)[a-z0-9_-]{6,}"
    r"|[a-z]+://[^/\s]*@|(?<!\w)\+\d[\d ()-]{8,}\d|Traceback \(most recent call last\)"
    r"|(?:^|[\s'\"=(])(?:[a-z]:[\\/]|/(?:root|opt|srv|workspace|data|app|usr|run|private|tmp|home|Users|Applications|Volumes|var|etc|mnt)/)\S*)"
)
KEY = re.compile(
    r"(?i)(?:token|password|passwd|secret|cookie|authorization|api[_-]?key|private[_-]?key|credentials?|"
    r"customer[_-]?(?:name|phone|address|email))$"
)


def redact(value, secrets=()):
    """Bound traversal. Never interpolate raw diagnostic strings into errors."""
    private = tuple(item for item in secrets if isinstance(item, str) and item)
    count = 0

    def visit(obj, depth):
        nonlocal count
        count += 1
        if depth > 32 or count > 50000:
            raise MCPFault("RESULT_TOO_LARGE")
        if obj is None or type(obj) in (int, bool) or (type(obj) is float and math.isfinite(obj)):
            return obj
        if isinstance(obj, str):
            if len(obj) > 524288:
                raise MCPFault("RESULT_TOO_LARGE")
            for literal in private:
                obj = obj.replace(literal, "[REDACTED]")
            if SECRET.search(obj) or PRIVATE_PATH.search(obj) or SENSITIVE.search(obj):
                return "[REDACTED]"
            return obj
        if isinstance(obj, (tuple, list)):
            return [visit(item, depth + 1) for item in obj]
        if isinstance(obj, dict):
            result = {}
            for key, item in obj.items():
                if not isinstance(key, str):
                    raise MCPFault("VALIDATION_FAILED")
                safe = visit(key, depth + 1)
                result[safe] = ("[REDACTED]" if KEY.search(key) or SENSITIVE_KEY.fullmatch(key)
                                else visit(item, depth + 1))
            return result
        raise MCPFault("VALIDATION_FAILED")

    return visit(value, 0)


def validate(value, schema):
    """Validate the closed, reference-free JSON Schema subset used by the EOC catalog."""
    types = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}
    allowed = schema["type"]
    if isinstance(allowed, str):
        allowed = [allowed]
    if (type(value) not in [types.get(t) for t in allowed] or ("enum" in schema and value not in schema["enum"])
            or ("const" in schema and value != schema["const"])):
        raise MCPFault("VALIDATION_FAILED")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        if (set(schema.get("required", ())) - value.keys()
                or (schema.get("additionalProperties") is False and value.keys() - properties.keys())):
            raise MCPFault("VALIDATION_FAILED")
        for key in properties.keys() & value.keys():
            validate(value[key], properties[key])
    elif isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 10000):
            raise MCPFault("VALIDATION_FAILED")
        if "items" in schema:
            for item in value:
                validate(item, schema["items"])
    elif isinstance(value, str):
        if (not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 65536)
                or ("pattern" in schema and not re.fullmatch(schema["pattern"], value))
                or (schema.get("minLength") and not value.strip())):
            raise MCPFault("VALIDATION_FAILED")
    elif type(value) is int and not schema.get("minimum", -2**63) <= value <= schema.get("maximum", 2**63-1):
        raise MCPFault("VALIDATION_FAILED")

