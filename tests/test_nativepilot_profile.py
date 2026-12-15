"""Offline profile and handshake contracts. All files and RPC replies are synthetic."""

import io
import json
import os
import tempfile
import tomllib
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from benchmarks.nativepilot import profile, transport


def allowance(primary=17, secondary=24):
    return {
        "ordinaryUsageAllowed": True,
        "accountId": "fixture-account",
        "rateLimits": {
            "primary": {"usedPercent": primary},
            "secondary": {"usedPercent": secondary},
            "spendControlReached": False,
            "rateLimitReachedType": None,
            "credits": {"hasCredits": False, "unlimited": False},
        },
    }


class _Offline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.work = self.root / "workspace"
        self.work.mkdir()
        self.home = self.root / "fictional home"
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        for name in ("subprocess.Popen", "socket.socket.connect", "threading.Thread.start"):
            self.enterContext(patch(name, side_effect=AssertionError("offline fixtures only")))


class OfflineProfile(_Offline):
    def test_profile_equivalence_and_treatment_only_read_access(self):
        kit = self.root / "fixture kit"
        settings_a, config_a = profile.config(self.root, None)
        settings_b, config_b = profile.config(self.root, kit)
        self.assertEqual(settings_a, settings_b)
        self.assertEqual(settings_a["model"], profile.MODEL)
        self.assertEqual(settings_a["model_reasoning_effort"], profile.EFFORT)
        self.assertEqual(settings_a["approval_policy"], "never")
        self.assertEqual(settings_a["web_search"], "disabled")
        a, b = map(tomllib.loads, (config_a, config_b))
        for parsed in (a, b):
            self.assertEqual(parsed["default_permissions"], "pilot")
            self.assertIs(parsed["analytics"]["enabled"], False)
            rules = parsed["permissions"]["pilot"]
            self.assertIs(rules["network"]["enabled"], False)
            modes = rules["filesystem"]
            for protected in (self.home, self.root / "codex"):
                self.assertEqual(modes[str(protected)], "deny")
            for visible in (self.root / "TASK.json", self.root / "source"):
                self.assertEqual(modes[str(visible)], "read")
            writes = {k for k, mode in modes.items() if mode == "write"}
            self.assertEqual(writes, {str(self.work), str(self.root / "tmp")})
            self.assertEqual(parsed["projects"], {str(self.work): {"trust_level": "trusted"}})
        self.assertNotIn(str(kit), a["permissions"]["pilot"]["filesystem"])
        self.assertEqual(b["permissions"]["pilot"]["filesystem"].pop(str(kit)), "read")
        self.assertEqual(a, b)

    def test_config_quotes_path_segments_as_literal_keys(self):
        base = self.root / 'name.with "quotes" and spaces'
        _, text = profile.config(base, None)
        config = tomllib.loads(text)
        self.assertEqual(list(config["projects"]), [str(base / "workspace")])
        self.assertEqual(config["permissions"]["pilot"]["filesystem"][str(base / "source")], "read")

    def test_snapshot_is_binary_and_excludes_session_metadata(self):
        expected = {"addon/ordinary.py": b"x = 1\n", "case.json": b"{}\n", "addon/document.bin": b"\x00\xff"}
        ignored = [".git/index", ".codex/config.toml", ".eoc/state", "AGENTS.md",
                   ".agents/skills/stub/SKILL.md", "addon/__pycache__/cache"]
        for name, payload in {**expected, **dict.fromkeys(ignored, b"metadata")}.items():
            target = self.work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
        before = profile.snapshot(self.work)
        self.assertEqual(before, expected)
        (self.work / "case.json").write_bytes(b"changed")
        self.assertNotEqual(before, profile.snapshot(self.work))

    def test_oversized_snapshot_file_denied(self):
        with (self.work / "large.bin").open("wb") as stream:
            stream.truncate(1_000_001)
        with self.assertRaises(ValueError):
            profile.snapshot(self.work)

    def test_total_snapshot_bytes_capped_across_small_files(self):
        for index in range(8):
            with (self.work / f"blob{index}").open("wb") as stream:
                stream.truncate(1_000_000)
        self.assertEqual(sum(map(len, profile.snapshot(self.work).values())), 8_000_000)
        (self.work / "extra").write_bytes(b"x")
        with self.assertRaises(ValueError):
            profile.snapshot(self.work)

    def test_snapshot_entry_limit_independent_of_byte_limit(self):
        for index in range(500):
            (self.work / str(index)).touch()
        self.assertEqual(len(profile.snapshot(self.work)), 500)
        (self.work / "extra").touch()
        with self.assertRaises(ValueError):
            profile.snapshot(self.work)

    def test_hardlinked_file_denied(self):
        target = self.root / "outside"
        target.write_text("fixture", encoding="utf-8")
        (self.work / "alias").hardlink_to(target)
        with self.assertRaises(ValueError):
            profile.snapshot(self.work)

    @unittest.skipUnless(os.name == "posix", "Requires local symlink support")
    def test_symlink_file_and_directory_denied(self):
        target = self.root / "outside"
        target.mkdir()
        file = target / "example"
        file.write_bytes(b"outside")
        alias = self.work / "alias"
        for link in (file, target):
            alias.symlink_to(link)
            with self.assertRaises(ValueError):
                profile.snapshot(self.work)
            alias.unlink()


