"""Offline runtime surface and bounded transport tests. No local Docker service required."""

import io
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from eoc import runtime_browser, runtime_cli, runtime_environment
from eoc.__main__ import main
from eoc.runner_runtime import RuntimeBlocked, RuntimeFailure, _step
from eoc.runtime_fixture import SERIES
from eoc.runtime_tunnel import BLOCK, pump


def invoke(*args):
    buffer = io.StringIO()
    with redirect_stdout(buffer), redirect_stderr(buffer):
        try:
            code = main(list(map(str, args)))
        except SystemExit as err:
            code = err.code
    return code, buffer.getvalue()


class MatrixInterface(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.project = Path(scratch.name).resolve()
        self.validate = ("runtime", "validate", "--project", self.project, "--sources", self.project)

    def test_catalog_scope_and_previous_versions(self):
        with patch("subprocess.Popen", side_effect=AssertionError("Offline only")):
            code, payload = invoke("runtime", "list")
            self.assertEqual(code, 0)
            data = json.loads(payload)
            self.assertEqual(set(data["community"]), set(SERIES))
            self.assertEqual(data["enterprise"], "BLOCKED")
            self.assertEqual(json.loads(invoke("versions", "show", "19.0")[1])["series"], "19.0")
            self.assertEqual(json.loads(invoke("version")[1])["version"], "0.2.0a4")

    def test_empty_history_is_read_only(self):
        for command in ("status", "evidence", "matrix", "report"):
            code, raw = invoke("runtime", command, "--project", self.project)
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(raw)["runs"], [])
        self.assertFalse((self.project / ".eoc").exists())

    def test_reports_do_not_promote_host_prerequisites(self):
        cmd = ("runtime", "report", "--project", self.project, "--format")
        data = json.loads(invoke(*cmd, "json")[1])
        self.assertEqual(data["production"], "BLOCKED")
        self.assertEqual(data["platforms"][0]["status"], "UNVERIFIED")
        for fmt, token in (("html", "Content-Security-Policy"), ("csv", "source_revision"), ("markdown", "NOT_RUN")):
            with self.subTest(fmt=fmt):
                code, raw = invoke(*cmd, fmt)
                self.assertEqual(code, 0)
                self.assertIn(token, raw)
        self.assertNotEqual(invoke(*cmd, "executable")[0], 0)

    def test_missing_evidence_remains_unobserved(self):
        data = json.loads(invoke("compatibility", "reconcile", "--project", self.project)[1])
        self.assertEqual((data["status"], data["findings"]), ("NOT_RUN", []))
        data = json.loads(invoke("compatibility", "coverage")[1])
        self.assertEqual(sum(r["before"] for r in data["directions"]), 7138)

    def test_no_implicit_consent_or_execution_inputs(self):
        with patch("eoc.runtime_matrix.execute", side_effect=AssertionError("Do not execute")):
            for flags in ((), ("--authorize-d",), ("--authorize-disposable", "--command", "anything"),
                          ("--authorize-disposable", "--image", "odoo"), ("--authorize-disposable", "--concurrency", 5),
                          ("--authorize-disposable", "--timeout", 0), ("--authorize-disposable", "--edition", "enterprise"),
                          ("--authorize-disposable", "--versions", "18.0")):
                self.assertNotEqual(invoke(*self.validate, "--version", "20.0", *flags)[0], 0)
            for spec in ("16.0,16.0", "16,19", "20.0,", "../", "15.0", "master", "20.0;other"):
                self.assertNotEqual(invoke(*self.validate, "--versions", spec, "--authorize-disposable")[0], 0)
        self.assertFalse((self.project / ".eoc").exists())

    def test_disabled_profile_has_no_runner_rights(self):
        with (patch("eoc.doctor.installation", return_value={"components": ["core", "source"]}),
              patch("eoc.runtime_matrix.execute") as execute):
            code, raw = invoke(*self.validate, "--version", "20.0", "--authorize-disposable")
            self.assertNotEqual(code, 0)
            self.assertIn("runner", raw)
            execute.assert_not_called()

    def test_serial_execution_and_mapping_order(self):
        with patch("eoc.runtime_matrix.execute", return_value={"status": "PASS"}) as execute:
            code, _ = invoke(*self.validate, "--versions", "20.0,17.0,19.0", "--authorize-disposable")
            self.assertEqual(code, 0)
            self.assertEqual([call.args[2]["series"] for call in execute.call_args_list], ["17.0", "19.0", "20.0"])
            self.assertEqual(execute.call_args.args[3].concurrency, 1)
            self.assertIs(execute.call_args.args[4], False)

    def test_cancellation_and_non_success_codes(self):
        for outcome, expected in (("CANCELLED", 130), ("FAIL", 1), ("BLOCKED", 3), ("PARTIAL", 4)):
            with patch("eoc.runtime_matrix.validate", return_value={"status": outcome},
                       side_effect=KeyboardInterrupt if expected == 130 else None):
                code, raw = invoke(*self.validate, "--version", "20.0", "--authorize-disposable")
                self.assertEqual((code, json.loads(raw)["status"]), (expected, outcome))

    def test_recovery_is_explicit(self):
        with patch("eoc.runtime_environment._cleanup") as cleanup:
            self.assertNotEqual(invoke("runtime", "cleanup", "--project", self.project, "--run-id", "1" * 32)[0], 0)
            self.assertNotEqual(invoke("runtime", "cleanup", "--project", self.project, "--run-id", "../../",
                                       "--authorize-disposable")[0], 0)
            cleanup.assert_not_called()

    def test_doctor_distinguishes_prepared_images_and_absent_sources(self):
        rows = runtime_environment.registry()
        with patch("eoc.runtime_environment.images", return_value={"runner": "test"}):
            report = runtime_cli.doctor(rows, None)
            self.assertTrue(all(r["archive"] == "NOT_RUN" for r in report["checks"].values()))
            self.assertEqual(runtime_cli.doctor(rows, self.project)["status"], "BLOCKED")

    def test_malformed_profile_blocks_execution(self):
        for content in (b'{}', b'{"schema":1,"community":null}', b'!'):
            with patch.object(Path, "read_bytes", return_value=content), self.assertRaises(RuntimeBlocked):
                runtime_environment.registry()


