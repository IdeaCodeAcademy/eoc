"""Isolated operator decisions and privacy tests. All identities and evidence are synthetic."""

import json
import shutil
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.__main__ import main
from eoc.memory_database import transaction
from eoc.memory_portable import (
    export_bundle,
    import_bundle,
    promote,
    read_package,
    render_bundle,
)
from eoc.memory_schema import INPUT_FIELDS, TYPES, error_signature, validate_input
from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from eoc.workflow_store import digest

ROOT = Path(__file__).resolve().parents[1]
ACTOR = "fixture-reviewer"
QA = "odoo-qa-engineer"
TARGET = {"version": "20.0", "edition": "community"}


def lesson(**values):
    return {"type": "engineering_lesson", "title": "Purchase threshold", "summary": "Test the equality case.",
            "versions": ["20.0"], "editions": ["community"], "problem": "Equality was missing.",
            "resolution": "Route equality to review.", "evidence": [{"path": "proof.md"}], **values}


def decide(store, uid, *actions, **options):
    for action in actions:
        result = store.transition(uid, action, actor=ACTOR, reason="Isolated test decision", **options)
    return result


class Phase8MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve()
        self.proof = self.project / "proof.md"
        self.proof.write_text("Original synthetic proof")
        self.store = MemoryStore(self.project)
        self.store.initialize()

    def active(self, store=None, **values):
        store = store or self.store
        uid = store.add(lesson(**values), origin="fixture")["id"]
        return decide(store, uid, "review", "approve", "activate")["id"]

    def hits(self, store=None, **target):
        return [item["id"] for item in search(store or self.store, "Purchase", **{**TARGET, **target})["selected"]]

    def configure(self, **config):
        path = self.project / ".eoc/memory-policy.json"
        path.write_text(json.dumps({"schema_version": 1, **config}))
        path.chmod(0o600)

    def other(self):
        target = self.project / "independent"
        target.mkdir()
        shutil.copy(self.proof, target / "proof.md")
        return MemoryStore(target)

    def test_a_lesson(self):
        row = self.store.add(lesson(), origin="fixture")
        self.assertEqual(self.hits(), [])
        uid = row["id"]
        self.assertEqual(decide(self.store, uid, "review", "approve")["status"], "APPROVED")
        self.assertEqual(self.hits(), [])
        decide(self.store, uid, "activate")
        self.assertEqual(self.hits(MemoryStore(self.project)), [uid])
        self.assertEqual(self.store.get(uid)["verification"], "VERIFIED")
        self.assertEqual([r["status"] for r in self.store.audit(uid, history=True)],
                         ["CANDIDATE", "PENDING_REVIEW", "APPROVED", "ACTIVE"])

    def test_e_incompatible(self):
        uid = self.active()
        self.assertEqual(self.hits(version="19.0"), [])
        self.assertEqual(self.hits(edition="enterprise"), [])
        self.assertEqual(self.hits(), [uid])
        other = self.active(versions=["19.0"], resolution="Historical alternative")
        self.assertEqual(self.store.related(uid), [{"id": other, "reason": "incompatible target", "status": "ACTIVE"}])
        self.assertEqual(self.hits(), [uid])

    def test_f_stale(self):
        uid = self.active()
        unaffected = self.active(title="Purchase parallel", evidence=[{"origin": "catalog", "path": "AGENTS.md"}])
        self.proof.write_text("Changed synthetic source")
        self.assertEqual(self.hits(), [unaffected])
        self.assertEqual(self.store.get(uid)["freshness"], "STALE")
        self.assertEqual(self.store.refresh(), [uid])
        self.assertEqual(self.store.get(uid)["status"], "STALE")
        self.proof.unlink()
        self.assertEqual(self.store.get(uid)["freshness"], "UNKNOWN")

    def test_g_conflict(self):
        first = self.active()
        second = self.active(resolution="Do not route equality to review.")
        self.assertEqual(self.hits(), [])
        for uid in (first, second):
            self.assertEqual(self.store.get(uid)["status"], "CONFLICTED")
            self.assertEqual(self.store.related(uid)[0]["reason"], "conflicting resolution")
        decide(self.store, first, "supersede", replacement=second)
        self.assertEqual(self.hits(), [])
        decide(self.store, second, "activate")
        self.assertEqual(self.hits(), [second])

    def test_h_project(self):
        uid = self.active()
        other = self.other()
        self.assertEqual(self.hits(other), [])
        self.assertFalse(other.exists)
        other.initialize()
        with self.assertRaises(ValueError):
            other.get(uid)
        shutil.copyfile(self.store.path, other.path)
        with self.assertRaisesRegex(ValueError, "another project"):
            self.hits(other)

    def test_i_duplicate(self):
        first = self.store.add(lesson())
        again = self.store.add(lesson(title="Purchase   threshold"))
        self.assertEqual(first["id"], again["id"])
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["occurrences"], 1)
        alternate = lesson(evidence=[{"origin": "catalog", "path": "AGENTS.md"}])
        for _ in range(2):
            self.assertEqual(self.store.add(alternate)["occurrences"], 2)
        self.assertEqual(self.store.stats()["total"], 1)
        similar = self.store.add(lesson(summary="Related evidence"))
        self.assertEqual(self.store.related(similar["id"])[0]["reason"], "similar candidate")
        self.assertEqual(self.hits(), [])

    def test_j_import_trust(self):
        package = export_bundle(self.store, [self.active()])
        package["entries"][0]["data"]["status"] = "ACTIVE"
        with self.assertRaisesRegex(ValueError, "integrity"):
            import_bundle(self.store, package)
        package.pop("sha256")
        package["sha256"] = digest(package)
        with self.assertRaisesRegex(ValueError, "authority"):
            import_bundle(self.store, package)

    def test_k_sensitive(self):
        for value in ("api_key=synthetic", "password=fake", "customer_name=Test", "test@example.invalid",
                      "Bearer exampleonly", "Traceback (most recent call last)", "phone=5550000000",
                      "credential " + "sk-" + "a" * 25, "hidden\u200dtext", "multi\nline"):
            with self.subTest(value=value[:3]), self.assertRaises(ValueError):
                self.store.add(lesson(summary=value))
        self.assertEqual(self.store.stats()["total"], 0)
        fixture = "database=training_a /tmp/run/a record id 91 2026-12-14 Access"
        item = self.store.add(lesson(type="error_pattern", error_category="permissions", exception_type="Denied",
                                     root_cause="Missing grant", error_message=fixture))
        self.assertNotIn("training_a", json.dumps(self.store.audit(history=True)))
        other = "database=training_b /var/run/b record id 13 2026-12-15 Access"
        self.assertEqual(item["error_signature"], error_signature(other, "Denied"))
        self.assertNotEqual(item["error_signature"], error_signature(other, "Invalid"))

    def test_o_revalidate(self):
        uid = self.active()
        decide(self.store, uid, "stale")
        for evidence in (None, [{"path": "proof.md"}]):
            with self.assertRaisesRegex(ValueError, "fresh evidence"):
                decide(self.store, uid, "revalidate", evidence=evidence)
        self.proof.write_text("Fresh run evidence")
        record = decide(self.store, uid, "revalidate")
        self.assertIsNone(record["approval"])
        self.assertEqual(record["status"], "PENDING_REVIEW")
        self.assertEqual(self.hits(), [])
        decide(self.store, uid, "approve", "activate")
        self.assertEqual(self.hits(), [uid])

    def test_p_archive(self):
        old = self.active()
        new = self.store.add(lesson(summary="Revised threshold"))["id"]
        with self.assertRaises(ValueError):
            decide(self.store, old, "supersede", replacement=new)
        decide(self.store, new, "review", "approve")
        self.assertEqual(decide(self.store, old, "supersede", replacement=new)["superseded_by"], new)
        self.assertEqual(decide(self.store, old, "archive")["status"], "ARCHIVED")
        with self.assertRaises(ValueError):
            decide(self.store, old, "activate")
        decide(self.store, new, "activate")
        self.assertEqual(self.hits(), [new])

    def test_q_forget(self):
        uid = self.active()
        self.store.backup("before")
        with self.assertRaises(ValueError):
            self.store.forget(uid, actor=ACTOR)
        with self.assertRaises(ValueError):
            self.store.forget(uid, actor=QA, confirm=True)
        self.store.forget(uid, actor=ACTOR, confirm=True)
        self.assertEqual(self.hits(), [])
        self.assertEqual(self.store.audit(history=True), [])
        with transaction(self.store) as db:
            self.assertEqual(list(db.execute("SELECT action, reason FROM audit")), [("forget", "")])
            self.assertEqual(db.execute("SELECT count(*) FROM keywords").fetchone()[0], 0)
        with self.assertRaisesRegex(ValueError, "forgotten"):
            self.store.restore("before", confirm=True)

    def test_r_export(self):
        uid = self.active()
        candidate = self.store.add(lesson(title="Unapproved"))
        with self.assertRaises(ValueError):
            export_bundle(self.store, [candidate["id"]])
        package = export_bundle(self.store, **TARGET)
        self.assertEqual([entry["source_id"] for entry in package["entries"]], [uid])
        self.assertEqual(read_package(render_bundle(package)), package)
        self.assertEqual(read_package(json.dumps(package)), package)
        for marker in (ACTOR, str(self.project), "approval", "ACTIVE", "Original synthetic proof"):
            self.assertNotIn(marker, json.dumps(package))

    def test_s_import(self):
        package = export_bundle(self.store, [self.active()])
        other = self.other()
        with self.assertRaises(ValueError):
            import_bundle(other, package)
        with self.assertRaises(ValueError):
            import_bundle(other, package, allow_transfer=True, version="19.0")
        preview = import_bundle(other, package, allow_transfer=True, dry_run=True, **TARGET)
        self.assertFalse(other.exists)
        self.assertEqual(preview["entries"][0]["action"], "CANDIDATE")
        self.assertEqual(import_bundle(other, package, allow_transfer=True)["created"], 1)
        self.assertEqual(import_bundle(other, package, allow_transfer=True)["duplicates"], 1)
        self.assertEqual(other.stats()["counts"], {"CANDIDATE": 1})
        self.assertEqual(self.hits(other), [])
        self.assertEqual(other.list()[0]["import_provenance"]["package"], package["sha256"])

    def test_u_interruption(self):
        uid = self.active()
        code = """import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA cache_size=1')
db.execute('BEGIN IMMEDIATE')
db.execute('DELETE FROM memories')
db.execute('DELETE FROM keywords')
os._exit(17)
"""
        child = subprocess.run([sys.executable, "-c", code, str(self.store.path)], check=False, timeout=15)
        self.assertEqual(child.returncode, 17)
        self.store.initialize()
        self.assertEqual(self.hits(), [uid])
        self.assertEqual(self.store.validate()["status"], "PASS")

    def test_v_invalid(self):
        for evidence in ([], [{"path": "../proof.md"}], [{"path": ".eoc/memory.sqlite3"}],
                         [{"path": "proof.md", "sha256": "1" * 64}], [{"path": "absent.md"}]):
            with self.assertRaises(ValueError):
                self.store.add(lesson(evidence=evidence))
        for field in ("rules", "agents", "skills", "knowledge", "gates", "workflows"):
            with self.assertRaises(ValueError):
                self.store.add(lesson(**{field: ["never-registered"]}))
        self.assertEqual(self.store.stats()["total"], 0)

    def test_w_organization(self):
        uid = self.active()
        rewrite = lesson(scope="organization", summary="Check limits with synthetic quantities.",
                         evidence=[{"origin": "catalog", "path": "AGENTS.md"}])
        self.configure(organization="example")
        with self.assertRaises(ValueError):
            promote(self.store, uid, rewrite, actor=ACTOR, confirm=True)
        self.configure(organization="example", allow_promotion=True)
        with self.assertRaises(ValueError):
            self.store.add(rewrite)
        with self.assertRaises(ValueError):
            promote(self.store, uid, rewrite, actor=ACTOR)
        with self.assertRaises(ValueError):
            promote(self.store, uid, {**rewrite, "paths": ["internal/file"]}, actor=ACTOR, confirm=True)
        shared = promote(self.store, uid, rewrite, actor=ACTOR, confirm=True)
        self.assertEqual(shared["status"], "CANDIDATE")
        self.assertEqual(self.hits(scope="organization"), [])
        decide(self.store, shared["id"], "review", "approve", "activate")
        self.assertEqual(self.hits(scope="organization"), [shared["id"]])
        package = export_bundle(self.store, scope="organization")
        self.configure(organization="other", allow_promotion=True)
        with self.assertRaises(ValueError):
            import_bundle(self.store, package, allow_transfer=True)
        self.assertEqual(self.hits(scope="organization"), [])
        self.assertEqual(self.store.stats()["total"], 1)

    def test_schema_contract(self):
        schema = json.loads((ROOT / "configurations/memory.schema.json").read_text())["$defs"]
        fields = schema["common"]["properties"]
        self.assertEqual(set(fields), INPUT_FIELDS)
        self.assertEqual(fields["type"]["enum"], list(TYPES))
        self.assertEqual(len(TYPES), 15)
        for kind, required in TYPES.items():
            data = lesson(type=kind)
            data["scope"] = {"agent_memory": "agent", "organization_memory": "organization",
                             "session_checkpoint": "session"}.get(kind, "project")
            data["evidence"] = [{"origin": "catalog", "path": "AGENTS.md"}]
            for key in required:
                data.setdefault(key, [QA] if key in {"agents", "alternatives"} else "Example")
            with self.subTest(kind=kind):
                self.assertEqual(validate_input(data)["type"], kind)
                for field in ("versions", "editions", "summary", "evidence", *required):
                    with self.assertRaises(ValueError):
                        validate_input({k: v for k, v in data.items() if k != field})
        for change in ({"schema_version": True}, {"approval": True}, {"actor": ACTOR}, {"review_days": 0},
                       {"versions": ["*"]}, {"scope_id": "forged"}, {"editions": ["Enterprise"]}):
            with self.assertRaises(ValueError):
                self.store.add(lesson(**change))

    def test_lifecycle_refuses_unauthorized_or_outdated_review(self):
        uid = self.store.add(lesson())["id"]
        with self.assertRaises(ValueError):
            decide(self.store, uid, "approve")
        decide(self.store, uid, "review")
        for name in ("agent", QA, "system", "assistant", ""):
            with self.assertRaises(ValueError):
                self.store.transition(uid, "approve", actor=name, reason="Invalid identity")
        decide(self.store, uid, "approve")
        self.proof.write_text("Target has changed")
        with self.assertRaises(ValueError):
            decide(self.store, uid, "activate")
        self.assertEqual(decide(self.store, uid, "reject")["status"], "REJECTED")
        self.assertEqual(self.hits(), [])

    def test_subjects_and_cross_scope_conflict(self):
        self.configure(repository="repo")
        owner = MemoryStore(self.project, task_id="one", session_id="session")
        other = MemoryStore(self.project, task_id="two", session_id="other")
        for scope in ("task", "session", "repository"):
            self.active(owner, title="Purchase " + scope, scope=scope)
        self.assertEqual(len(self.hits(owner)), 3)
        self.assertEqual(len(self.hits(other)), 1)
        self.configure(repository="separate")
        self.assertEqual(len(self.hits(other)), 0)
        uid = self.active()
        self.active(owner, scope="session", resolution="A conflicting decision")
        self.assertNotIn(uid, self.hits(owner))
        self.assertEqual(self.hits(other), [uid])
        self.assertEqual(self.store.get(uid)["status"], "ACTIVE")
        self.configure(denied_agents=[QA])
        with self.assertRaises(ValueError):
            self.hits(MemoryStore(self.project, agent=QA))

    def test_policy_requirements_and_review_interval(self):
        from unittest.mock import patch

        self.configure(review_days=4, expiry_days=14)
        uid = self.active(review_days=20)
        self.assertEqual(self.store.get(uid)["review_days"], 4)
        self.configure(requirements={"Purchase threshold": "Changed requirement"})
        self.assertEqual(self.hits(), [])
        self.assertEqual(self.store.refresh(), [uid])
        self.assertEqual(self.store.get(uid)["status"], "CONFLICTED")
        self.configure()
        with patch("eoc.memory_store._deadline", return_value="2001-01-01T00:00:00+00:00"):
            record = self.store.add(lesson(title="Expired record"))
        self.assertEqual(self.store.get(record["id"])["freshness"], "STALE")
        with self.assertRaises(ValueError):
            decide(self.store, record["id"], "review", "approve")

    def test_revision_and_source_dependency(self):
        from eoc.source_index import scan
        from eoc.source_project import load_project

        module = self.project / "odoo/addons/demo"
        module.mkdir(parents=True)
        (module / "__manifest__.py").write_text('{"name":"Demo", "depends":[]}')
        path = module / "model.py"
        path.write_text("from odoo import models\nclass Sample(models.Model):\n"
                        "    _name='sample.record'\n    def validate_demo(self):\n        return True\n")
        config = "eoc.local.yaml"
        (self.project / config).write_text(json.dumps({"discovery": {"sources": [
            {"name": "public", "type": "community", "path": "odoo"}]}}))
        project = load_project(self.project, config=config)
        scan(project)
        store = MemoryStore(self.project, source_config=config)
        uid = self.active(store, modules=["demo"], models=["sample.record"], methods=["validate_demo"])
        keys = store.get(uid)["fingerprints"]
        self.assertIn("method:validate_demo", keys)
        self.assertIn("module:demo", keys)
        path.write_text(path.read_text().replace("self", "self, company"))
        self.assertEqual(self.hits(store), [])
        scan(project)
        self.assertEqual(store.get(uid)["freshness"], "STALE")
        revision = self.active(MemoryStore(self.project, revision="a"*40), title="Pinned", source_revision="a"*40)
        self.assertEqual(self.store.get(revision)["freshness"], "UNKNOWN")
        changed = MemoryStore(self.project, revision="b"*40)
        self.assertEqual(changed.get(revision)["freshness"], "STALE")

    def test_rule_and_knowledge_fingerprints(self):
        for directory in ("rules", "knowledge"):
            shutil.copytree(ROOT / directory, self.project / directory)
        store = MemoryStore(self.project, root=self.project)
        uid = self.active(store, rules=["EOC-SEC-001"], knowledge=["EOC-KB-SEC-001"])
        self.assertEqual(self.hits(store), [uid])
        for directory, key, marker in (("rules", "rules", "EOC-SEC-001"),
                                       ("knowledge", "documents", "EOC-KB-SEC-001")):
            paths = json.loads((self.project / directory / "registry.yaml").read_text())[key]
            target = next(self.project / name for name in paths
                          if f'"id": "{marker}"' in (self.project / name).read_text())
            original = target.read_text()
            target.write_text(original + "\n")
            self.assertEqual(store.get(uid)["freshness"], "STALE", directory)
            target.write_text(original)
            self.assertEqual(self.hits(store), [uid])

    def test_atomic_migration_backup_restore_and_rebuild(self):
        uid = self.active()
        with self.assertRaises(ValueError):
            self.store.add_many([lesson(title="Never saved"), lesson(scope="other")])
        self.assertEqual(self.store.stats()["total"], 1)
        with transaction(self.store, write=True) as db:
            db.execute("DROP TABLE keywords")
            db.execute("PRAGMA user_version=1")
        with self.assertRaisesRegex(ValueError, "migration"):
            self.store.stats()
        fallback = MemoryStore(self.project, force_fallback=True)
        self.assertEqual(fallback.initialize()["backend"], "fallback")
        self.assertEqual(self.hits(fallback), [uid])
        self.store.rebuild()
        self.assertEqual(self.hits(), [uid])
        self.store.backup("snapshot")
        with self.assertRaises(FileExistsError):
            self.store.backup("snapshot")
        self.active(title="Purchase second")
        with self.assertRaises(ValueError):
            self.store.restore("snapshot")
        self.store.restore("snapshot", confirm=True)
        self.assertEqual(self.store.stats()["counts"], {"STALE": 1})
        self.assertEqual(self.hits(), [])

    def test_integrity_and_private_permissions(self):
        self.active()
        with transaction(self.store, write=True) as db:
            db.execute("DELETE FROM keywords")
        with self.assertRaisesRegex(ValueError, "index"):
            self.store.validate()
        self.store.rebuild()
        self.assertEqual(self.store.validate()["status"], "PASS")
        self.store.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.store.stats()
        self.store.path.chmod(0o600)
        with transaction(self.store, write=True) as db:
            db.execute("UPDATE memories SET checksum='changed'")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.validate()

    def test_parallel_readers_and_duplicate_writers(self):
        uid = self.active()
        with ThreadPoolExecutor(max_workers=5) as pool:
            with transaction(self.store, write=True) as db:
                db.execute("DELETE FROM memories WHERE id=?", (uid,))
                # A reader on a separate connection sees the last committed snapshot.
                self.assertEqual(pool.submit(self.hits).result(timeout=15), [uid])
                db.rollback()
            jobs = [pool.submit(self.store.add, lesson(title="Another lesson")) for _ in range(8)]
            self.assertEqual(len({job.result(timeout=15)["id"] for job in jobs}), 1)
        self.assertEqual(self.store.validate()["total"], 2)

    def test_cli_round_trip(self):
        data = self.project / "lesson.yaml"
        data.write_text(json.dumps(lesson()))

        def cli(*args):
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["memory", *args, "--project", str(self.project)]), 0)
            return json.loads(out.getvalue())

        self.assertEqual(cli("init")["status"], "PASS")
        uid = cli("add", "--input", str(data))["id"]
        self.assertEqual(cli("candidates")[0]["id"], uid)
        for action in ("review", "approve", "activate"):
            cli(action, uid, "--actor", ACTOR, "--reason", "Disposable evidence")
        self.assertEqual(cli("search", "purchase", "--edition", "community", "--version", "20.0",
                             "--explain")["selected"][0]["id"], uid)
        self.assertEqual(cli("show", uid)["status"], "ACTIVE")
        self.assertEqual(cli("list", "--status", "ACTIVE")[0]["id"], uid)
        data.write_text(json.dumps(cli("export", "--format", "json")))
        self.assertEqual(cli("import", "--input", str(data), "--dry-run")["duplicates"], 1)
        self.assertEqual(len(cli("audit", "--id", uid)), 4)
        self.assertEqual(cli("stats")["total"], 1)
        self.assertEqual(cli("validate")["status"], "PASS")

    def test_corrupt_backup_cannot_replace_live_history(self):
        self.active()
        self.store.backup("snapshot")
        self.active(title="Purchase followup")
        target = self.store.path.with_name("memory-snapshot.backup")
        with transaction(self.store, write=True, path=target) as db:
            db.execute("UPDATE revisions SET payload='{}' WHERE seq=1")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.restore("snapshot", confirm=True)
        self.assertEqual(self.store.validate()["counts"], {"ACTIVE": 2})
        self.assertEqual(len(self.hits()), 2)

    def test_markdown_preview_and_scoped_approval_integrity(self):
        md = render_bundle(export_bundle(self.store, [self.active()]))
        with self.assertRaisesRegex(ValueError, "preview"):
            read_package(md.replace("Purchase threshold", "Different claim", 1))
        with self.assertRaises(ValueError):
            self.store.add(lesson(summary="hidden\u2028line"))
        with self.assertRaises(ValueError):
            MemoryStore(self.project, agent=QA).backup("denied")

    def test_tampered_history_cannot_disclose_another_scope(self):
        visible = self.active()
        hidden = self.active(MemoryStore(self.project, agent=QA), scope="agent", agents=[QA], title="Internal review")
        with transaction(self.store, write=True) as db:
            db.execute("UPDATE revisions SET id=? WHERE id=?", (visible, hidden))
        with self.assertRaisesRegex(ValueError, "revision binding"):
            self.store.audit(visible, history=True)
        with self.assertRaisesRegex(ValueError, "revision binding"):
            self.store.validate()

    def test_portable_templates_and_replay(self):
        from scripts.demonstrate_memory_lifecycle import demonstrate

        for name in ("lesson", "decision"):
            data = json.loads((ROOT / f"templates/memory-{name}.yaml").read_text())
            self.assertEqual(self.store.add(data)["status"], "CANDIDATE")
        self.assertEqual(self.hits(), [])
        self.assertEqual(demonstrate(), json.loads((ROOT / "evaluations/phase-8-lifecycle.json").read_text()))

    def test_phase_8_documentation(self):
        from scripts.validate_repository import check_links

        documents = {str(path.relative_to(ROOT)): path.read_text() for path in (ROOT / "docs").glob("phase-8-*.md")}
        for name in ("architecture", "operations", "retrieval", "checkpoints", "performance",
                     "learning", "demonstration", "evaluation", "acceptance"):
            self.assertIn(f"docs/phase-8-{name}.md", documents)
        issues = []
        check_links(ROOT, documents, issues)
        self.assertEqual(issues, [])
