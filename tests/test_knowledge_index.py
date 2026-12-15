import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eoc.__main__ import main
from eoc.knowledge import Document, KnowledgeCatalog
from eoc.knowledge_index import INDEX_PATH, KnowledgeIndexError, build_index, search

PURCHASE = "EOC-KB-PURCHASE-001"
OTHER = "EOC-KB-SALES-001"
ARCHIVE = "EOC-KB-PURCHASE-002"
ENTERPRISE = "EOC-KB-ENTERPRISE-001"
ALIAS = "ဝယ်ယူမှု အတည်ပြုချက်"
CURRENT_REVISION = "abcdef1"
CHANGED_REVISION = "abcdef2"


def fixture(id_, title, body, *, category="functional", version="20.0", edition="community",
            status="VERIFIED", modules=(), models=(), fields=(), methods=(), aliases=(), keywords=()):
    ref = {"id": "source", "source": "community", "revision": CURRENT_REVISION}
    metadata = {
        "id": id_, "title": title, "versions": [version], "editions": [edition], "category": category,
        "topic": f"{category}/test", "verification_status": status, "modules": list(modules),
        "models": list(models), "fields": list(fields), "methods": list(methods), "aliases": list(aliases),
        "keywords": list(keywords), "source_references": [ref] if status == "VERIFIED" else [],
    }
    return Document(f"knowledge/{id_.lower()}.md", metadata, body)


def catalog(*documents):
    if not documents:
        documents = (
            fixture(PURCHASE, "Purchase Approval", "Approval is required for a high-value receipt threshold.",
                    modules=("purchase",), models=("purchase.order",), fields=("amount_total",),
                    methods=("button_confirm",), keywords=("purchase approval", "reviewer"), aliases=(ALIAS,)),
            fixture(OTHER, "Sales Review", "A purchase approval example is mentioned in the sales review.",
                    modules=("sale",), models=("sale.order",)),
            fixture(ARCHIVE, "Purchase Approval", "Archived version approval.", version="19.0"),
            fixture(ENTERPRISE, "Enterprise Purchase Approval", "Enterprise approval source pending.",
                    edition="enterprise", status="UNVERIFIED"),
        )
    return KnowledgeCatalog(
        tuple(documents), {"community": {"revision": CURRENT_REVISION}},
        {"functional/test": {"status": "partial", "documents": [PURCHASE]}},
        {doc.id: (("governed_by", "EOC-SEC-001"),) if doc.id == PURCHASE else () for doc in documents},
    )


class SearchTests(unittest.TestCase):
    def test_exact_identifier_title_alias_fields_methods_modules_and_terms(self):
        for query, reason in (
            (PURCHASE.lower(), "exact identifier"), ("purchase approval", "exact title"),
            (ALIAS, "exact alias"), ("purchase.order", "exact technical identifier"),
            ("amount_total", "exact technical identifier"), ("button_confirm", "exact technical identifier"),
            ("purchase", "exact technical identifier"), ("reviewer", "exact keyword"),
        ):
            with self.subTest(query=query):
                hit = search(catalog(), query, version="20.0", edition="community")[0]
                self.assertEqual(PURCHASE, hit["id"])
                self.assertIn(reason, hit["reasons"])
        hit = search(catalog(), "high-value receipt threshold")[0]
        self.assertEqual(PURCHASE, hit["id"])
        self.assertTrue(any(reason.startswith("body terms") for reason in hit["reasons"]))

    def test_scope_verification_freshness_and_limit_filters(self):
        db = catalog()
        self.assertEqual([], search(db, "approval", version="18.0"))
        self.assertEqual([ARCHIVE], [row["id"] for row in search(db, "approval", version="19.0")])
        enterprise = search(db, "approval", version="20.0", edition="enterprise", verification="UNVERIFIED")
        self.assertEqual([ENTERPRISE], [row["id"] for row in enterprise])
        self.assertEqual([], search(db, "approval", edition="enterprise", verified_only=True))
        self.assertEqual([], search(db, "approval", category="backend"))
        hit = search(db, "approval", module="purchase", model="purchase.order", limit=1)[0]
        self.assertEqual(PURCHASE, hit["id"])
        stale = search(db, PURCHASE, freshness="STALE", overrides={"community": CHANGED_REVISION})
        self.assertEqual("STALE", stale[0]["freshness"])
        self.assertEqual("VERIFIED", stale[0]["verification_status"])
        self.assertEqual([], search(db, "approval", limit=0))

    def test_missing_model_and_malformed_query(self):
        db = catalog()
        self.assertEqual([], search(db, "purchase.nonexistent"))
        self.assertEqual([], search(db, '":: *? ()'))
        self.assertEqual(PURCHASE, search(db, '"purchase.order', version="20.0")[0]["id"])
        with self.assertRaisesRegex(ValueError, "empty"):
            search(db, "   ")
        with self.assertRaisesRegex(ValueError, "unknown source revision"):
            search(db, "xxx", overrides={"unknown": CHANGED_REVISION})

    def test_no_fts_backend_matches_native_order_and_reasons(self):
        db = catalog()
        for query in ("purchase approval", ALIAS, "button_confirm", "purchase.nonexistent", "threshold receipt"):
            with self.subTest(query=query):
                native = search(db, query)
                with patch("eoc.knowledge_index._supports_fts5", return_value=False):
                    self.assertEqual(native, search(db, query))
                self.assertEqual(native, search(db, query, force_fallback=True))

    def test_ties_use_stable_identifiers_even_when_input_order_differs(self):
        first = fixture(PURCHASE, "Review", "identical text")
        second = fixture(OTHER, "Review", "identical text")
        forward = search(catalog(first, second), "Review")
        self.assertEqual([PURCHASE, OTHER], [row["id"] for row in forward])
        self.assertEqual(forward, search(catalog(second, first), "Review"))


