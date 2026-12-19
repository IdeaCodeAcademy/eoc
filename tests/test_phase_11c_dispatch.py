"""Offline dispatch tests using synthetic logs, mock transports and disposable directories."""

import json
import tempfile
import threading
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call, patch

from eoc import runtime_matrix as matrix
from eoc.runtime_environment import (
    Limits,
    RuntimeBlocked,
    RuntimeFailure,
    names,
    registry,
)
from eoc.runtime_fixture import MODULE, TESTS, module_version

if __package__:
    from .test_phase_11c_fixtures import records
else:
    from test_phase_11c_fixtures import records


DATABASE = names("a" * 32)[1]
GUIDANCE = Path(__file__).resolve().parents[1] / "evaluations/phase-11c-guidance.json"
COMMON = ("module_installed", "module_version", "model_registered", "fields_registered", "revision_field",
          "views_registered", "menu_registered", "ordinary_user")
ASSET = (*matrix.SECURITY, *matrix.COMPANIES, "population", "relationships", "draft_active_retired",
         "deny_reactivation", "negative_amount", "duplicate_reference")


def suite_log(methods=TESTS, total=14, db=DATABASE):
    """The overall count may include two additional web tests in Odoo 20."""
    prefix = f"2026-12-15 08:30:00,000 7 INFO {db} "
    lines = [f"{prefix}odoo.modules.loading: Module {MODULE} loaded in 0.20s, 42 queries"]
    lines.extend(f"{prefix}odoo.addons.{MODULE}.tests.test_matrix_asset: Starting TestMatrixAsset.{name} ..."
                 for name in methods)
    lines.extend((f"{prefix}odoo.service.server: 12 post-tests in 1.25s",
                  f"{prefix}odoo.tests.result: 0 failed, 0 error(s) of {total} tests when loading database '{db}'"))
    return "\n".join(lines) + "\n"


def asset_receipt(stage="seed"):
    keys = (*COMMON, *ASSET, *(("data_preserved", "functionality") if stage == "upgrade" else ()))
    return {"status": "PASS", "database": DATABASE, "stage": stage, "version": "20.0",
            "addon_version": module_version("20.0", 1 if stage == "seed" else 2),
            "checks": dict.fromkeys(keys, True), "records": records(), "record_count": 3,
            "elapsed_ms": 100, "peak_memory_bytes": 2048,
            "observations": {"security.model": "ir.access", "security.user_groups": "group_ids",
                             "views.list": "list", "views.action": "list,form",
                             "views.form": "form", "views.search": "search"}}


def marker(payload):
    return "EOC_PROBE " + json.dumps(payload) + "\n"


def environment(folder, version="20.0"):
    row = registry()[version]
    fixture = json.loads(GUIDANCE.read_bytes())["series"][version]["revisions"]
    stages = {name: {"status": "NOT_RUN"} for name in matrix.STAGES}
    stages["source"]["status"] = "PASS"
    data = {"database": DATABASE, "id": "a" * 32, "version": version, "stages": stages,
            "edition": "community", "revision": row["revision"], "cleanup": {"status": "NOT_RUN"},
            "fixtures": {k: {"sha256": v["sha256"], "version": v["module_version"]} for k, v in fixture.items()}}
    env = Mock(folder=folder, version=version, row=row, data=data, browser=False, work=folder)
    env.database.return_value = env.runtime_identity.return_value = {"status": "PASS"}
    env.run.return_value = "1040 /var/lib/postgresql/data"
    env.finish.return_value = {"status": "PASS", "workspace_removed": True}
    return env


class DispatchTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.env = environment(self.root)
        self.cancelled = threading.Event()

    def test_named_tests_and_optional_wrapper_counts(self):
        warning = f"2026-12-15 08:30:01,002 7 WARNING {DATABASE} odoo.tools: markdown2 is not installed\n"
        for total in (12, 14):
            result = matrix.tests(suite_log(total=total) + warning, DATABASE)
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["native_methods"], 12)
            self.assertEqual(result["total"], total)
            self.assertEqual(result["warning_count"], 1)
            self.assertEqual(result["warning_sources"], ["odoo.tools"])
            self.assertTrue(result["optional_markdown2_missing"])
            self.assertEqual(result["post_tests_seconds"], 1.25)

    def test_zero_wrong_database_skip_and_bad_test_evidence(self):
        clean = suite_log()
        samples = {
            "empty": "", "no native": suite_log((), 14), "zero": suite_log((), 0),
            "too few": suite_log(total=11), "missing": suite_log(TESTS[:-1]),
            "other database": suite_log(db=names("b" * 32)[1]), "mixed summaries": clean + clean,
            "missing install": clean.replace(f"Module {MODULE} loaded", "Module sale loaded"),
            "wrong module": clean.replace(f"addons.{MODULE}.", "addons.sale."),
            "failure": clean.replace("0 failed", "1 failed"), "exception": clean.replace("0 error", "1 error"),
            "skip": clean + "TestMatrixAsset.test_registered skipped: missing feature\n",
            "trace": clean + "Traceback (most recent call last):\n", "error log": clean + " 7 ERROR odoo: failed",
            "duplicate start": suite_log((*TESTS, TESTS[0])),
        }
        for key, text in samples.items():
            with self.subTest(case=key), self.assertRaises(RuntimeFailure):
                matrix.tests(text, DATABASE)

    def test_install_and_upgrade_verify_hashes_and_recheck_population(self):
        self.env.data["stages"]["seed"] = asset_receipt()
        self.env.odoo.side_effect = [suite_log(), suite_log(), marker(asset_receipt("upgrade"))]
        installed = matrix.suite(self.env)
        upgraded = matrix.suite(self.env, True)
        self.assertEqual(installed["module_version"], "20.0.1.0.0")
        self.assertEqual(upgraded["suite"]["module_version"], "20.0.1.1.0")
        self.assertEqual(upgraded["records"], self.env.data["stages"]["seed"]["records"])
        self.env.activate.assert_called_once_with(2)
        self.assertEqual(self.env.verify.call_args_list, [call(1), call(1), call(2), call(2)])
        for invocation, flag in zip(self.env.odoo.call_args_list[:2], ("-i", "-u"), strict=True):
            self.assertEqual(invocation.args[1], [flag, MODULE, "--stop-after-init", "--test-tags", "/" + MODULE])

    def test_observation_identity_and_shape_rejections(self):
        valid = asset_receipt()
        line = marker(valid)
        for raw in ("", line * 2, "EOC_PROBE []", "EOC_PROBE {malformed"):
            with self.subTest(raw=raw[:15]), self.assertRaises(RuntimeFailure):
                self.env.odoo.return_value = raw
                matrix.observation(self.env, "seed")
        changes = ({"version": "19.0"}, {"database": names("b" * 32)[1]}, {"stage": "upgrade"},
                   {"addon_version": "20.0.1.1.0"}, {"status": "FAIL"}, {"record_count": 0}, {"records": []},
                   {"checks": {}}, {"checks": ["unexpected"]}, {"checks": {"module_installed": True}},
                   {"checks": {**valid["checks"], "ordinary_user": 1}},
                   {"checks": {**valid["checks"], "ordinary_user": False}})
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.env.odoo.return_value = marker({**valid, **change})
                matrix.observation(self.env, "seed")

    def test_observations_preserve_actual_failures_and_reject_changed_ids(self):
        denial = asset_receipt()
        denial["checks"]["deny_delete"] = False
        denial["status"] = "FAIL"
        self.env.odoo.return_value = marker(denial)
        observed = matrix.observation(self.env, "seed")
        self.assertEqual(observed["status"], "FAIL")
        self.assertFalse(observed["checks"]["deny_delete"])
        upgraded = asset_receipt("upgrade")
        upgraded["records"][0]["row_id"] = 100
        self.env.odoo.return_value = marker(upgraded)
        with self.assertRaises(RuntimeFailure):
            matrix.observation(self.env, "upgrade", records())

    def test_stage_specific_missing_assertions_are_rejected(self):
        for stage, required in (("purchase", "equal"), ("concurrency", "lifecycle_overlap"),
                                ("browser", "browser_company_fixture"), ("transfer", "target_default")):
            partial = asset_receipt("upgrade")
            partial["stage"] = stage
            partial["checks"] = dict.fromkeys(matrix.COMMON | matrix.EXPECTED[stage], True)
            del partial["checks"][required]
            self.env.odoo.return_value = marker(partial)
            payload = records() if stage == "transfer" else None
            if stage == "browser":
                payload = {"password": "disposable test input"}
            with self.subTest(stage=stage), self.assertRaises(RuntimeFailure):
                matrix.observation(self.env, stage, payload)

    def test_purchase_requires_20_company_controls(self):
        receipt = asset_receipt("upgrade")
        receipt["stage"] = "purchase"
        receipt["checks"] = dict.fromkeys(matrix.COMMON | matrix.EXPECTED["purchase"], True)
        self.env.odoo.return_value = marker(receipt)
        with self.assertRaises(RuntimeFailure):
            matrix.observation(self.env, "purchase")
        for version in ("19.0", "20.0"):
            target = environment(self.root, version)
            receipt.update(version=version, addon_version=module_version(version, 2))
            if version == "20.0":
                receipt["checks"].update(dict.fromkeys(matrix.PURCHASE_20, True))
            target.odoo.return_value = marker(receipt)
            self.assertEqual(matrix.observation(target, "purchase")["status"], "PASS")

    def test_browser_requires_ready_accounts_and_returns_only_the_adapter_receipt(self):
        info = {"status": "PASS", "checks": {"browser_ready": True, "browser_company_fixture": True}}
        result = {"status": "PASS", "checks": {"login": True}}
        with (patch.object(matrix, "observation", return_value=info) as setup,
              patch.object(matrix, "check_browser", return_value=result) as adapter):
            self.assertEqual(matrix.browser(self.env), result)
            one_time = setup.call_args.args[2]["password"]
            adapter.assert_called_once_with(self.env, info, one_time)
            self.assertNotIn(one_time, json.dumps(result))
            info["checks"]["browser_ready"] = False
            info["status"] = "FAIL"
            with self.assertRaises(RuntimeFailure):
                matrix.browser(self.env)
            self.assertEqual(adapter.call_count, 1)
            self.assertNotEqual(one_time, setup.call_args.args[2]["password"])

    def test_static_guidance_requires_both_fixture_hashes_and_revision(self):
        self.assertEqual(matrix.static_checks(self.env)["status"], "PASS")
        for field in ("version", "sha256"):
            with self.subTest(field=field), self.assertRaises(RuntimeBlocked):
                env = environment(self.root)
                env.data["fixtures"]["1"][field] = "unexpected"
                matrix.static_checks(env)
        del self.env.data["fixtures"]["2"]
        with self.assertRaises(RuntimeBlocked):
            matrix.static_checks(self.env)
        env = environment(self.root)
        env.row["revision"] = "b" * 40
        with self.assertRaises(RuntimeBlocked):
            matrix.static_checks(env)

    def test_incomplete_standard_registry_is_refused(self):
        if __package__:
            from .test_phase_11c1_identity import standard_receipt
        else:
            from test_phase_11c1_identity import standard_receipt

        report = standard_receipt(self.env)
        self.env.odoo.side_effect = ["", marker(report)]
        self.assertEqual(matrix.standard(self.env)["status"], "PASS")
        report["registered"]["purchase"] = False
        self.env.odoo.side_effect = ["", marker(report)]
        with self.assertRaises(RuntimeFailure):
            matrix.standard(self.env)


    def test_transfer_links_distinct_sources_and_exact_checks(self):
        previous = [self.source(version) for version in matrix.MAPPING]

        def observed(env, stage, payload, label):
            version = label.removeprefix("transfer-")
            self.assertEqual(stage, "transfer")
            self.assertEqual(payload, records())
            checks = matrix.mapping_plan(env.work, version)["required_checks"]
            return {"status": "PASS", "checks": dict.fromkeys(checks, True),
                    "source_count": 3, "target_count": 3, "exceptions": [], "unmapped": []}

        with patch.object(matrix, "observation", side_effect=observed) as probe:
            result = matrix.transfer(self.env, previous)
            self.assertEqual(probe.call_count, len(previous))
            self.assertEqual(result["status"], "PASS")
            for source in previous:
                receipt = result["directions"][source["version"]]
                self.assertEqual(receipt["source_run"], source["id"])
                self.assertEqual(receipt["source_revision"], source["revision"])
            self.assertEqual(matrix.transfer(self.env, previous[:1])["status"], "PARTIAL")
        with (patch.object(matrix, "observation", return_value={"status": "PASS", "checks": {"counts": True}}),
              self.assertRaises(RuntimeFailure)):
            matrix.transfer(self.env, previous)

    def source(self, version="19.0"):
        data = environment(self.root, version).data
        identity = version[:2] * 16
        data.update(id=identity, database=names(identity)[1], cleanup={"status": "PASS"})
        for stage in ("seed", "upgrade"):
            data["stages"][stage] = {"status": "PASS", "records": records()}
        return data

    def test_transfer_requires_clean_source_and_preserved_identifiers(self):
        source = self.source()
        dirty = self.source()
        dirty["cleanup"]["status"] = "FAIL"
        with patch.object(matrix, "observation") as probe:
            for prior in ([], [dirty], [source, dirty]):
                self.assertEqual(matrix.transfer(self.env, prior)["status"], "BLOCKED")
            for mismatch in ({"database": DATABASE}, {"revision": "b" * 40}, {"edition": "enterprise"}):
                with self.subTest(mismatch=mismatch), self.assertRaises(RuntimeBlocked):
                    matrix.transfer(self.env, [{**source, **mismatch}])
            changed = self.source()
            changed["fixtures"]["1"]["sha256"] = "0" * 64
            with self.assertRaises(RuntimeBlocked):
                matrix.transfer(self.env, [changed])
            changed = self.source()
            changed["stages"]["upgrade"]["records"][0]["row_id"] = 99
            with self.assertRaises(RuntimeFailure):
                matrix.transfer(self.env, [changed])
            probe.assert_not_called()

    def test_stage_failure_stops_dependent_work_and_keeps_independent_results(self):
        self.env.odoo.return_value = suite_log((), 0)
        matrix.dispatch(self.env, [], self.cancelled)
        stages = self.env.data["stages"]
        self.assertEqual(stages["install"]["status"], "FAIL")
        self.assertEqual(stages["install"]["test"]["native_methods"], 0)
        self.assertEqual(stages["seed"]["status"], "NOT_RUN")
        self.assertEqual(stages["upgrade"]["status"], "NOT_RUN")
        self.assertEqual(matrix._overall(self.env.data), "FAIL")
        self.env.activate.assert_not_called()
        self.env.run.assert_not_called()

    def test_failed_standard_install_blocks_purchase_but_retains_other_stages(self):
        self.env.odoo.side_effect = [suite_log(), suite_log()]
        with patch.object(matrix, "observation", side_effect=[
                asset_receipt(), asset_receipt("upgrade"), {"status": "PASS", "peak_memory_bytes": 4096},
        ]) as probe, patch.object(matrix, "standard", side_effect=RuntimeFailure("Registry missing")):
            matrix.dispatch(self.env, [], self.cancelled)
        self.assertEqual([x.args[1] for x in probe.call_args_list], ["seed", "upgrade", "concurrency"])
        stages = self.env.data["stages"]
        for stage in ("security", "companies", "preservation", "concurrency"):
            self.assertEqual(stages[stage]["status"], "PASS")
        self.assertEqual(stages["preservation"]["count"], 3)
        self.assertEqual(stages["standard"]["status"], "FAIL")
        self.assertEqual(stages["purchase"]["status"], "NOT_RUN")
        self.assertEqual(stages["transfer"]["status"], "BLOCKED")
        self.assertEqual(stages["browser"]["status"], "NOT_RUN")
        self.assertEqual(self.env.data["peak_probe_bytes"], 4096)
        self.assertEqual(self.env.data["db_storage_kib"], 1040)
        self.assertEqual(matrix._overall(self.env.data), "FAIL")

    def test_security_claim_requires_both_revisions(self):
        data = self.env.data
        data["stages"].update(seed=asset_receipt(), upgrade=asset_receipt("upgrade"))
        for stage in ("seed", "upgrade"):
            data["stages"][stage]["checks"]["deny_read"] = False
            self.assertEqual(matrix.both_revisions(data, matrix.SECURITY)["status"], "FAIL")
            self.assertEqual(matrix.both_revisions(data, matrix.COMPANIES)["status"], "PASS")
            data["stages"][stage]["checks"]["deny_read"] = True

    def test_incomplete_matrix_status_distinguishes_unsupported_stages(self):
        data = self.env.data
        stages = data["stages"]
        for value in stages.values():
            value["status"] = "PASS"
        self.assertEqual(matrix._overall(data), "PASS")
        stages["transfer"]["status"] = "NOT_RUN"
        self.assertEqual(matrix._overall(data), "PARTIAL")
        data["version"] = "19.0"
        self.assertEqual(matrix._overall(data), "PASS")
        stages["browser"]["status"] = "BLOCKED"
        self.assertEqual(matrix._overall(data), "PARTIAL")
        stages["install"]["status"] = "BLOCKED"
        self.assertEqual(matrix._overall(data), "BLOCKED")
        stages["database"]["status"] = "FAIL"
        self.assertEqual(matrix._overall(data), "FAIL")

    def execute(self):
        with (patch.object(matrix, "Environment", return_value=self.env),
              patch.object(matrix, "lease", return_value=nullcontext()),
              patch.object(matrix, "history", return_value=[])):
            return matrix.execute(self.root, self.root, self.env.row, Limits(), False, self.cancelled)

    def test_cancellation_joins_cleanup_before_propagating_interrupt(self):
        def stop_after_database():
            self.cancelled.set()
            return {"status": "PASS"}

        self.env.database.side_effect = stop_after_database
        with self.assertRaises(KeyboardInterrupt):
            self.execute()
        self.assertTrue(self.cancelled.is_set())
        self.env.finish.assert_called_once_with()
        self.env.runtime_identity.assert_not_called()
        self.env.odoo.assert_not_called()
        self.assertEqual(self.env.data["status"], "CANCELLED")
        self.assertEqual(self.env.data["cleanup"]["status"], "PASS")
        self.assertEqual(self.env.method_calls[-1], call.persist())

    def test_setup_error_is_redacted_and_cleanup_failure_is_terminal(self):
        self.env.prepare.side_effect = OSError("private local detail")
        result = self.execute()
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["stages"]["source"], {"status": "FAIL", "error": "OSError"})
        self.assertNotIn("private local detail", json.dumps(result))
        self.env.finish.assert_called_once_with()
        for error in (RuntimeBlocked("Owner changed"), {"status": "FAIL"}):
            self.env = environment(self.root)
            self.env.prepare.side_effect = RuntimeBlocked("Source unavailable")
            self.env.finish.side_effect = [error]
            result = self.execute()
            self.assertEqual(result["stages"]["source"]["status"], "BLOCKED")
            self.assertEqual(result["status"], "FAIL")
            self.assertNotEqual(result["cleanup"]["status"], "PASS")

    def test_unapproved_and_ambiguous_runs_rejected_before_execution(self):
        with patch.object(matrix, "execute") as execute:
            for versions, sources, authorized in ((["20.0"], self.root, False), (["20.0"], self.root, 1),
                                                   ([], self.root, True), (["14.0"], self.root, True),
                                                   (["20.0", "20.0"], self.root, True), (["20.0"], Path("."), True)):
                with self.subTest(versions=versions, authorization=authorized), self.assertRaises(RuntimeBlocked):
                    matrix.validate(self.root, sources, versions, Limits(), authorized=authorized)
            execute.assert_not_called()

    def test_target_is_dispatched_after_all_mapping_sources(self):
        def observed(project, sources, row, limits, browser, cancelled):
            self.assertTrue(browser)
            self.assertFalse(cancelled.is_set())
            return {"version": row["series"], "status": "PARTIAL" if row["series"] == "19.0" else "PASS"}

        for concurrency in (1, 2):
            with patch.object(matrix, "execute", side_effect=observed) as execute:
                result = matrix.validate(self.root, self.root, ["20.0", "19.0", "16.0"],
                                         Limits(concurrency=concurrency), browser=True, authorized=True)
                self.assertEqual(result["status"], "PARTIAL")
                self.assertEqual([r["version"] for r in result["runs"]], ["19.0", "16.0", "20.0"])
                self.assertEqual(execute.call_args_list[-1].args[2]["series"], "20.0")

    def test_worker_interrupt_cancels_later_mapping_target(self):
        with (patch.object(matrix, "execute", side_effect=KeyboardInterrupt) as execute,
              self.assertRaises(KeyboardInterrupt)):
            matrix.validate(self.root, self.root, ["20.0", "19.0"], Limits(concurrency=2), authorized=True)
        self.assertEqual(execute.call_count, 1)
        self.assertEqual(execute.call_args.args[2]["series"], "19.0")
        self.assertTrue(execute.call_args.args[-1].is_set())

