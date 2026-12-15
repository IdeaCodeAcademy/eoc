"""Offline Codex JSONL accounting for Phase 12B.0. No process or provider access."""

import json
import math
from collections import Counter

from eoc.benchmark_metrics import NA, Budget, _number, default_budgets
from eoc.native_validation import MAX_TRACE_BYTES, _unique_object, _valid_uuid

MAX_EVENT_BYTES = 1024 * 1024
MAX_EVENTS = 10000
_TOOLS = ("command_execution", "mcp_tool_call", "file_change", "web_search", "collab_tool_call")
_OTHER = ("agent_message", "reasoning", "todo_list", "error")
_TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")


def _require(condition):
    if not condition:
        raise ValueError("Invalid Codex telemetry.")


def _finite(text):
    value = float(text)
    _require(math.isfinite(value))
    return value


def _events(payload):
    _require(type(payload) in (str, bytes) and len(payload) <= MAX_TRACE_BYTES)
    raw = payload.encode("utf-8") if isinstance(payload, str) else payload
    _require(len(raw) <= MAX_TRACE_BYTES)
    if not raw:
        return
    raw = raw.removesuffix(b"\n")
    _require(raw.count(b"\n") < MAX_EVENTS)
    for line in raw.split(b"\n"):
        _require(len(line) <= MAX_EVENT_BYTES)
        event = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_object,
                           parse_constant=_finite, parse_float=_finite)
        _require(isinstance(event, dict) and type(event.get("type")) is str and event["type"])
        yield event


def _usage(value):
    _require(value is None or isinstance(value, dict))
    source = value or {}
    counts = {k: NA if source.get(k) is None else _number(source[k], integer=True) for k in _TOKENS}
    for subset, total in (("cached_input_tokens", "input_tokens"), ("reasoning_output_tokens", "output_tokens")):
        if counts[subset] != NA:
            _require(counts[total] != NA and counts[subset] <= counts[total])
    if NA not in (counts["input_tokens"], counts["output_tokens"], counts["total_tokens"]):
        _require(counts["input_tokens"] + counts["output_tokens"] == counts["total_tokens"])
    return counts


def _failed(item):
    result = item.get("result")
    return (item.get("status") in ("failed", "declined") or item.get("exit_code") not in (None, 0)
            or bool(item.get("error")) or isinstance(result, dict) and result.get("isError") is True)


def _read(payload, exit_code, timed_out):
    _require(type(timed_out) is bool)
    _require(exit_code is None or type(exit_code) is int and -(2**31) <= exit_code < 2**31)
    started = active = unknown = False
    terminal = None
    usage = _usage(None)
    items = {}
    tools = Counter()
    errors = failed_tools = 0
    for event in _events(payload):
        kind = event["type"]
        if kind == "error":
            errors += 1
            continue
        _require(not terminal)
        if kind == "thread.started":
            _require(not started and _valid_uuid(event.get("thread_id")))
            started = True
        elif kind == "turn.started":
            _require(started and not active)
            active = True
        elif kind in ("turn.completed", "turn.failed"):
            _require(active)
            terminal = kind
            usage = _usage(event.get("usage"))
        elif kind in ("item.started", "item.updated", "item.completed"):
            item = event.get("item")
            _require(active and isinstance(item, dict))
            key, name = item.get("id"), item.get("type")
            _require(type(key) is str and 0 < len(key) <= 256 and type(name) is str and name)
            if key in items:
                previous, closed = items[key]
                _require(not closed and previous == name and kind != "item.started")
            elif name in _TOOLS:
                tools[name] += 1
            elif name not in _OTHER:
                unknown = True
            items[key] = (name, kind == "item.completed")
            if name == "error" and kind == "item.completed":
                errors += 1
            if name in _TOOLS and kind == "item.completed" and _failed(item):
                failed_tools += 1
        else:
            unknown = True

    # Count a dispatch once, even if it fails or the process stops mid-call.
    complete = terminal == "turn.completed"
    unfinished = sum(not closed for _, closed in items.values())
    count = sum(tools.values())
    status = "PASS"
    if timed_out:
        status = "TIMEOUT"
    elif errors or terminal == "turn.failed" or exit_code not in (None, 0):
        status = "FAIL"
    elif not complete or exit_code is None or unknown or unfinished or any(usage[k] == NA for k in _TOKENS[:3]):
        status = "PARTIAL"
    return {
        "status": status, "scope": "Offline trace accounting only", "turn_completed": complete,
        "exit_code": NA if exit_code is None else exit_code, "timed_out": timed_out, "errors": errors,
        "unknown_events": unknown, "unfinished_items": unfinished, "tools": count if terminal and not unknown else NA,
        "observed_tools": count, "tool_types": dict(tools), "failed_tools": failed_tools,
        **usage, "token_source": "provider" if any(v != NA for v in usage.values()) else NA,
        "actual_billed_cost": NA, "api_equivalent_cost": NA, "subscription_usage": NA,
    }


