"""Exercise the internal Phase 7 dispatcher with offline, trusted test adapters."""

import json
import time
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from eoc.hooks import (
    EVENTS,
    GATES,
    dispatch,
    history,
    load_registry,
    make_event,
    select_hooks,
)
from eoc.workflow_store import WorkflowStoreError

ROOT = Path(__file__).resolve().parents[1]


class Phase7HookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry(ROOT)

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        self.file = self.project / "order.py"
        self.file.write_text("quantity = 1\n", encoding="utf-8")
        self.calls = []

    def event(self, name="after_python_edit", **options):
        return make_event(self.project, name, files=["order.py"], **options)

    def handler(self, event, hook, timeout):
        self.calls.append((hook.id, tuple(row.path for row in event.files), timeout))
        return {"status": "PASS", "findings": []}

    def extension(self, *, id="organization-python", **changes):
        row = asdict(self.registry.hooks["python-quality"])
        del row["layer"]
        row.update(id=id, priority=1, **changes)
        location = self.project / "extension.yaml"
        location.write_text(json.dumps({"schema_version": 1, "hooks": [row]}), encoding="utf-8")
        return location.name

    def test_catalog_covers_all_events_and_gates(self):
        self.assertEqual(EVENTS, {event for item in self.registry.hooks.values() for event in item.events})
        self.assertEqual(GATES, {gate for item in self.registry.hooks.values() for gate in item.related_gates})
        ordered = [(item.priority, item.id) for item in self.registry.hooks.values()]
        self.assertEqual(sorted(ordered), ordered)

    def test_semantic_file_filters_scope_and_order_hooks(self):
        (self.project / "__manifest__.py").write_text("{}", encoding="utf-8")
        (self.project / "security").mkdir()
        (self.project / "security" / "acl.csv").write_text("id,enabled\nacl,1\n", encoding="utf-8")
        event = make_event(self.project, "before_commit", files=["order.py", "__manifest__.py", "security/acl.csv"])
        adapters = {f"quality:{gate}": self.handler for gate in GATES}
        outcome = dispatch(self.project, self.registry, event, adapters)
        self.assertEqual("PASS", outcome["status"])
        self.assertEqual([
            ("python-quality", ("__manifest__.py", "order.py"), 20),
            ("manifest-dependencies", ("__manifest__.py",), 20),
            ("access-control", ("security/acl.csv",), 20),
            ("xml-and-csv", ("security/acl.csv",), 20),
        ], self.calls)

    def test_extensions_validate_authority_and_cannot_override_canonical(self):
        for changes in ({"id": "python-quality"}, {"operation": "shell:echo"}, {"conditions": {"eval": True}},
                        {"conditions": {"paths": ["../*.py"]}}, {"capabilities": ["unknown"]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                load_registry(ROOT, project=self.project, organization=self.extension(**changes))
        with self.assertRaises(ValueError):
            load_registry(ROOT, project=self.project, organization="../extension.yaml")

    def test_target_capability_modes_and_custom_profile_selection(self):
        extension = self.extension(versions=["20.0"], editions=["community"], capabilities=["source_read"],
                                   profiles=["TEAM"], conditions={"modes": ["supervised"], "staged": False})
        registry = load_registry(ROOT, project=self.project, organization=extension)
        event = self.event(version="20.0", edition="community", mode="SUPERVISED")
        hooks = select_hooks(registry, event, profile="TEAM", profile_base="STRICT")
        self.assertEqual(["organization-python", "python-quality", "model-review", "performance-review"],
                         [item.id for item in hooks])
        missing = dispatch(self.project, registry, event, {"quality:QG-03": self.handler},
                           profile="TEAM", profile_base="STRICT")
        self.assertEqual("BLOCKED", missing["results"][0]["status"])
        self.assertEqual(["source_read"], missing["results"][0]["output"]["missing_capabilities"])
        older = self.event(version="19.0", edition="community", mode="SUPERVISED")
        self.assertNotIn("organization-python", [item.id for item in
                         select_hooks(registry, older, profile="TEAM", profile_base="STRICT")])
        with self.assertRaises(ValueError):
            select_hooks(registry, event, profile="TEAM")

    def test_veto_advisories_and_failures_remain_independent(self):
        outcomes = dispatch(self.project, self.registry, self.event(), {"quality:QG-03": self.handler}, profile="STANDARD")
        self.assertEqual("BLOCKED", outcomes["status"])
        self.assertEqual({"python-quality": "PASS", "model-review": "BLOCKED", "performance-review": "NOT_RUN"},
                         {item["hook_id"]: item["status"] for item in outcomes["results"]})
        event = self.event("session_start")
        self.assertEqual("WARNING", dispatch(self.project, self.registry, event, {})["status"])
        self.assertEqual("BLOCKED", dispatch(self.project, self.registry, self.event(),
                         {"quality:QG-03": lambda *args: {"status": "NOT_RUN"}})["status"])

    def test_event_identity_dedup_cache_and_staleness(self):
        adapters = {"quality:QG-03": self.handler}

        def run(event, context="a" * 64):
            return dispatch(self.project, self.registry, event, adapters, context_fingerprint=context)

        first = self.event(event_id="event-a", revision="1" * 40)
        self.assertEqual("PASS", run(first)["status"])
        self.assertTrue(run(first)["reused"])
        self.assertTrue(run(self.event(revision="1" * 40))["results"][0]["cached"])
        self.assertFalse(run(self.event(revision="2" * 40))["results"][0]["cached"])
        self.assertFalse(run(self.event(revision="1" * 40), "b" * 64)["results"][0]["cached"])
        self.file.write_text("quantity = 2\n", encoding="utf-8")
        self.assertEqual("BLOCKED", run(first)["status"])
        self.assertFalse(run(self.event(revision="1" * 40))["results"][0]["cached"])
        with self.assertRaisesRegex(ValueError, "bound"):
            run(self.event(event_id="event-a", revision="1" * 40))
        self.assertEqual(4, len(self.calls))
        self.assertEqual(5, len(history(self.project)))

    def test_failed_hooks_timeout_are_isolated_from_later_hooks(self):
        registry = load_registry(ROOT, project=self.project, organization=self.extension(timeout=0.02))
        release = Event()
        self.addCleanup(release.set)

        def adaptable(event, hook, timeout):
            if hook.layer == "organization":
                release.wait(2)
            return self.handler(event, hook, timeout)

        start = time.monotonic()
        outcome = dispatch(self.project, registry, self.event(), {"quality:QG-03": adaptable})
        self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(["BLOCKED", "PASS"], [item["status"] for item in outcome["results"]])
        self.assertEqual("validation deadline exceeded", outcome["results"][0]["output"]["reason"])

    def test_nested_hook_dispatch_is_rejected(self):
        def recursive(event, hook, timeout):
            with self.assertRaisesRegex(ValueError, "recursive"):
                dispatch(self.project, self.registry, self.event(), {})
            return self.handler(event, hook, timeout)

        self.assertEqual("PASS", dispatch(self.project, self.registry, self.event(), {"quality:QG-03": recursive})["status"])
        self.assertEqual(1, len(history(self.project)))

    def test_overlapping_event_is_claimed_once(self):
        release = Event()
        self.addCleanup(release.set)
        started = Event()
        event = self.event()
        completed = []

        def wait(event, hook, timeout):
            started.set()
            release.wait(2)
            return self.handler(event, hook, timeout)

        adapters = {"quality:QG-03": wait}
        thread = Thread(target=lambda: completed.append(dispatch(self.project, self.registry, event, adapters)), daemon=True)
        thread.start()
        self.assertTrue(started.wait(2))
        self.assertEqual("BLOCKED", dispatch(self.project, self.registry, event, adapters)["status"])
        release.set()
        thread.join(2)
        self.assertEqual("PASS", completed[0]["status"])
        self.assertEqual(1, len(self.calls))

    def test_event_and_history_stay_project_local(self):
        with TemporaryDirectory() as temporary:
            other = Path(temporary)
            with self.assertRaisesRegex(ValueError, "different project"):
                dispatch(other, self.registry, self.event(), {})
            with self.assertRaises(ValueError):
                self.event(event_id="")
            self.assertEqual([], history(other))
            (self.project / ".eoc").symlink_to(other, target_is_directory=True)
            with self.assertRaises(WorkflowStoreError):
                dispatch(self.project, self.registry, self.event(), {})
            self.assertEqual([], list(other.iterdir()))

    def test_stale_unexecuted_event_does_not_run_validator(self):
        stale = self.event()
        self.file.write_text("quantity = 8\n", encoding="utf-8")
        result = dispatch(self.project, self.registry, stale, {"quality:QG-03": self.handler})
        self.assertEqual("BLOCKED", result["status"])
        self.assertEqual([], self.calls)
        with self.assertRaises(ValueError):
            select_hooks(self.registry, replace(stale, event_id=2))


if __name__ == "__main__":
    unittest.main()
