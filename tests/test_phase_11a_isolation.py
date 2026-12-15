"""Real local Git observations and synthetic project-local memory. No runtime access."""

import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from eoc.quality_scope import prepare_scope
from eoc.source_index import INDEX_PATH, entities, index_relative, scan, status
from eoc.source_project import load_project


def git(root, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.name=EOC fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgSign=false", "-c", f"core.hooksPath={os.devnull}", *arguments],
        text=True, env={"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"},
    ).strip()


def repository(root, model="example.asset", branch="fixture"):
    addon = root / "custom-addons" / "example"
    addon.mkdir(parents=True)
    (addon / "__manifest__.py").write_text("{'name': 'Synthetic register'}\n")
    (addon / "__init__.py").write_text("from . import asset\n")
    (addon / "asset.py").write_text(f"from odoo import models\nclass Asset(models.Model):\n    _name = {model!r}\n")
    (root / ".gitignore").write_text(".eoc/\n")
    git(root, "init", "--quiet", f"--initial-branch={branch}")
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "Synthetic addon")


def activate(store, **changes):
    data = {"type": "engineering_lesson", "title": "Asset security", "summary": "Review asset restrictions.",
            "versions": ["20.0"], "editions": ["community"], "problem": "Missing company restriction.",
            "resolution": "Check the grouped grants and the ungrouped restriction separately.",
            "evidence": [{"path": "proof.md"}], **changes}
    uid = store.add(data, origin="fixture")["id"]
    for action in ("review", "approve", "activate"):
        store.transition(uid, action, actor="fixture-reviewer", reason="Isolated fixture decision")
    return uid


def indexed_model(spec):
    row, = entities(spec, kinds="model")
    return row["evidence"]


class IsolationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def test_q_memory(self):
        proof = self.root / "proof.md"
        proof.write_text("Synthetic asset security review")
        store = MemoryStore(self.root)
        store.initialize()
        regular = activate(store)
        migration = activate(store, type="migration_lesson", title="Asset migration",
                             migration_from="19.0", migration_to="20.0",
                             resolution="Review separate rules before converting access declarations.")
        for uid in (regular, migration):
            self.assertEqual(store.get(uid)["status"], "ACTIVE")

        def hits(version, **kwargs):
            return [item["id"] for item in search(store, "asset", version=version,
                    edition=kwargs.pop("edition", "community"), **kwargs)["selected"]]

        self.assertEqual(hits("20.0"), [regular])
        self.assertEqual(hits("20.0", migration_from="19.0"), [migration])
        self.assertEqual(hits("20.0", migration_from="16.0", ids=[migration]), [])
        self.assertEqual(hits("19.0", migration_from="20.0"), [])
        self.assertEqual(hits("20.0", edition="enterprise"), [])
        self.assertEqual(hits("20.0", edition="enterprise", migration_from="19.0"), [])
        for target in ("16.0", "19.0"):
            self.assertFalse(hits(target))
            self.assertFalse(hits(target, ids=[regular, migration]))
        with self.assertRaises(ValueError):
            activate(store, type="migration_lesson", migration_from="16.0", migration_to="19.0")
        proof.write_text("Revised evidence")
        self.assertEqual(hits("20.0"), [])
        self.assertEqual(hits("20.0", migration_from="19.0"), [])
        self.assertEqual(store.get(migration)["freshness"], "STALE")

    def test_r_indexes(self):
        seen = set()
        for name, model in (("first", "example.asset"), ("second", "another.asset")):
            root = self.root / name
            repository(root, model)
            for version, edition in (("20.0", "community"), ("19.0", "community"), ("19.0", "enterprise")):
                spec = load_project(root, version=version, edition=edition)
                self.assertEqual(status(spec)["state"], "MISSING")
                report = scan(spec)
                path = root / index_relative(version, edition)
                seen.add(path)
                self.assertEqual(root / report["path"], path)
                self.assertTrue(path.is_file())
                self.assertEqual(status(spec)["state"], "CURRENT")
                evidence = indexed_model(spec)
                self.assertEqual((evidence["project"], evidence["version"], evidence["edition"], evidence["symbol"]),
                                 (spec.identity, version, edition, model))
                self.assertEqual(evidence["freshness"], "CURRENT")
            self.assertEqual(index_relative("20.0", "community"), INDEX_PATH)
            self.assertEqual(status(load_project(root, version="20.0"))["state"], "CURRENT")
        self.assertEqual(len(seen), 6)

    def check_git_change(self, *, switch):
        repository(self.root, branch="19.0")
        initial = load_project(self.root, version="19.0")
        scan(initial)
        old = indexed_model(initial)
        before = prepare_scope(self.root, version="19.0", module="example")
        self.assertEqual(old["branch"], "19.0")
        self.assertFalse(old["dirty"])
        if switch:
            git(self.root, "switch", "--quiet", "-c", "19.0-patch")
        else:
            git(self.root, "commit", "--quiet", "--allow-empty", "-m", "Revision only")
        current = load_project(self.root, version="19.0")
        self.assertEqual(status(current)["state"], "STALE")
        stale = indexed_model(current)
        self.assertEqual(stale["freshness"], "STALE")
        self.assertEqual((stale["branch"], stale["revision"]), (old["branch"], old["revision"]))
        scan(current)
        fresh = indexed_model(current)
        self.assertEqual(fresh["freshness"], "CURRENT")
        self.assertEqual(fresh["fingerprint"], old["fingerprint"])
        self.assertEqual(fresh["branch"], "19.0-patch" if switch else "19.0")
        self.assertEqual(fresh["revision"], git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(old["revision"] == fresh["revision"], switch)
        after = prepare_scope(self.root, version="19.0", module="example")
        self.assertEqual(after.module_digests, before.module_digests)
        self.assertNotEqual(after.fingerprint, before.fingerprint)

    def test_s_branch(self):
        self.check_git_change(switch=True)

    def test_t_revision(self):
        self.check_git_change(switch=False)