def parse_jsonl(payload, *, exit_code, timed_out=False):
    """Summarize one external invocation. Reject malformed evidence without echoing payloads."""
    try:
        return _read(payload, exit_code, timed_out)
    except (ValueError, RecursionError, OverflowError):
        # Keep decoder details and transcript extracts out of chained exceptions.
        pass
    raise ValueError("Invalid Codex telemetry.")


class RunBudget:
    """Serial, nonrefundable reservations for one arm of one task repetition."""

    def __init__(self, limits):
        self._budget = Budget(limits)
        if not all(self._budget.limits[key] for key in ("seconds", "invocations", "usage", "storage_mb")):
            raise ValueError("A positive time, invocation, usage and workspace budget is required.")

    def reserve(self, *, timeout_s, tools, usage, storage_mb, interventions=0):
        """Each call requests one external start. Every additional start also spends a retry."""
        _number(timeout_s, minimum=1, integer=True)
        _number(usage, minimum=1, integer=True)
        _number(storage_mb, minimum=1, integer=True)
        used = self._budget.used
        return self._budget.consume(
            invocations=1, retries=int(used["invocations"] > 0), seconds=timeout_s,
            usage=usage, tools=tools, interventions=interventions,
            storage_mb=max(0, storage_mb - used["storage_mb"]),
        )

    def snapshot(self):
        return {**self._budget.snapshot(), "scope": "Reserved capacity only", "native_execution": "NOT_RUN"}


def self_check():
    """Run fixture assertions without promoting their counts to benchmark observations."""
    start = (b'{"type":"thread.started","thread_id":"00000000-0000-0000-0000-000000000001"}\n'
             b'{"type":"turn.started"}\n')
    example = (start + b'{"type":"item.completed","item":{"id":"t","type":"command_execution","exit_code":0}}\n'
               b'{"type":"turn.completed","usage":{"input_tokens":3,"cached_input_tokens":1,"output_tokens":2}}')
    parsed = parse_jsonl(example, exit_code=0)
    partial = parse_jsonl(start + b'{"type":"turn.completed"}', exit_code=0)
    budget = RunBudget(dict(default_budgets()["easy"], retries=0))
    attempt = {"timeout_s": 1, "usage": 5, "tools": 1, "storage_mb": 1}
    checks = {
        "event_accounting": parsed["status"] == "PASS" and parsed["tools"] == 1 and parsed["cached_input_tokens"] == 1,
        "missing_usage": partial["status"] == "PARTIAL" and partial["input_tokens"] == NA,
        "failure": parse_jsonl(start + b'{"type":"turn.failed"}', exit_code=1)["status"] == "FAIL",
        "external_timeout": parse_jsonl(start, exit_code=None, timed_out=True)["status"] == "TIMEOUT",
        "finite_budget": budget.reserve(**attempt) and not budget.reserve(**attempt)
                         and budget.snapshot()["exhausted"] == {"retries": 1},
    }
    return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
            "scope": "Offline synthetic checks only", "native_execution": "NOT_RUN", "actual_billed_cost": NA}
