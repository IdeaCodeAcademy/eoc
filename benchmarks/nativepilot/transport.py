"""Narrow native Codex transport for one isolated, subscription-backed study turn."""

import json
import os
import queue
import signal
import subprocess
import threading
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from eoc.runtime_environment import require

from .profile import EFFORT, MODEL

TOOLS = {"commandExecution", "fileChange", "mcpToolCall", "dynamicToolCall", "collabAgentToolCall",
         "webSearch", "imageView", "imageGeneration", "sleep"}
USAGE = {"input_tokens": "inputTokens", "cached_input_tokens": "cachedInputTokens",
         "output_tokens": "outputTokens", "reasoning_output_tokens": "reasoningOutputTokens"}


class Stop(ValueError):
    """A scoped stopping condition with a fixed reason code."""


def check_limits(result):
    window = result["rateLimits"]
    used = window["primary"]["usedPercent"]
    require(result.get("ordinaryUsageAllowed") is True and type(used) in (int, float) and 0 <= used <= 100
            and not window.get("spendControlReached") and not window.get("rateLimitReachedType")
            and window.get("credits", {}).get("hasCredits") is False, "subscription_unavailable")
    extra = window.get("secondary")
    other = 0 if extra is None else extra.get("usedPercent") if isinstance(extra, dict) else None
    require(type(other) in (int, float) and 0 <= other <= 100, "subscription_unavailable")
    require(used < 99 and other < 99, "subscription_reserve")
    return used


def classify(message):
    text = str(message).lower()
    for category, needles in {
        "quota": ("usage limit", "quota", "rate limit", "429", "credit balance"),
        "authentication": ("unauthorized", "401", "login", "authentication"),
        "model_unavailable": ("model is not", "unsupported model", "not supported", "model_not_found"),
        "permission": ("permission denied", "forbidden", "403"),
        "connectivity": ("connection", "stream disconnected", "network", "timed out", "dns"),
        "request": ("invalid request", "bad request", "400"),
    }.items():
        if any(s in text for s in needles):
            return category
    return "unclassified"


class Server:
    def __init__(self, proc):
        self.proc = proc
        self.messages = queue.Queue(maxsize=512)
        self.number = 0
        self.monitor = None
        self.closed = threading.Event()
        self.reader = threading.Thread(target=self.receive, daemon=True)
        self.reader.start()

    def receive(self):
        try:
            while not self.closed.is_set():
                data = self.proc.stdout.readline(8_000_001)
                if not data or len(data) > 8_000_000:
                    break
                msg = json.loads(data)
                if msg.get("method", "").endswith("/delta"):
                    continue
                self.messages.put(msg, timeout=4)
        except (queue.Full, OSError, ValueError):
            pass
        finally:
            self.closed.set()

    def send(self, method, params):
        self.number += 1
        msg = {"method": method, "params": params, "id": self.number}
        self.proc.stdin.write(json.dumps(msg).encode() + b"\n")
        self.proc.stdin.flush()
        return self.number

    def next(self, deadline):
        while True:
            if self.monitor:
                self.monitor()
            left = deadline - time.monotonic()
            if left <= 0:
                raise Stop("deadline")
            try:
                msg = self.messages.get(timeout=min(left, 0.5))
            except queue.Empty:
                if self.closed.is_set():
                    raise Stop("server_ended") from None
                continue
            if "method" in msg and "id" in msg:
                raise Stop("unexpected_server_request")
            return msg

    def rpc(self, method, params, callback=None):
        number = self.send(method, params)
        deadline = time.monotonic() + 70
        while True:
            msg = self.next(deadline)
            if msg.get("id") == number:
                if "error" in msg:
                    raise Stop("rpc_" + method.replace("/", "_") + "_" + classify(msg["error"]))
                return msg["result"]
            if callback:
                callback(msg)

    def open_thread(self, work, arm):
        self.rpc("initialize", {"clientInfo": {"name": "paired_pilot", "version": "1.0"},
                                "capabilities": {"experimentalApi": True}})
        self.proc.stdin.write(b'{"method":"initialized"}\n')
        account = self.rpc("account/read", {"refreshToken": False})
        require((account.get("account") or {}).get("type") == "chatgpt", "requires_chatgpt")
        limits = self.rpc("account/rateLimits/read", {})
        used = check_limits(limits)
        models = self.rpc("model/list", {"limit": 100})["data"]
        match, = [m for m in models if m["id"] == MODEL]
        require(EFFORT in {r["reasoningEffort"] for r in match["supportedReasoningEfforts"]}, "invalid_effort")
        opts = {"permissions": "pilot", "cwd": str(work), "approvalPolicy": "never", "model": MODEL,
                "allowProviderModelFallback": False, "ephemeral": True}
        start = self.rpc("thread/start", opts)
        require(start["model"] == MODEL and start["reasoningEffort"] == EFFORT and start["modelProvider"] == "openai"
                and start["activePermissionProfile"]["id"] == "pilot" and start["thread"]["ephemeral"] is True
                and start["approvalPolicy"] == "never" and Path(start["cwd"]).resolve() == work, "identity_drift")
        expected = [str(work / "AGENTS.md")] if arm == "B" else []
        require(start.get("instructionSources") == expected and start["thread"].get("turns") == [],
                "instruction_drift")
        return start["thread"]["id"], used, limits.get("accountId")