class Transport(unittest.TestCase):
    @staticmethod
    def browser_result():
        return {"status": "PASS", "checks": dict.fromkeys(runtime_browser.CHECKS, True),
                "addon_errors": 0, "page_errors": 0,
                "offline_cache": "MATCH", "push_delivery": "LOCAL_CDP",
                "console_errors": 0, "error_categories": {}, "worker_activations": 3,
                "search": {"expected": 1, "observed": 1, "original": 1},
                "states": [{"expected": state, "persisted": state, "beforeReload": state}
                           for state in ("active", "retired")]}

    def test_search_includes_full_import_namespaces_and_one_original(self):
        imports = {v: {"reference_prefix": f"MAP-{n:03}-", "status": "PASS"}
                   for v, n in (("19.0", 1), ("18.0", 4), ("16.0", 7))}
        data = {"stages": {"transfer": {"directions": imports}}}
        self.assertEqual(runtime_browser.mapped_references(data),
                         ["MAP-001-MAT-01", "MAP-004-MAT-01", "MAP-007-MAT-01"])
        result = self.browser_result()
        with self.assertRaises(RuntimeBlocked):
            runtime_browser.assess(result, 3)
        result["search"].update(expected=4, observed=4)
        self.assertEqual(runtime_browser.assess(result, 3)["status"], "PASS")
        result["search"]["original"] = 0
        with self.assertRaises(RuntimeBlocked):
            runtime_browser.assess(result, 3)
        imports["16.0"]["reference_prefix"] = "MAP-004-"
        with self.assertRaises(RuntimeBlocked):
            runtime_browser.mapped_references(data)

    def test_stale_badge_cannot_promote_persisted_state_to_full_pass(self):
        result = self.browser_result()
        result["states"][1]["beforeReload"] = "active"
        outcome = runtime_browser.assess(result, 0)
        self.assertEqual(outcome["status"], "PARTIAL")
        self.assertEqual(outcome["persisted_state"], "PASS")
        result["states"][1]["persisted"] = "active"
        with self.assertRaises(RuntimeBlocked):
            runtime_browser.assess(result, 0)
        result["status"] = "FAIL"
        self.assertEqual(runtime_browser.assess(result, 0)["status"], "FAIL")

    def test_adapter_rejects_incomplete_and_leaking_evidence(self):
        secret = "temporary-test-canary"
        env = Mock(work=Path.cwd(), limits=runtime_environment.Limits(), data={"stages": {"transfer": {}}})
        valid = self.browser_result()
        settings = {"password": secret, "info": {"mappedReferences": []}, "identity": {"version": "19.0"}}

        def invoke_adapter():
            return runtime_browser._attempt(env, settings, sys.executable, Path("fixture.cjs"))

        with (patch("eoc.runtime_browser.confirm") as confirm,
              patch("subprocess.run") as adapter):
            for value in (valid, {**valid, "checks": {"login": True}}, {**valid, "detail": secret},
                          {**valid, "offline_cache": None}, {**valid, "push_delivery": "NOT_APPLICABLE"},
                          {**valid, "console_errors": 1}, {**valid, "worker_activations": 2},
                          {**valid, "addon_errors": 1}, {**valid, "page_errors": 1}):
                adapter.return_value = SimpleNamespace(returncode=0, stdout=("EOC_BROWSER " + json.dumps(value)).encode())
                if value == valid:
                    self.assertEqual(invoke_adapter(),
                                     {**value, "immediate_badge": "PASS", "persisted_state": "PASS"})
                    confirm.assert_called_once_with(valid, settings)
                    self.assertNotIn(secret, str(adapter.call_args.args))
                else:
                    with self.assertRaises(RuntimeBlocked):
                        invoke_adapter()

    @unittest.skipUnless(os.name == "posix", "POSIX local Docker transport")
    def test_framed_loopback_rejects_oversized_frames(self):
        local, remote = socket.socketpair()
        with (local, remote, local.makefile("rb") as reader, local.makefile("wb") as writer,
              patch("socket.create_connection") as dial):
            remote.sendall(struct.pack("!II", 1, BLOCK + 1))
            remote.shutdown(socket.SHUT_WR)
            pump(reader, writer)
            dial.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "POSIX local Docker transport")
    def test_forwarding_only_dials_the_fixed_odoo_service(self):
        local, remote = socket.socketpair()
        service, simulated = socket.socketpair()
        with (local, remote, service, simulated, local.makefile("rb") as reader, local.makefile("wb") as writer,
              patch("socket.create_connection", return_value=service) as dial):
            remote.settimeout(3)
            simulated.settimeout(3)
            worker = threading.Thread(target=pump, args=(reader, writer), daemon=True)
            worker.start()
            remote.sendall(struct.pack("!II", 1, 3) + b"web")
            self.assertEqual(simulated.recv(3), b"web")
            simulated.sendall(b"ok")
            self.assertEqual(remote.recv(10), struct.pack("!II", 1, 2) + b"ok")
            remote.shutdown(socket.SHUT_WR)
            worker.join(3)
            self.assertFalse(worker.is_alive())
            dial.assert_called_once_with(("127.0.0.1", 8069), 6)

    def test_excess_output_is_bounded_and_cannot_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            steps = []
            with self.assertRaises(RuntimeFailure):
                _step(Path(temp), steps, "disposable", "bounded", [sys.executable, "-c", "print('x'*300000)"],
                      log_limit=2048)
            self.assertEqual(steps[0]["exit_code"], 125)
            self.assertLessEqual((Path(temp) / "bounded.log").stat().st_size, 2048)