class CacheTests(unittest.TestCase):
    def test_ephemeral_search_is_offline_and_leaves_no_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("socket.socket.connect", side_effect=AssertionError("network use")):
                hit = search(catalog(), PURCHASE, cache_root=root)
            self.assertEqual(PURCHASE, hit[0]["id"])
            self.assertFalse((root / INDEX_PATH.parent).exists())

    def test_build_incremental_rebuild_and_delete(self):
        first = fixture(PURCHASE, "Original", "antique")
        modified = fixture(PURCHASE, "Modified", "modern")
        second = fixture(OTHER, "Review", "trade")
        new = fixture(ARCHIVE, "Third", "shipping")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            initial = build_index(catalog(first, second), root)
            self.assertEqual(2, initial["inserted"])
            self.assertGreater(initial["bytes"], 0)
            self.assertTrue((root / INDEX_PATH).is_file())
            self.assertEqual(2, build_index(catalog(first, second), root)["unchanged"])
            update = build_index(catalog(modified, new), root)
            self.assertEqual((1, 1, 1), (update["inserted"], update["updated"], update["deleted"]))
            with contextlib.closing(sqlite3.connect(root / INDEX_PATH)) as connection:
                self.assertEqual({PURCHASE, ARCHIVE}, {id_ for id_, in connection.execute("SELECT id FROM documents")})
            self.assertEqual([], search(catalog(modified, new), "antique", cache_root=root))
            self.assertEqual([PURCHASE], [row["id"] for row in search(catalog(modified, new), "modern", cache_root=root)])
            rebuild = build_index(catalog(modified, new), root, rebuild=True)
            self.assertTrue(rebuild["rebuilt"])
            self.assertEqual((2, 0), (rebuild["updated"], rebuild["unchanged"]))

    def test_search_synchronizes_existing_cache_across_backend_changes(self):
        first = fixture(PURCHASE, "Original", "antique")
        modified = fixture(PURCHASE, "Modified", "modern")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build_index(catalog(first), root)
            fallback = search(catalog(modified), "modern", cache_root=root, force_fallback=True)
            self.assertEqual(PURCHASE, fallback[0]["id"])
            self.assertEqual(fallback, search(catalog(modified), "modern", cache_root=root))
            self.assertEqual([], search(catalog(modified), "antique", cache_root=root))

    def test_build_rejects_symlinked_index_targets_and_sidecars(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "other"
            outside.mkdir()
            (root / INDEX_PATH.parent).symlink_to(outside, target_is_directory=True)
            with self.assertRaises(KnowledgeIndexError):
                build_index(catalog(), root)
            self.assertFalse((outside / INDEX_PATH.name).exists())
            (root / INDEX_PATH.parent).unlink()
            (root / INDEX_PATH.parent).mkdir()
            outsider = outside / "other.db"
            outsider.write_text("unchanged")
            for name in (INDEX_PATH.name, f"{INDEX_PATH.name}-journal"):
                link = root / INDEX_PATH.parent / name
                link.symlink_to(outsider)
                with self.assertRaises(KnowledgeIndexError):
                    build_index(catalog(), root)
                self.assertEqual("unchanged", outsider.read_text())
                link.unlink()

    def test_invalid_existing_cache_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / INDEX_PATH.parent).mkdir()
            path = root / INDEX_PATH
            payload = b"unrelated file"
            path.write_bytes(payload)
            self.assertEqual(PURCHASE, search(catalog(), PURCHASE, cache_root=root)[0]["id"])
            with self.assertRaises(KnowledgeIndexError):
                build_index(catalog(), root, rebuild=True)
            self.assertEqual(payload, path.read_bytes())


class KnowledgeCLITests(unittest.TestCase):
    def run_cli(self, root, *args):
        stdout = io.StringIO()
        with (
            patch("eoc.knowledge_cli.load_knowledge", return_value=catalog()),
            contextlib.redirect_stdout(stdout),
        ):
            self.assertEqual(0, main(["--root", str(root), "knowledge", *args, "--format", "json"]))
        return json.loads(stdout.getvalue())

    def test_list_validate_build_search_show_related_coverage_stale_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(4, self.run_cli(root, "validate")["total"])
            self.assertEqual(4, len(self.run_cli(root, "list")))
            self.assertEqual(4, self.run_cli(root, "build", "--fallback")["inserted"])
            self.assertEqual(PURCHASE, self.run_cli(root, "search", ALIAS)[0]["id"])
            self.assertIn("threshold", self.run_cli(root, "show", PURCHASE)["body"])
            self.assertEqual("EOC-SEC-001", self.run_cli(root, "related", PURCHASE)["outgoing"][0]["target"])
            self.assertEqual("partial", self.run_cli(root, "coverage")["functional/test"]["status"])
            stale = self.run_cli(root, "stale", "--source-revision", f"community={CHANGED_REVISION}", "--model", "purchase.order")
            self.assertEqual([PURCHASE], [row["id"] for row in stale])
            self.assertEqual("STALE", stale[0]["freshness"])
            exported = self.run_cli(root, "export", "--version", "20.0", "--edition", "community", "--limit", "1")
            self.assertEqual(1, len(exported))
            self.assertIn("body", exported[0])

    def test_empty_query_and_bad_revision_exit_nonzero(self):
        for args in (("search", ""), ("stale", "--source-revision", "bad")):
            with self.subTest(args=args):
                with (
                    patch("eoc.knowledge_cli.load_knowledge", return_value=catalog()),
                    contextlib.redirect_stderr(io.StringIO()),
                    self.assertRaises(SystemExit) as error,
                ):
                    main(["knowledge", *args])
                self.assertEqual(2, error.exception.code)