class OfflineHandshake(_Offline):
    def setUp(self):
        super().setUp()
        # Avoid constructing the real reader and opening a connection.
        self.server = object.__new__(transport.Server)
        self.server.proc = SimpleNamespace(stdin=io.BytesIO())
        self.thread_id = "00000000-0000-4000-8000-000000000017"
        self.agent_file = self.work / "AGENTS.md"
        self.start = {
            "model": profile.MODEL, "modelProvider": "openai", "cwd": str(self.work),
            "reasoningEffort": profile.EFFORT, "approvalPolicy": "never",
            "activePermissionProfile": {"id": "pilot"}, "instructionSources": [],
            "thread": {"id": self.thread_id, "ephemeral": True, "turns": [], "cwd": str(self.work)},
        }
        self.responses = {
            "initialize": {}, "account/read": {"account": {"type": "chatgpt"}},
            "account/rateLimits/read": allowance(),
            "model/list": {"data": [{"id": profile.MODEL, "supportedReasoningEfforts": [
                {"reasoningEffort": profile.EFFORT},
            ]}]},
            "thread/start": self.start,
        }
        self.server.rpc = Mock(side_effect=lambda method, params: deepcopy(self.responses[method]))

    def test_fresh_threads_without_model_turn_or_refresh(self):
        for arm in ("A", "B"):
            if arm == "B":
                self.agent_file.write_text("Fixture instructions", encoding="utf-8")
                self.start["instructionSources"] = [str(self.agent_file)]
            self.server.rpc.reset_mock()
            self.server.proc.stdin = io.BytesIO()
            thread, usage, account = self.server.open_thread(self.work, arm)
            self.assertEqual((thread, usage, account), (self.thread_id, 17, "fixture-account"))
            self.assertEqual(json.loads(self.server.proc.stdin.getvalue()), {"method": "initialized"})
            calls = self.server.rpc.call_args_list
            self.assertEqual([call.args[0] for call in calls], [
                "initialize", "account/read", "account/rateLimits/read", "model/list", "thread/start",
            ])
            self.assertIs(calls[1].args[1]["refreshToken"], False)
            opts = calls[-1].args[1]
            self.assertIs(opts["ephemeral"], True)
            self.assertIs(opts["allowProviderModelFallback"], False)
            self.assertEqual(opts["approvalPolicy"], "never")
            self.assertEqual(opts["permissions"], "pilot")
            self.assertEqual(opts["model"], profile.MODEL)
            self.assertEqual(opts["cwd"], str(self.work))

    def test_account_usage_and_model_checked_before_start(self):
        replacements = (
            ("account/read", {"account": {"type": "apiKey"}}),
            ("account/read", {"account": None}),
            ("account/rateLimits/read", allowance(99)),
            ("model/list", {"data": []}),
            ("model/list", {"data": [{"id": profile.MODEL, "supportedReasoningEfforts": []}]}),
            ("model/list", {"data": self.responses["model/list"]["data"] * 2}),
        )
        for method, response in replacements:
            self.server.rpc.reset_mock()
            with self.subTest(method=method), patch.dict(self.responses, {method: response}):
                with self.assertRaises(ValueError):
                    self.server.open_thread(self.work, "A")
                self.assertNotIn("thread/start", [c.args[0] for c in self.server.rpc.call_args_list])

    def test_thread_identity_and_history_drift(self):
        wrong = [
            {"model": "unexpected"}, {"modelProvider": "alternate"}, {"reasoningEffort": "other"},
            {"activePermissionProfile": {"id": "different"}}, {"approvalPolicy": "on-request"},
            {"cwd": str(self.root)}, {"thread": {**self.start["thread"], "ephemeral": False}},
            {"thread": {**self.start["thread"], "turns": [{"id": "previous"}]}},
        ]
        for change in wrong:
            with self.subTest(change=change), patch.dict(self.start, change), self.assertRaises(ValueError):
                self.server.open_thread(self.work, "A")

    def test_instruction_paths_require_exact_arm_specific_sources(self):
        expected = str(self.agent_file)
        extra = str(self.work / "nested" / "AGENTS.md")
        self.agent_file.write_text("Fixture instructions", encoding="utf-8")
        for arm, paths in (("A", [expected]), ("B", []), ("B", [extra]), ("B", [expected, extra]),
                           ("B", [str(self.root / "other" / "AGENTS.md")]), ("B", [expected, expected])):
            with self.subTest(arm=arm, paths=paths), patch.dict(self.start, instructionSources=paths), \
                    self.assertRaises(ValueError):
                self.server.open_thread(self.work, arm)
        del self.start["instructionSources"]
        with self.assertRaises(ValueError):
            self.server.open_thread(self.work, "A")


class SubscriptionChecks(unittest.TestCase):
    def test_malformed_secondary_window_is_not_assumed_available(self):
        for window in ({}, {"usedPercent": None}, {"usedPercent": "0"}, False, []):
            record = allowance()
            record["rateLimits"]["secondary"] = window
            with self.subTest(window=window), self.assertRaises(ValueError):
                transport.check_limits(record)

    def test_percentages_exclude_bool_nonfinite_negative_and_reserve(self):
        self.assertEqual(transport.check_limits(allowance(0, 0)), 0)
        self.assertEqual(transport.check_limits(allowance(98.5, 98)), 98.5)
        for value in (True, False, -1, 99, 100, 101, float("nan"), float("inf")):
            for record in (allowance(primary=value), allowance(secondary=value)):
                with self.subTest(value=value, rates=record), self.assertRaises(ValueError):
                    transport.check_limits(record)

    def test_reject_nonordinary_usage_credit_modes_and_missing_confirmation(self):
        for flag in (False, 1, None):
            with self.assertRaises(ValueError):
                transport.check_limits({**allowance(), "ordinaryUsageAllowed": flag})
        for changes in ({"spendControlReached": True}, {"rateLimitReachedType": "quota"}, {"credits": {}},
                        {"credits": {"hasCredits": True}}, {"credits": {"hasCredits": 0}}):
            record = allowance()
            record["rateLimits"].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                transport.check_limits(record)
