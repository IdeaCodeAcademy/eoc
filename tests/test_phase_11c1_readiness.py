"""Synthetic readiness receipts test policy only. No Docker or browser is started."""

import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from eoc.runtime_report import render
from scripts import phase_11c1_readiness as readiness

if __package__:
    from .test_phase_11c_fixtures import records
else:
    from test_phase_11c_fixtures import records


def reviewed(keys):
    return {k: {"status": "PASS", "sha256": "a" * 64} for k in keys}


def attempt(run, n):
    identity = {k: run[k] for k in ("id", "version", "revision", "database")}
    ref = f"UI-{run['id']}-{n}"

    def orm(state, ms):
        return {"id": n, "company": 1, "state": state, "ms": ms}

    states = []
    for step, before, after, start in (("activate", "draft", "active", 6), ("retire", "active", "retired", 400)):
        row = {**identity, "method": "action_" + step, "action": step, "model": "eoc.matrix.asset", "role": "operator",
               "company": 1, "record_id": n, "reference": ref, "outcome": "PASS", "result": "PASS",
               "previous": before, "expected": after, "beforeReload": after, "persisted": after, "reopened": after,
               "start_ms": start, "prior_orm": orm(before, start + 1), "intercepted_ms": start + 1,
               "frames": 4, "sent_ms": start + 2, "held_ms": start + 3,
               "released_ms": start + 353, "response_ms": start + 354, "orm": orm(after, start + 355),
               "final_orm": orm(after, start + 359), "end_ms": start + 360}
        for i, key in enumerate(("rendered", "reload", "reopen")):
            row[key] = {"value": after, "first_ms": start + 356 + i, "ms": start + 356 + i}
        states.append(row)
    count = 4 if run["version"] == "20.0" else 1
    return {"iteration": n, "status": "PASS", "reference": ref, "actions": ["action_activate", "action_retire"],
            "retries": 0, "states": states, "company": {"east": 1, "west": 2, "east_hidden": True, "west_visible": True},
            "saves": [{"orm": orm("draft", t + 2), "outcome": "PASS", "start_ms": t, "response_ms": t + 1,
                       "kind": kind, "method": "web_save"} for t, kind in ((0, "create"), (3, "edit"))],
            "draft": {"value": "draft", "first_ms": 5, "ms": 6}, "checks": dict.fromkeys(readiness.browser.CHECKS, True),
            "offline_cache": "NOT_APPLICABLE" if run["version"] == "16.0" else "MATCH",
            "push_delivery": "NOT_APPLICABLE" if run["version"] == "16.0" else "LOCAL_CDP",
            "console_errors": 0, "error_categories": {}, "worker_activations": 0 if run["version"] == "16.0" else 3,
            "negative": {"denied": True, "orm": orm("retired", 770)}, "addon_errors": 0, "page_errors": 0,
            "search": {"observed": count, "expected": count, "original": 1}}


def probe(run, stage):
    return {"stage": stage, "version": run["version"], "database": run["database"],
            "addon_version": readiness.module_version(run["version"], 1 if stage == "seed" else 2),
            "checks": dict.fromkeys(readiness.COMMON | readiness.EXPECTED[stage], True)}


