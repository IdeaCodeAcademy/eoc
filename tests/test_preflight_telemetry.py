"""Only synthetic in-memory JSONL. No CLI, network, credentials or workspace needed."""

import json
import unittest
from unittest.mock import patch

from benchmarks.preflight import telemetry
from eoc.benchmark_metrics import NA, default_budgets

THREAD = "00000000-0000-0000-0000-000000000002"
START = ({"type": "thread.started", "thread_id": THREAD}, {"type": "turn.started"})
USAGE = {"input_tokens": 30, "cached_input_tokens": 20, "output_tokens": 7}
DONE = {"type": "turn.completed", "usage": USAGE}
REQUEST = {"timeout_s": 10, "tools": 2, "usage": 20, "storage_mb": 5}


def lines(*events):
    return "\r\n".join(map(json.dumps, events)) + "\r\n"


def item(name, kind="completed", key="t", **fields):
    return {"type": "item." + kind, "item": {"id": key, "type": name, **fields}}


def read(*events):
    return telemetry.parse_jsonl(lines(*START, *events), exit_code=0)


class TraceAccounting(unittest.TestCase):
    def test_only_aggregate_counts_leave_parser(self):
        event = item("agent_message", text="private")
        called = item("mcp_tool_call", key="private", server="private", tool="private",
                      arguments={"private": True}, result={"text": "private"})
        finish = {"type": "turn.completed", "usage": {**USAGE, "reasoning_output_tokens": 2,
                  "total_tokens": 37, "private": 50, "actual_billed_cost": 99}}
        result = telemetry.parse_jsonl(lines(*START, event, called, finish).encode(), exit_code=0)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["total_tokens"], 37)
        self.assertEqual(result["reasoning_output_tokens"], 2)
        self.assertEqual(result["token_source"], "provider")
        self.assertEqual(result["tools"], 1)
        for key in ("actual_billed_cost", "api_equivalent_cost", "subscription_usage"):
            self.assertEqual(result[key], NA)
        for private in ("private", THREAD, "arguments", "agent_message", "server"):
            self.assertNotIn(private, json.dumps(result))

    def test_tool_lifecycle_and_failed_calls_count_once(self):
        result = read(item("command_execution", "started"), item("command_execution", "updated"),
                      item("command_execution", exit_code=2, status="failed"),
                      item("mcp_tool_call", key="m", result={"isError": True}),
                      item("file_change", key="f", status="declined"),
                      item("web_search", key="w"), item("collab_tool_call", key="c"),
                      item("reasoning", key="r"), item("todo_list", key="i"), DONE)
        self.assertEqual((result["tools"], result["failed_tools"]), (5, 3))
        self.assertEqual(result["tool_types"]["command_execution"], 1)
        self.assertTrue(result["turn_completed"])

    def test_measured_zero_and_missing_values(self):
        result = read({"type": "turn.completed", "usage": dict.fromkeys(USAGE, 0)})
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["cached_input_tokens"], 0)
        self.assertEqual(result["tools"], 0)
        for usage in (None, {}, {"input_tokens": None}, {"input_tokens": 9, "output_tokens": 0}):
            result = read({"type": "turn.completed", "usage": usage})
            self.assertEqual(result["status"], "PARTIAL")
            self.assertEqual(result["cached_input_tokens"], NA)
            self.assertEqual(result["output_tokens"], (usage or {}).get("output_tokens", NA))
        self.assertEqual(read({"type": "turn.completed"})["token_source"], NA)

    def test_invalid_counts_are_rejected(self):
        for extra in ({"cached_input_tokens": 31}, {"cached_input_tokens": -1}, {"cached_input_tokens": False},
                      {"input_tokens": None}, {"input_tokens": 10**16}, {"input_tokens": "30"},
                      {"output_tokens": 2.0}, {"reasoning_output_tokens": 8}, {"total_tokens": 57}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                read({"type": "turn.completed", "usage": {**USAGE, **extra}})

    def test_duplicate_or_out_of_order_messages_are_rejected(self):
        call = item("command_execution")
        for events in ((DONE, DONE), START, (START[1],), (DONE, call), (call, call),
                       (item("command_execution", "started"), item("mcp_tool_call")),
                       (item("web_search", "started"), item("web_search", "started"))):
            with self.subTest(events=events), self.assertRaises(ValueError):
                read(*events)
        with self.assertRaises(ValueError):
            telemetry.parse_jsonl(lines(DONE), exit_code=0)
        with self.assertRaises(ValueError):
            telemetry.parse_jsonl(lines({"type": "thread.started", "thread_id": False}), exit_code=0)

    def test_decode_errors_and_unknown_fields_never_echo_raw_content(self):
        for malformed in ('{"private":', b'\xff', '{"private":NaN}', '{"private":1e9999}',
                          '{"type":"private","type":"error"}', '["private"]', '\n', "{" * 10000,
                          '{"type":"error","nested":{"private":0,"private":1}}'):
            with self.assertRaisesRegex(ValueError, "^Invalid Codex telemetry.$") as error:
                telemetry.parse_jsonl(malformed, exit_code=0)
            self.assertIsNone(error.exception.__context__)
        for event in ({"type": "private"}, item("private")):
            summary = read(event, DONE)
            self.assertEqual(summary["status"], "PARTIAL")
            self.assertEqual(summary["tools"], NA)
            self.assertNotIn("private", json.dumps(summary))

    def test_trace_limits(self):
        for limit in ("MAX_TRACE_BYTES", "MAX_EVENT_BYTES", "MAX_EVENTS"):
            with self.subTest(limit=limit), patch.object(telemetry, limit, 2), self.assertRaises(ValueError):
                read(DONE)

    def test_failed_process_and_failed_turn_override_completed_evidence(self):
        raw = lines(*START, DONE)
        result = telemetry.parse_jsonl(raw, exit_code=3)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["input_tokens"], 30)
        self.assertEqual(telemetry.parse_jsonl(raw, exit_code=None)["status"], "PARTIAL")
        self.assertEqual(telemetry.parse_jsonl(raw, exit_code=1, timed_out=True)["status"], "TIMEOUT")
        for events in (({"type": "turn.failed", "error": {"message": "private"}},),
                       ({"type": "error", "message": "private"}, DONE), (item("error", text="private"), DONE)):
            failed = read(*events)
            self.assertEqual(failed["status"], "FAIL")
            self.assertNotIn("private", json.dumps(failed))

    def test_interrupted_tools_are_observations_only(self):
        raw = lines(*START, item("command_execution", "started"))
        result = telemetry.parse_jsonl(raw, exit_code=None, timed_out=True)
        self.assertEqual(result["observed_tools"], 1)
        self.assertEqual(result["unfinished_items"], 1)
        self.assertEqual(result["tools"], NA)
        self.assertEqual(result["input_tokens"], NA)
        self.assertEqual(telemetry.parse_jsonl("", exit_code=2)["status"], "FAIL")
        self.assertEqual(telemetry.parse_jsonl("", exit_code=0)["status"], "PARTIAL")

    def test_exit_metadata_must_be_typed(self):
        for code, expired in ((False, False), ("0", False), (0, 1), (0, None), (2**32, True)):
            with self.assertRaises(ValueError):
                telemetry.parse_jsonl("", exit_code=code, timed_out=expired)


