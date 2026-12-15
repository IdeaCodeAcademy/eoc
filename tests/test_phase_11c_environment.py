"""Offline matrix guard tests. No Docker, Odoo, network, archive command or live database."""

import copy
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eoc import runtime_environment as runtime
from eoc.runner_runtime import RuntimeBlocked, RuntimeFailure

EMPTY = {"containers": 0, "networks": 0, "volumes": 0}


class OfflineCase(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("unexpected external command")))
        self.docker = self.enterContext(patch.object(runtime.runner, "_docker", return_value=["docker-fixture"]))
        self.probe = self.enterContext(patch.object(runtime.runner, "_probe", side_effect=AssertionError("unplanned probe")))
        self.step = self.enterContext(patch.object(runtime.runner, "_step", side_effect=AssertionError("unplanned step")))
        self.row = runtime.registry()["20.0"]


class RegistryTests(OfflineCase):
    def test_current_community_pins_and_unsupported_series(self):
        rows = runtime.registry()
        self.assertEqual(set(rows), {"16.0", "17.0", "18.0", "19.0", "20.0"})
        for series, row in rows.items():
            with self.subTest(series=series):
                self.assertEqual(row["revision"], runtime.profile(series)["revision"])
                self.assertEqual(row["edition"], "community")
                self.assertRegex(row["references"]["odoo/release.py"], runtime.DIGEST)
        self.assertNotIn("15.0", rows)
        self.assertNotIn("21.0", rows)

    def test_registry_rejects_unreviewed_or_incomplete_entries(self):
        base = {"schema": 1, "community": runtime.registry()}
        target = self.project / "versions/runtime.json"
        target.parent.mkdir()
        with patch.object(runtime, "resource_root", return_value=self.project):
            for change in ({"series": "19.0"}, {"edition": "enterprise"}, {"revision": "a" * 40},
                           {"image": "odoo:latest"}, {"archive_sha256": "unverified"}, {"python_min": "2.7"},
                           {"postgres_min": 99}, {"no_demo": "--demo"}, {"references": {}},
                           {"references": {**self.row["references"], "odoo/release.py": "bad"}}):
                item = copy.deepcopy(base)
                item["community"]["20.0"].update(change)
                target.write_text(json.dumps(item), encoding="utf-8")
                with self.subTest(change=change), self.assertRaises(RuntimeBlocked):
                    runtime.registry()
            del base["community"]["16.0"]
            target.write_text(json.dumps(base), encoding="utf-8")
            with self.assertRaises(RuntimeBlocked):
                runtime.registry()

    def test_image_inspection_distinguishes_emulation_and_never_pulls(self):
        for arch, mode in (("arm64", "native ISA in Docker"), ("amd64", "cross-architecture")):
            image = f"sha256:{'a' * 64} linux {arch}".encode()
            self.probe.reset_mock()
            self.probe.side_effect = [b"28.0.0", b"2.39.0", image, image]
            with (self.subTest(arch=arch), patch.object(runtime.sys, "platform", "linux"),
                  patch.object(runtime.platform, "machine", return_value="aarch64")):
                found = runtime.images(self.row)
                self.assertEqual(found["cpu_mode"], mode)
                commands = [call.args[0] for call in self.probe.call_args_list]
                self.assertEqual([cmd[1:4] for cmd in commands[2:]],
                                 [["image", "inspect", self.row["image"]],
                                  ["image", "inspect", runtime.runner.POSTGRES_IMAGE]])
                self.assertFalse(any("pull" in cmd for cmd in commands))

    def test_absent_image_invalid_digest_or_wrong_guest_os_is_blocked(self):
        with patch.object(runtime.sys, "platform", "linux"):
            with self.assertRaises(RuntimeBlocked):
                runtime.images({**self.row, "image": None})
            self.docker.assert_not_called()
            for value in (b"missing linux arm64", f"sha256:{'b' * 64} windows amd64".encode()):
                self.probe.side_effect = [b"28.0.0", b"2.39.0", value]
                with self.subTest(value=value), self.assertRaises(RuntimeBlocked):
                    runtime.images(self.row)

    def test_namespace_and_observation_shape(self):
        self.assertEqual(runtime.names("f" * 32), ("eoc11c_" + "f" * 32, "eoc11c_" + "f" * 32 + "_db"))
        for token in (None, True, "../a", "A" * 32, "0" * 31, "b" * 33):
            with self.subTest(token=token), self.assertRaises(RuntimeBlocked):
                runtime.names(token)
        self.assertEqual(runtime.marker('log\nEOC_PROBE {"value":1}\n'), {"value": 1})
        for text in ("", "EOC_PROBE []", "EOC_PROBE {", "EOC_PROBE {}\nEOC_PROBE {}"):
            with self.subTest(text=text), self.assertRaises(RuntimeFailure):
                runtime.marker(text)

    def test_limits_are_integral_and_bound_total_memory(self):
        for key, low, high in (("timeout", 10, 1800), ("initialization", 30, 900), ("storage_mb", 512, 8192),
                               ("log_mb", 1, 4), ("memory_mb", 1024, 4096), ("concurrency", 1, 2)):
            for value in (low, high):
                self.assertEqual(getattr(runtime.Limits(**{key: value}), key), value)
            for value in (True, low - 1, high + 1, float(low)):
                with self.subTest(key=key, value=value), self.assertRaises(RuntimeBlocked):
                    runtime.Limits(**{key: value})
        runtime.Limits(memory_mb=2640, concurrency=2)
        with self.assertRaisesRegex(RuntimeBlocked, "memory"):
            runtime.Limits(memory_mb=2641, concurrency=2)

    def test_isolation_and_resource_caps_survive_browser_mode(self):
        token = "b" * 32
        _, database = runtime.names(token)
        owner = "matrix-" + token
        limits = runtime.Limits(memory_mb=1500, log_mb=2)
        for browser in (False, True):
            config = runtime.configuration(self.row, owner, database, "fixture", limits, browser)
            self.assertTrue(config["networks"]["private"]["internal"])
            for section in ("networks", "services", "volumes"):
                for item in config[section].values():
                    self.assertEqual(item["labels"]["eoc.runner.owner"], owner)
            for service in config["services"].values():
                self.assertEqual(service["pull_policy"], "never")
                self.assertNotIn("ports", service)
                self.assertEqual(service["networks"], ["private"])
                self.assertEqual(service["logging"]["options"], {"max-file": "1", "max-size": "2m"})
            app = config["services"]["odoo"]
            self.assertTrue(app["read_only"])
            self.assertEqual(app["cap_drop"], ["ALL"])
            self.assertIn("no-new-privileges:true", app["security_opt"])
            self.assertEqual((app["mem_limit"], app["cpus"], app["pids_limit"]), ("1500m", 2, 256))
            self.assertTrue(all(v.endswith(":ro") for v in app["volumes"] if v.startswith("./")))
            self.assertEqual(app.get("command"), ["-c", "/etc/eoc.conf", "-d", database] if browser else None)

    def test_archive_integrity_and_space_checked_before_extraction(self):
        base = self.project / self.row["series"]
        base.mkdir()
        raw = base / "community.tar.gz"
        raw.write_bytes(b"synthetic archive")
        work = self.project / "staging"
        work.mkdir()
        limits = runtime.Limits(storage_mb=512)
        with (patch.object(runtime.shutil, "disk_usage", return_value=SimpleNamespace(free=1)),
              self.assertRaisesRegex(RuntimeBlocked, "space")):
            runtime.stage_archive(self.project, self.row, work, limits)
        with patch.object(runtime.shutil, "disk_usage", return_value=SimpleNamespace(free=2**34)):
            with self.assertRaisesRegex(RuntimeBlocked, "digest"):
                runtime.stage_archive(self.project, self.row, work, limits)
            row = {**self.row, "archive_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(), "source_bytes": 2**30}
            with self.assertRaisesRegex(RuntimeBlocked, "budget"):
                runtime.stage_archive(self.project, row, work, limits)
        self.probe.assert_not_called()

    def test_extracted_reference_mismatch_blocks_staging(self):
        raw = self.project / self.row["series"] / "community.tar.gz"
        raw.parent.mkdir()
        raw.write_bytes(b"synthetic fixture")
        work = self.project / "work"
        work.mkdir()
        row = {**self.row, "archive_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(), "source_bytes": 1}

        def extract(command, *, timeout):
            self.assertEqual(command[0], "fixture-tar")
            self.assertEqual(timeout, 77)
            self.assertIn(f"odoo-{row['revision']}/odoo", command)
            source = work / "source/odoo/release.py"
            source.parent.mkdir()
            source.write_text("unreviewed bytes", encoding="utf-8")

        self.probe.side_effect = extract
        with (patch.object(runtime.runner, "_command", return_value="fixture-tar"),
              patch.object(runtime.shutil, "disk_usage", return_value=SimpleNamespace(free=2**34)),
              self.assertRaisesRegex(RuntimeBlocked, "do not agree")):
            runtime.stage_archive(self.project, row, work, runtime.Limits(initialization=77))


@unittest.skipUnless(os.name == "posix", "Matrix workspace ownership and leases are POSIX-only")
class WorkspaceTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.env = runtime.Environment(self.project, self.row, runtime.Limits(log_mb=1), False)
        self.token = self.env.data["id"]

    def workspace(self, *, docker=False):
        self.env.work.mkdir(mode=0o700)
        self.marker = self.env.work / "owned.json"
        runtime.save(self.marker, {key: self.env.data[key] for key in ("owner", "project")})
        self.env.data["docker_authorized"] = docker
        self.env.persist()

    def cleanup_run(self):
        return runtime.cleanup(self.project, self.token, authorized=True)

    def test_private_receipts_reject_unsafe_modes_links_and_owners(self):
        self.env.persist()
        receipt = self.env.receipt
        self.assertEqual(runtime.read(receipt), self.env.data)
        with (patch.object(runtime.os, "getuid", return_value=os.getuid() + 1), self.assertRaises(RuntimeBlocked)):
            runtime.read(receipt)
        link = self.project / "redirect"
        link.symlink_to(receipt)
        with self.assertRaises(RuntimeBlocked):
            runtime.read(link)
        link.unlink()
        link.hardlink_to(receipt)
        with self.assertRaises(RuntimeBlocked):
            runtime.read(receipt)
        link.unlink()
        receipt.chmod(0o644)
        with self.assertRaises(RuntimeBlocked):
            runtime.read(receipt)
        self.env.folder.chmod(0o755)
        with self.assertRaises(RuntimeBlocked):
            runtime.storage(self.project)

    def test_interrupted_receipt_write_preserves_prior_bytes(self):
        self.env.persist()
        original = self.env.receipt.read_bytes()
        with (patch.object(runtime.os, "replace", side_effect=PermissionError),
              self.assertRaises(PermissionError)):
            runtime.save(self.env.receipt, {"status": "incomplete"})
        self.assertEqual(self.env.receipt.read_bytes(), original)
        self.assertEqual(list(self.env.folder.iterdir()), [self.env.receipt])

    def test_active_lease_blocks_recovery_then_interrupted_work_is_cleaned_once(self):
        self.workspace()
        with runtime.lease(self.env.folder, self.token), self.assertRaises(RuntimeBlocked):
            self.cleanup_run()
        self.assertTrue(self.marker.exists())
        result = self.cleanup_run()
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["workspace_removed"])
        self.assertEqual(runtime.history(self.project)[0]["status"], "INTERRUPTED")
        self.assertTrue(self.cleanup_run()["workspace_removed"])
        self.docker.assert_not_called()

    def test_recovery_rejects_missing_authorization_and_foreign_identifiers(self):
        self.workspace(docker=True)
        for authorization in (False, 1, "yes"):
            with self.subTest(authorization=authorization), self.assertRaises(RuntimeBlocked):
                runtime.cleanup(self.project, self.token, authorized=authorization)
        for field, value in (("id", "0" * 32), ("database", "foreign_db"), ("project", "0" * 64),
                             ("owner", "foreign"), ("compose_project", "foreign"), ("docker_authorized", "true")):
            runtime.save(self.env.receipt, {**self.env.data, field: value})
            with self.subTest(field=field), self.assertRaises(RuntimeBlocked):
                self.cleanup_run()
            self.assertTrue(self.marker.exists())
        self.probe.assert_not_called()

    def test_private_marker_verified_before_docker_mutation(self):
        self.workspace(docker=True)
        runtime.save(self.marker, {"owner": "foreign", "project": self.env.data["project"]})
        with self.assertRaises(RuntimeBlocked):
            self.cleanup_run()
        self.assertTrue(self.marker.exists())
        self.probe.assert_not_called()

    def test_redirected_workspace_cannot_transfer_removal_rights(self):
        self.workspace(docker=True)
        other = self.project / "foreign"
        self.env.work.rename(other)
        self.env.work.symlink_to(other, target_is_directory=True)
        with self.assertRaises(RuntimeBlocked):
            self.cleanup_run()
        self.assertTrue((other / "owned.json").is_file())
        self.probe.assert_not_called()

    def test_foreign_history_rejected_before_reporting(self):
        self.env.persist()
        self.assertEqual(runtime.history(self.project), [self.env.data])
        runtime.save(self.env.receipt, {**self.env.data, "project": "f" * 64})
        with self.assertRaises(RuntimeBlocked):
            runtime.history(self.project)

    def test_foreign_compose_labels_prevent_cleanup(self):
        self.workspace(docker=True)

        def probe(command, **kwargs):
            self.assertNotIn("rm", command)
            return b"" if any("eoc.runner.owner=" in part for part in command) else b"foreign\n"

        self.probe.side_effect = probe
        with self.assertRaises(RuntimeBlocked):
            self.cleanup_run()
        self.assertTrue(self.marker.exists())

    def test_exact_ids_rechecked_even_when_resource_count_is_unchanged(self):
        self.workspace(docker=True)
        seen = []

        def probe(command, **kwargs):
            self.assertNotIn("rm", command)
            if "ps" in command:
                seen.append(command)
                return b"before\n" if len(seen) == 1 else b"replacement\n"
            return b""

        self.probe.side_effect = probe
        with (patch.object(runtime.runner, "_read_owned", return_value={**EMPTY, "containers": 1}),
              self.assertRaises(RuntimeBlocked)):
            self.cleanup_run()
        self.assertTrue(self.marker.exists())

    def test_owned_cleanup_removes_only_verified_resources_and_rechecks(self):
        self.workspace(docker=True)
        active = {"containers": "a" * 12, "networks": "b" * 12, "volumes": self.env.name + "_database"}
        removed = []

        def probe(command, **kwargs):
            if "rm" in command:
                item = command[-1]
                self.assertEqual(kwargs["timeout"], 40)
                self.assertIn(item, active.values())
                removed.append(item)
                del active[next(k for k, v in active.items() if v == item)]
                return b""
            kind = {"ps": "containers", "network": "networks", "volume": "volumes"}[command[1]]
            if not any(arg.startswith("name=") for arg in command):
                self.assertIn("label=com.docker.compose.project=" + self.env.name, command)
            return active.get(kind, "").encode()

        self.probe.side_effect = probe
        report = self.cleanup_run()
        self.assertEqual(report["before"], dict.fromkeys(EMPTY, 1))
        self.assertEqual(report["after"], EMPTY)
        self.assertEqual(len(removed), 3)
        self.assertFalse(active)
        self.assertFalse(self.env.work.exists())

    def test_incomplete_resource_cleanup_keeps_workspace_for_retry(self):
        self.workspace(docker=True)
        before = self.env.receipt.read_bytes()
        self.probe.side_effect = None
        self.probe.return_value = b""
        with (patch.object(runtime.runner, "_read_owned", side_effect=[EMPTY, {**EMPTY, "volumes": 1}]),
              self.assertRaisesRegex(RuntimeBlocked, "Incomplete cleanup")):
            self.cleanup_run()
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.env.receipt.read_bytes(), before)
        self.assertEqual(self.cleanup_run()["status"], "PASS")

    def test_prepare_uses_exclusive_namespace_and_does_not_persist_secrets(self):
        identity = {"odoo": {"id": "sha256:" + "a" * 64}}
        with (patch.object(runtime, "images", return_value=identity),
              patch.object(runtime.runner, "_read_owned", return_value={**EMPTY, "volumes": 1}) as owned,
              patch.object(runtime, "stage_archive", return_value={"revision": self.row["revision"]}) as stage):
            with self.assertRaises(RuntimeBlocked):
                self.env.prepare(self.project)
            stage.assert_not_called()
            self.assertFalse(self.env.work.exists())
            owned.return_value = EMPTY
            self.env.prepare(self.project)
        self.assertNotIn(self.env.password, self.env.receipt.read_text(encoding="utf-8"))
        self.assertIn(f"dbfilter = ^{self.env.data['database']}$", (self.env.work / "odoo.conf").read_text())
        self.env.verify(1)
        self.env.activate(2)
        (self.env.work / "addons" / runtime.MODULE / "__init__.py").write_bytes(b"# changed\n")
        with self.assertRaisesRegex(RuntimeBlocked, "Fixture"):
            self.env.verify(2)

    def test_changed_compose_and_environment_override_stop_execution(self):
        self.workspace()
        compose = self.env.work / "compose.json"
        compose.write_bytes(b"original")
        self.env.compose_hash = hashlib.sha256(compose.read_bytes()).hexdigest()
        compose.write_bytes(b"changed")
        with self.assertRaises(RuntimeBlocked):
            self.env.run("probe", ["version"])
        compose.write_bytes(b"original")
        (self.env.work / ".env").touch()
        with self.assertRaises(RuntimeBlocked):
            self.env.run("probe", ["version"])
        self.step.assert_not_called()

    def test_step_interruption_persists_receipt_and_oversized_log_is_blocked(self):
        self.workspace()
        compose = self.env.work / "compose.json"
        compose.write_bytes(b"original")
        self.env.compose_hash = hashlib.sha256(compose.read_bytes()).hexdigest()
        self.env.data["progress"] = "synthetic"
        self.step.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.env.run("probe", ["version"])
        self.assertEqual(runtime.read(self.env.receipt)["progress"], "synthetic")
        self.step.side_effect = None
        self.step.return_value = "x" * (1024**2 + 1)
        with self.assertRaisesRegex(RuntimeBlocked, "Log"):
            self.env.run("probe", ["version"])

    def test_wrong_database_never_reaches_runner(self):
        self.env.data["database"] = "foreign_db"
        with patch.object(self.env, "run") as invoke:
            with self.assertRaises(RuntimeBlocked):
                self.env.database()
            with self.assertRaises(RuntimeBlocked):
                self.env.odoo("install", ["-i", runtime.MODULE])
            invoke.assert_not_called()

    def test_odoo_arguments_pin_database_and_record_process_memory(self):
        self.env.data["steps"].append({})
        with patch.object(self.env, "run", return_value="EOC_PEAK 131072\n") as invoke:
            self.env.odoo("probe", [], shell="print(1)")
        command = invoke.call_args.args[1]
        self.assertEqual(command[command.index("-d") + 1], self.env.data["database"])
        self.assertIn(self.row["no_demo"], command)
        self.assertIn("--no-http", command)
        self.assertEqual(invoke.call_args.kwargs["stdin"], b"print(1)")
        self.assertEqual(self.env.data["steps"][-1]["peak_memory_bytes"], 131072)

    def test_only_fresh_database_on_approved_server_can_be_created(self):
        self.env.data["identity"] = {}
        for version, count in (("11.5", "0"), ("17.3", "1")):
            with (self.subTest(version=version, count=count), patch.object(self.env, "run", side_effect=["", version, count]) as invoke,
                  self.assertRaises(RuntimeBlocked)):
                self.env.database()
            self.assertNotIn("create-db", [c.args[0] for c in invoke.call_args_list])
        with patch.object(self.env, "run", side_effect=["", "17.3", "0", ""]) as invoke:
            self.assertTrue(self.env.database()["fresh"])
            self.assertEqual(invoke.call_args.args[1][-1], self.env.data["database"])
            self.assertIn("template0", invoke.call_args.args[1])

    def test_observed_release_origin_revision_series_and_interpreter_must_match(self):
        self.env.data["identity"] = {}
        identity = {"release": "/opt/community/odoo/release.py", "version": "20.0", "architecture": "aarch64",
                    "digest": self.row["references"]["odoo/release.py"], "python": "3.12.4"}
        for field, value in (("digest", "a" * 64), ("release", "/other/release.py"),
                             ("version", "19.0"), ("python", "3.9.1")):
            output = "EOC_ID " + json.dumps({**identity, field: value})
            with (self.subTest(field=field), patch.object(self.env, "run", return_value=output),
                  self.assertRaises(RuntimeBlocked)):
                self.env.runtime_identity()
            self.assertEqual(self.env.data["identity"], {})
        with patch.object(self.env, "run", return_value="EOC_ID " + json.dumps(identity)):
            self.assertEqual(self.env.runtime_identity()["status"], "PASS")
        self.assertEqual(self.env.data["identity"], identity)