def matrix():
    pins, runs = readiness.registry(), []
    for version, target in readiness.TARGETS.items():
        pin = pins[version]
        count = min(5, target)
        for _ in range(target // count):
            identifier = f"{len(runs):032x}"
            database = readiness.names(identifier)[1]
            stages = {s: {"status": "PASS"} for s in readiness.STAGES}
            run = {"id": identifier, "version": version, "product": readiness.VERSION, "database": database,
                   "edition": "community", "revision": pin["revision"], "status": "PASS", "stages": stages,
                   "source": {"revision": pin["revision"], "archive_sha256": pin["archive_sha256"]},
                   "browser_iterations": count, "limits": {"concurrency": 1},
                   "cleanup": {"status": "PASS", "workspace_removed": True,
                               "after": {"containers": 0, "networks": 0, "volumes": 0}}}
            for key in ("seed", "upgrade", "concurrency", "purchase"):
                stages[key].update(probe(run, key))
            for key in ("seed", "upgrade"):
                stages[key].update(records=[{**row, "row_id": row["row_id"] + 100} for row in records()], record_count=3)
            digest = pin["references"]["odoo/release.py"]
            stages["database"]["fresh"] = True
            stages["preservation"]["identical"] = True
            stages["standard"].update(database=database, version=version, imports_verified=True, outside_mounts=0,
                                      module_paths=readiness._module_files(version), module_sha256={"odoo.release": digest})
            stages["environment"].update(version=version, digest=digest, release="/opt/community/odoo/release.py")
            stages["install"].update(errors=0, failures=0, native_methods=len(readiness.TESTS),
                                     summary_observed=True, failed_methods=[], total=14 if version == "20.0" else 12,
                                     module_version=readiness.module_version(version, 1),
                                     named_methods=["TestMatrixAsset." + t for t in readiness.TESTS])
            stages["upgrade"]["suite"] = {**stages["install"], "module_version": readiness.module_version(version, 2)}
            if version == "20.0":
                stages["transfer"]["directions"] = {
                    v: {**probe(run, "transfer"), "status": "PASS", "source_run": next(r["id"] for r in runs if r["version"] == v),
                        "source_revision": pins[v]["revision"], "reference_prefix": f"MAP-{i:03}-"}
                    for i, v in enumerate(readiness.MAPPING)}
            else:
                stages["transfer"]["status"] = "NOT_RUN"
            stages["browser"].update(planned=count, attempts=[attempt(run, i + 1) for i in range(count)])
            runs.append(run)
    return {"status": "PASS", "runs": runs}


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.data = matrix()
        self.review = reviewed(readiness.LOCAL)

    def report(self):
        return readiness.evaluate([self.data], self.review)

    def local(self):
        return self.report()["profiles"]["COMMUNITY_LOCAL_ALPHA"]["status"]

    def test_profile_independence(self):
        profiles = self.report()["profiles"]
        self.assertEqual(profiles["COMMUNITY_LOCAL_ALPHA"]["status"], "PASS")
        self.assertEqual(profiles["COMMUNITY_CROSS_PLATFORM"]["status"], "BLOCKED")
        self.assertEqual(profiles["ENTERPRISE_READY"]["checks"]["authorization"], "NOT_RUN")
        self.assertEqual(profiles["PRODUCTION_READY"]["status"], "BLOCKED")
        self.review["enterprise"] = {"authorization": {"status": "FAIL"}}
        self.assertEqual(self.local(), "PASS")

    def test_rollback_and_critical_findings_are_independent(self):
        self.review.update(platforms={k: reviewed(readiness.PLATFORM) for k in readiness.PLATFORMS},
                           enterprise=reviewed(readiness.ENTERPRISE), production=reviewed(readiness.PRODUCTION))
        self.review["production"]["critical_clear"] = {"status": "FAIL"}
        profiles = self.report()["profiles"]
        self.assertEqual(profiles["ENTERPRISE_READY"]["status"], "PASS")
        self.assertEqual(profiles["PRODUCTION_READY"]["status"], "FAIL")
        self.review["platforms"]["windows-amd64"]["rollback"] = {"status": "UNVERIFIED"}
        self.assertEqual(self.report()["profiles"]["ENTERPRISE_READY"]["status"], "BLOCKED")

    def test_no_boolean_or_bare_pass_promotion(self):
        for key, value in (("enterprise", True), ("production", True), ("installation", {"status": "PASS"}),
                           ("platforms", {"windows-amd64": {"native": True}})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                readiness.evaluate([self.data], {**self.review, key: value})

    def test_missing_and_negative_are_distinct(self):
        del self.review["offline"]
        self.assertEqual(self.local(), "BLOCKED")
        self.review["offline"] = {"status": "FAIL"}
        self.assertEqual(self.local(), "FAIL")

    def test_missing_series_and_insufficient_fresh_databases(self):
        self.data["runs"].pop(1)
        self.assertEqual(self.report()["versions"]["17.0"]["status"], "BLOCKED")
        self.data["runs"].pop(1)
        self.assertEqual(self.report()["versions"]["17.0"]["status"], "NOT_RUN")
        self.assertEqual(self.local(), "BLOCKED")

    def test_summary_cannot_hide_failure_or_duplicate(self):
        items = self.data["runs"][1]["stages"]["browser"]["attempts"]
        items[0]["status"] = "FAIL"
        self.assertEqual(self.local(), "FAIL")
        self.assertEqual(self.report()["versions"]["17.0"]["consecutive"], 9)
        items[0]["status"] = "PASS"
        self.data["runs"].append(self.data["runs"][1])
        self.assertEqual(self.local(), "FAIL")

    def test_identity_retry_and_wrong_record(self):
        item = self.data["runs"][1]["stages"]["browser"]["attempts"][0]
        for key, value in (("retries", 1), ("reference", "wrong"), ("timeout", True), ("actions", [])):
            with self.subTest(key=key), patch.dict(item, {key: value}):
                self.assertEqual(self.local(), "FAIL")
        item["states"][0]["record_id"] += 1
        self.assertEqual(self.local(), "FAIL")

    def test_runtime_and_mapping_identity(self):
        run = self.data["runs"][-1]
        stages = run["stages"]
        for data, key, value in ((run, "revision", "wrong"), (stages["standard"], "imports_verified", False),
                                 (stages["database"], "fresh", False), (stages["upgrade"]["suite"], "native_methods", 0),
                                 (stages["transfer"]["directions"]["19.0"], "source_run", "wrong"),
                                 (stages["purchase"]["checks"], "manager", False),
                                 (run["cleanup"]["after"], "volumes", 1),
                                 (run["cleanup"], "status", "FAIL")):
            with self.subTest(key=key), patch.dict(data, {key: value}):
                self.assertEqual(self.local(), "FAIL")

    def test_smoke_runs_cannot_replace_the_stability_cohort(self):
        # Even with three successful attempts, none reached the controlled second iteration.
        for n in range(3):
            run = matrix()["runs"][0]
            run["id"] = f"{100 + n:032x}"
            run["database"] = readiness.names(run["id"])[1]
            for key in ("standard", "seed", "upgrade", "concurrency", "purchase"):
                run["stages"][key]["database"] = run["database"]
            run["browser_iterations"] = 1
            run["stages"]["browser"].update(planned=1, attempts=[attempt(run, 1)])
            if n == 0:
                self.data["runs"][0] = run
                self.data["runs"][-1]["stages"]["transfer"]["directions"]["16.0"]["source_run"] = run["id"]
            else:
                self.data["runs"].insert(0, run)
        result = self.report()["versions"]["16.0"]
        self.assertEqual(result["consecutive"], 3)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(self.local(), "BLOCKED")

    def test_suite_summary_and_module_release_must_match(self):
        stages = self.data["runs"][-1]["stages"]
        for suite in (stages["install"], stages["upgrade"]["suite"]):
            for key, value in (("module_version", "16.0.1.0.0"), ("failed_methods", ["TestMatrixAsset.test_registered"]),
                               ("summary_observed", False), ("total", 10)):
                with self.subTest(key=key), patch.dict(suite, {key: value}):
                    self.assertEqual(self.local(), "FAIL")
        with patch.dict(stages["transfer"]["directions"]["16.0"], {"addon_version": "16.0.1.1.0"}):
            self.assertEqual(self.local(), "FAIL")

    def test_seeded_company_must_match_browser_observations(self):
        stages = self.data["runs"][0]["stages"]
        for key in ("seed", "upgrade"):
            stages[key]["records"][2]["company_pk"] = 9
        self.assertEqual(self.local(), "FAIL")

    def test_equal_placeholder_rows_cannot_prove_preservation(self):
        stages = self.data["runs"][0]["stages"]
        for key in ("seed", "upgrade"):
            stages[key]["records"] = [1, 2, 3]
        self.assertEqual(self.local(), "FAIL")

    def test_cli_round_trip_keeps_version_specific_evidence(self):
        receipts = json.loads(render(self.data))
        self.assertEqual(readiness.evaluate([receipts], self.review), self.report())
        old, current = receipts["runs"][0]["stages"], receipts["runs"][-1]["stages"]
        self.assertEqual(old["transfer"]["status"], "NOT_RUN")
        self.assertIn("odoo.addons.purchase.models.purchase", old["standard"]["module_paths"])
        self.assertIn("odoo.addons.purchase.models.purchase_order", current["standard"]["module_paths"])
        self.assertGreater(current["install"]["total"], current["install"]["native_methods"])
        del current["transfer"]["directions"]["16.0"]
        self.assertEqual(readiness.evaluate([receipts], self.review)["versions"]["20.0"]["status"], "FAIL")

    def test_stability_exit_is_independent_of_release_approval(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source, review = folder / "matrix", folder / "review"
        review.write_text("{}", encoding="utf-8")
        argv = ["readiness", "--matrix", str(source), "--evidence", str(review)]
        source.write_text(json.dumps(self.data), encoding="utf-8")
        with patch.object(sys, "argv", argv + ["--require-stability"]), redirect_stdout(StringIO()) as stream:
            readiness.main()
            report = json.loads(stream.getvalue())
            self.assertEqual(report["stability"], "PASS")
            self.assertEqual(report["profiles"]["PRODUCTION_READY"]["status"], "BLOCKED")
        for label in ("missing", "duplicate", "failed", "cleanup"):
            data = matrix()
            if label == "missing":
                data["runs"].pop()
            elif label == "duplicate":
                data["runs"].append(data["runs"][0])
            elif label == "failed":
                data["status"] = "FAIL"
            else:
                data["runs"][0]["cleanup"]["after"]["containers"] = 1
            source.write_text(json.dumps(data), encoding="utf-8")
            with self.subTest(label=label), patch.object(sys, "argv", argv + ["--require-stability"]), \
                    redirect_stdout(StringIO()) as stream, self.assertRaises(SystemExit) as error:
                readiness.main()
            self.assertEqual(error.exception.code, 1)
            self.assertNotEqual(json.loads(stream.getvalue())["stability"], "PASS")
            with patch.object(sys, "argv", argv), redirect_stdout(StringIO()):
                readiness.main()

    def test_cli_digests_and_exclusive_output(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source, review, output = (folder / key for key in ("matrix", "review", "output"))
        source.write_text(json.dumps(self.data), encoding="utf-8")
        review.write_text(json.dumps(self.review), encoding="utf-8")
        argv = ["readiness", "--matrix", str(source), "--evidence", str(review), "--output", str(output)]
        with patch.object(sys, "argv", argv), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            readiness.main()
            record = json.loads(output.read_bytes())
            self.assertEqual(record["matrix_sha256"], [readiness.load(source)[1]])
            with self.assertRaises(SystemExit):
                readiness.main()
            self.assertEqual(json.loads(output.read_bytes()), record)
        source.write_text('{"status":"FAIL","status":"PASS"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            readiness.load(source)


class BrowserEvidenceTests(unittest.TestCase):
    """Exercise the adapter contract on the same synthetic evidence as the release gate."""

    def setUp(self):
        self.run_id = {"id": "b" * 32, "database": "eoc11c_" + "b" * 32 + "_db",
                       "version": "17.0", "revision": "f" * 40}
        self.settings = {"identity": self.run_id, "iteration": 2, "info": {"company_ids": [1, 2]}, "delay": True}
        self.result = attempt(self.run_id, 2)
        self.activation = self.result["states"][0]

    def check(self):
        readiness.browser.confirm_console(self.result, self.run_id["version"])
        readiness.browser.confirm(self.result, self.settings)

    def test_console_error_fails_stability_even_with_valid_transitions(self):
        data = matrix()
        sample = data["runs"][0]["stages"]["browser"]["attempts"][0]
        sample.update(console_errors=1, error_categories={"worker": 1})
        self.assertEqual(readiness.evaluate([data], {})["stability"], "FAIL")

    def test_stability_requires_offline_and_local_push_evidence(self):
        for version, field, value in (("17.0", "offline_cache", "NOT_APPLICABLE"),
                                      ("18.0", "push_delivery", "PASS"),
                                      ("19.0", "push_delivery", None),
                                      ("20.0", "offline_cache", None),
                                      ("16.0", "push_delivery", "LOCAL_CDP")):
            with self.subTest(version=version, field=field):
                data = matrix()
                row = next(r for r in data["runs"] if r["version"] == version)
                row["stages"]["browser"]["attempts"][0][field] = value
                self.assertEqual(readiness.evaluate([data], {})["stability"], "FAIL")

    def test_worker_and_console_receipts(self):
        self.check()
        for field, bad in (("console_errors", 1), ("console_errors", False),
                           ("error_categories", {"worker": 7}), ("error_categories", {"other": 1}),
                           ("worker_activations", 2), ("worker_activations", None)):
            with (self.subTest(field=field, bad=bad), patch.dict(self.result, {field: bad}),
                  self.assertRaises(ValueError)):
                self.check()

    def test_transient_draft_must_settle_before_reopen(self):
        self.activation["reload"]["initial"] = "draft"
        self.check()
        self.activation["reload"]["value"] = "draft"
        with self.assertRaises(ValueError):
            self.check()

    def test_record_identity_is_immutable(self):
        for key in ("record_id", "reference", "database", "id", "revision", "version", "role", "model", "company"):
            with self.subTest(key=key), patch.dict(self.activation, {key: "different"}), self.assertRaises(ValueError):
                self.check()

    def test_positive_rpc_with_stale_orm_is_insufficient(self):
        for key in ("orm", "final_orm"):
            for item, value in (("id", 1), ("state", "draft"), ("company", 2)):
                with patch.dict(self.activation[key], {item: value}), self.assertRaises(ValueError):
                    self.check()

    def test_backend_alone_cannot_confirm_rendered_state(self):
        for key in ("beforeReload", "persisted", "reopened"):
            with patch.dict(self.activation, {key: "draft"}), self.assertRaises(ValueError):
                self.check()

    def test_rejected_rpc_cannot_pass_with_matching_render(self):
        self.activation["outcome"] = "FAIL"
        with self.assertRaises(ValueError):
            self.check()

    def test_incomplete_or_out_of_order_save(self):
        for key, value in (("kind", "create"), ("method", "create"), ("response_ms", 7), ("outcome", "FAIL")):
            with patch.dict(self.result["saves"][1], {key: value}), self.assertRaises(ValueError):
                self.check()

    def test_replayed_action_or_dispatch_refusal_is_visible(self):
        for key, value in (("actions", ["action_activate"] + self.result["actions"]), ("retries", 1),
                           ("blocked_duplicate_or_wrong_target", True), ("timeout", True)):
            with patch.dict(self.result, {key: value}), self.assertRaises(ValueError):
                self.check()

    def test_delay_and_paint_evidence_is_required(self):
        for key, value in (("released_ms", 10), ("sent_ms", 1), ("frames", 0)):
            with patch.dict(self.activation, {key: value}), self.assertRaises(ValueError):
                self.check()

    def test_negative_attempt_must_be_denied_and_retired(self):
        self.result["negative"]["denied"] = False
        with self.assertRaises(ValueError):
            self.check()
        self.result["negative"]["denied"] = True
        self.result["negative"]["orm"]["state"] = "active"
        with self.assertRaises(ValueError):
            self.check()

    def test_stale_record_on_reopen(self):
        self.result["states"][1]["reopen"]["value"] = "active"
        with self.assertRaises(ValueError):
            self.check()