class PreflightReservations(unittest.TestCase):
    def test_external_starts_charge_retries_and_workspace_peak(self):
        caps = default_budgets()["easy"]
        budget = telemetry.RunBudget(caps)
        self.assertTrue(budget.reserve(**REQUEST))
        self.assertTrue(budget.reserve(**dict(REQUEST, storage_mb=3)))
        used = budget.snapshot()["used"]
        self.assertEqual(used, {"invocations": 2, "retries": 1, "tools": 4, "usage": 40,
                                "seconds": 20, "storage_mb": 5, "interventions": 0})
        self.assertFalse(budget.reserve(**REQUEST))
        self.assertEqual(budget.snapshot()["exhausted"], {"invocations": 3, "retries": 2})
        self.assertEqual(budget.snapshot()["used"], used)

    def test_every_cap_is_independently_binding(self):
        for key, ceiling in (("seconds", 19), ("invocations", 1), ("retries", 0),
                             ("usage", 39), ("tools", 3), ("interventions", 0), ("storage_mb", 5)):
            limits = {**default_budgets()["easy"], key: ceiling}
            with self.subTest(key=key):
                budget = telemetry.RunBudget(limits)
                self.assertTrue(budget.reserve(**REQUEST))
                self.assertFalse(budget.reserve(**dict(REQUEST, interventions=1, storage_mb=6)))
                snapshot = budget.snapshot()
                self.assertEqual(snapshot["exhausted"], {key: ceiling + 1})
                self.assertEqual(snapshot["status"], "TIMEOUT" if key == "seconds" else "BUDGET_EXHAUSTED")
                self.assertEqual(snapshot["used"]["invocations"], 1)
                self.assertFalse(budget.reserve(**REQUEST))

    def test_missing_or_unbounded_limits_fail_closed(self):
        limits = default_budgets()["easy"]
        for field in ("invocations", "usage", "seconds", "storage_mb"):
            with self.assertRaises(ValueError):
                telemetry.RunBudget({**limits, field: 0})
        for key, value in (("timeout_s", 0), ("timeout_s", float("inf")), ("usage", None),
                           ("tools", False), ("storage_mb", -1), ("interventions", 0.5)):
            budget = telemetry.RunBudget(limits)
            with self.assertRaises(ValueError):
                budget.reserve(**{**REQUEST, key: value})
            self.assertEqual(budget.snapshot()["used"]["invocations"], 0)

    def test_offline_receipt_contains_no_native_claims_or_fixture_usage(self):
        result = telemetry.self_check()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["native_execution"], "NOT_RUN")
        self.assertTrue(all(result["checks"].values()))
        self.assertNotIn("input_tokens", json.dumps(result, allow_nan=False))
