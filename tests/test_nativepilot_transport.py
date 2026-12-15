"""Replay minimal synthetic notifications without a process, login or network."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.nativepilot import run, transport


def event(method, **params):
    if not method.startswith("turn/"):
        params.setdefault("turnId", "turn")
    return {"method": method, "params": {"threadId": "local", **params}}


def counters(inputs=10, outputs=3, cached=4):
    return event("thread/tokenUsage/updated", tokenUsage={"total": {
        "inputTokens": inputs, "outputTokens": outputs, "cachedInputTokens": cached,
        "reasoningOutputTokens": 1, "totalTokens": inputs + outputs}})


def done(status="completed"):
    return event("turn/completed", turn={"id": "turn", "status": status})


def answer():
    return event("item/completed", item={"id": "answer", "type": "agentMessage",
                                         "text": "An answer", "phase": "final_answer"})


class Local:
    def __init__(self, items):
        self.proc = SimpleNamespace(poll=lambda: None)
        self.items, self.sent = iter(items), []

    def send(self, method, params):
        self.sent.append(method)

    def rpc(self, method, params, callback):
        self.send(method, params)
        callback(event("turn/started", turn={"id": "turn", "status": "inProgress"}))
        return {"turn": {"id": "turn"}}

    def next(self, deadline):
        self.monitor()
        return next(self.items)


class Telemetry(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name).resolve() / "workspace"
        self.work.mkdir()
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("offline")))

    def play(self, *events, **limits):
        server = Local(events)
        row = {}
        budget = {"usage": 20, "tools": 3, "seconds": 10, "storage_mb": 1, **limits}
        text = transport.execute(server, "local", "example", budget, row, self.work)
        self.assertIsNone(server.monitor)
        self.assertEqual(server.sent[0], "turn/start")
        self.assertEqual(server.sent.count("turn/start"), 1)
        self.assertEqual("turn/interrupt" in server.sent, row["interrupt_requested"])
        return row, text

    def test_cumulative_usage_and_tool_deduplication(self):
        item = {"type": "commandExecution", "id": "t"}
        row, text = self.play(event("item/started", item=item), counters(),
                              event("item/completed", item={**item, "exitCode": 2}), counters(17),
                              answer(), done())
        self.assertEqual((row["status"], text), ("COMPLETED", "An answer"))
        self.assertEqual((row["tools"], row["failed_tools"]), (1, 1))
        self.assertEqual((row["input_tokens"], row["cached_input_tokens"], row["output_tokens"]), (17, 4, 3))
        self.assertNotIn(text, str(row))

    def test_fail_and_missing(self):
        self.assertEqual(self.play(answer(), done())[0]["status"], "BLOCKED")
        self.assertEqual(self.play(counters(), done())[0]["status"], "FAIL")
        self.assertEqual(self.play(counters(), done("failed"))[0]["status"], "FAIL")

    def test_invalid_usage(self):
        for event_ in (counters(cached=11), counters(inputs=True), counters(outputs=-1)):
            row, _ = self.play(event_)
            self.assertEqual(row["reason"], "invalid_usage")
            self.assertTrue(row["interrupt_requested"])

    def test_usage_and_tools_stop_observed_overage(self):
        for item in (counters(inputs=18), event("item/started", item={"type": "fileChange", "id": "t"})):
            row, _ = self.play(item, tools=0)
            self.assertEqual(row["status"], "BUDGET_EXHAUSTED")
            self.assertTrue(row["interrupt_requested"])
            self.assertIsNone(row["tools"])

    def test_storage_and_deadline(self):
        (self.work / "payload").write_text("x")
        self.assertEqual(self.play(done(), storage_mb=0)[0]["reason"], "storage_cap")
        self.assertEqual(self.play(done(), seconds=0)[0]["status"], "TIMEOUT")

    def test_reroute_and_unexpected_tools(self):
        for item in (event("model/rerouted"), event("item/started", item={"type": "webSearch", "id": "s"}),
                     event("item/started", threadId="other", item={})):
            row, _ = self.play(item)
            self.assertEqual(row["status"], "BLOCKED")
            self.assertTrue(row["interrupt_requested"])

    @unittest.skipUnless((run.controller.ROOT / "benchmarks/freeze.json").is_file(), "Private operator bundle")
    def test_same_prompt_and_schedule(self):
        config, tasks = run.prepare()
        self.assertEqual(len(config["order"]), 20)
        for a, b in zip(config["order"][::2], config["order"][1::2], strict=True):
            self.assertEqual({a["condition"], b["condition"]}, {"A", "B"})
            self.assertEqual({**a, "condition": b["condition"]}, b)
            task = tasks[a["task_id"]]
            self.assertEqual(task["split"], "validation")
            self.assertNotIn("EOC", run.prompt(task))
            self.assertEqual(run.digest(run.prompt(task)), config["prompts"][task["id"]])