@contextmanager
def connected(binary, env, work):
    """The host alone resolves its local login. Sandbox permissions deny both credential paths."""
    target = Path.home() / ".codex" / "auth.json"
    home = Path(env["CODEX_HOME"])
    link = home / "auth.json"
    require(home == work.parent / "codex" and home.resolve() == home and home.stat().st_mode & 0o077 == 0
            and target.is_file() and target.resolve() == target and target.stat().st_mode & 0o077 == 0
            and target.stat().st_uid == os.getuid() and not link.exists(), "invalid_operator_login_boundary")
    link.symlink_to(target)
    try:
        with subprocess.Popen([str(binary), "app-server", "--stdio"], env=env, cwd=work, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True) as proc:
            server = Server(proc)
            try:
                yield server
            finally:
                server.closed.set()
                if proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                server.reader.join(timeout=2)
    finally:
        link.unlink(missing_ok=True)


def usage(total):
    fields = {key: total.get(name) for key, name in USAGE.items()}
    for field, value in fields.items():
        if value is None and field in {"cached_input_tokens", "reasoning_output_tokens"}:
            continue
        if type(value) is not int or not 0 <= value <= 2**53:
            raise Stop("invalid_usage")
    combined = fields["input_tokens"] + fields["output_tokens"]
    if ((fields["cached_input_tokens"] or 0) > fields["input_tokens"]
            or (fields["reasoning_output_tokens"] or 0) > fields["output_tokens"]
            or total.get("totalTokens", combined) != combined):
        raise Stop("invalid_usage")
    return fields, combined


def execute(server, thread, prompt, budget, row, work):
    """Dispatch exactly once. Only retain reported counts, terminal text and error categories."""
    start = time.monotonic()
    deadline = start + budget["seconds"]
    seen, completed = {}, set()
    errors = Counter()
    final = ""
    turn = None
    last_size = -1.0
    row.update(status="BLOCKED", invocations=1, observed_tools=0, failed_tools=0, usage_updates=0,
               workspace_peak_bytes=0, terminal=False, turn_started=False, interrupt_requested=False)

    def monitor(force=False):
        nonlocal last_size
        now = time.monotonic()
        if now >= deadline:
            raise Stop("deadline")
        if force or now - last_size >= 0.5:
            size = sum(f.lstat().st_size for f in work.rglob("*") if not f.is_symlink() and f.is_file())
            row["workspace_peak_bytes"] = max(row["workspace_peak_bytes"], size)
            last_size = now
            if size > budget["storage_mb"] * 1024**2:
                raise Stop("storage_cap")

    def observe(msg):
        nonlocal final
        name = msg.get("method")
        p = msg.get("params") or {}
        if p.get("threadId", thread) != thread:
            raise Stop("unexpected_thread")
        if name == "turn/started":
            row["turn_started"] = True
        elif name == "model/rerouted":
            raise Stop("model_rerouted")
        elif name == "error":
            errors[classify(p.get("error"))] += 1
        elif name == "thread/tokenUsage/updated":
            totals = (p.get("tokenUsage") or {}).get("total")
            if totals is not None:
                counts, combined = usage(totals)
                row.update(counts)
                row["usage_updates"] += 1
                if combined > budget["usage"]:
                    raise Stop("usage_cap")
        elif name in ("item/started", "item/completed"):
            item = p["item"]
            kind = item["type"]
            if kind in TOOLS:
                key = item["id"]
                if seen.setdefault(key, kind) != kind:
                    raise Stop("item_drift")
                row["observed_tools"] = len(seen)
                if kind in {"collabAgentToolCall", "webSearch", "imageGeneration"}:
                    raise Stop("disallowed_tool")
                if len(seen) > budget["tools"]:
                    raise Stop("tool_cap")
                if name == "item/completed" and key not in completed:
                    completed.add(key)
                    if (item.get("status") in {"failed", "declined"} or item.get("exitCode") not in (0, None)
                            or item.get("error") or (item.get("result") or {}).get("isError")):
                        row["failed_tools"] += 1
            elif kind == "agentMessage" and name == "item/completed" and item.get("phase") != "commentary":
                final = item.get("text") or ""
        elif name == "turn/completed":
            result = p["turn"]
            if turn is None or result["id"] != turn:
                raise Stop("turn_mismatch")
            row["terminal"] = True
            monitor(True)
            if result["status"] != "completed":
                row.update(status="FAIL", reason=classify(result.get("error")))
            elif not row["usage_updates"] or not row["turn_started"] or len(seen) != len(completed):
                row["reason"] = "incomplete_telemetry"
            elif not final.strip():
                row.update(status="FAIL", reason="missing_answer")
            else:
                row["status"] = "COMPLETED"

    server.monitor = monitor
    try:
        params = {"threadId": thread, "input": [{"type": "text", "text": prompt}],
                  "model": MODEL, "effort": EFFORT}
        turn = server.rpc("turn/start", params, observe)["turn"]["id"]
        while not row["terminal"]:
            observe(server.next(deadline))
    except Stop as exc:
        reason = str(exc)
        row.update(reason=reason, status="TIMEOUT" if reason == "deadline" else
                   "BUDGET_EXHAUSTED" if reason.endswith("_cap") else "BLOCKED")
        if turn and not row["terminal"] and server.proc.poll() is None:
            try:
                server.send("turn/interrupt", {"threadId": thread, "turnId": turn})
                row["interrupt_requested"] = True
            except OSError:
                pass
    finally:
        server.monitor = None
        row.update(elapsed_s=round(time.monotonic() - start, 4), errors=dict(errors),
                   tools=len(seen) if row["terminal"] else None, tool_types=dict(Counter(seen.values())))
    return final
