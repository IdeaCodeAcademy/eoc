"""Offline lexical search over the canonical EOC knowledge catalog."""

import hashlib
import json
import re
import sqlite3
import stat
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

from .knowledge import Document, KnowledgeCatalog
from .target_selection import knowledge_for

INDEX_PATH = Path(".eoc/knowledge.sqlite3")
_APPLICATION_ID = 0x454F434B  # EOCK, identifies the derived EOC knowledge cache
_SCHEMA_VERSION = 1
_ENTITY_KEYS = ("modules", "models", "fields", "methods")
_TEXT_KEYS = ("category", "topic", "title")
_TERM_KEYS = ("aliases", "keywords", *_ENTITY_KEYS)
_STOP_WORDS = frozenset(["a", "an", "and", "as", "at", "based", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with"])
_IDENTIFIER = re.compile(r"(?:[a-z_]\w*\.)+[a-z_]\w*|eoc-kb-[a-z0-9-]+", re.ASCII)
_EVIDENCE_WEIGHT = {"VERIFIED": 16, "PARTIALLY_VERIFIED": 8, "DEPRECATED": -8}


class KnowledgeIndexError(RuntimeError):
    """An invalid or unsafe knowledge cache."""


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text.casefold()).split())


def _words(text: str) -> set[str]:
    normalized = _normalize(text)
    return set("".join(
        char if char.isalnum() or char == "_" or unicodedata.category(char).startswith("M") else " "
        for char in normalized
    ).split())


def _encoded(term: str) -> str:
    # ASCII tokens preserve the same boundaries in SQLite and Python, including Myanmar marks.
    return "t" + term.encode().hex()


def _index_terms(document: Document) -> str:
    values = [document.id, document.body]
    values.extend(document.metadata[key] for key in _TEXT_KEYS)
    for key in _TERM_KEYS:
        values.extend(document.metadata.get(key, ()))
    return " " + " ".join(map(_encoded, sorted(_words(" ".join(values))))) + " "


def _fingerprint(document: Document) -> str:
    payload = (unicodedata.unidata_version, document.path, document.metadata, document.body)
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def _index_path(root: Path, *, create: bool) -> Path | None:
    root = root.resolve(strict=True)
    directory = root / INDEX_PATH.parent
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    try:
        directory_info = directory.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(directory_info.st_mode):
        raise KnowledgeIndexError(f"unsafe knowledge index directory: {INDEX_PATH.parent}")
    path = root / INDEX_PATH
    for candidate in (path, *(path.with_name(path.name + suffix) for suffix in ("-wal", "-shm", "-journal"))):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise KnowledgeIndexError(f"unsafe knowledge index file: {candidate.relative_to(root)}")
    return path if create or path.is_file() else None


@contextmanager
def _connect(path: Path | None):
    with closing(sqlite3.connect(path or ":memory:")) as connection:
        connection.execute("PRAGMA trusted_schema = OFF")
        yield connection


def _supports_fts5(connection: sqlite3.Connection) -> bool:
    try:
        connection.execute("CREATE VIRTUAL TABLE temp.eoc_fts_probe USING fts5(term)")
    except sqlite3.OperationalError as error:
        if "no such module: fts5" in str(error).casefold():
            return False
        raise
    connection.execute("DROP TABLE temp.eoc_fts_probe")
    return True


def _initialize(connection: sqlite3.Connection) -> None:
    application_id, = connection.execute("PRAGMA application_id").fetchone()
    version, = connection.execute("PRAGMA user_version").fetchone()
    if application_id == _APPLICATION_ID and version == _SCHEMA_VERSION:
        return
    has_tables = connection.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
    if application_id or version or has_tables:
        raise KnowledgeIndexError("unknown knowledge index format; move the cache aside and run knowledge build")
    connection.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
    connection.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")
    connection.execute("CREATE TABLE documents(id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, terms TEXT NOT NULL)")
    connection.execute("CREATE TABLE settings(fts_current INTEGER NOT NULL)")
    connection.execute("INSERT INTO settings VALUES (0)")


def _synchronize(connection: sqlite3.Connection, documents: tuple[Document, ...], *,
                 rebuild: bool, force_fallback: bool) -> dict:
    use_fts = not force_fallback and _supports_fts5(connection)
    _initialize(connection)
    stored = dict(connection.execute("SELECT id, fingerprint FROM documents"))
    fingerprints = {document.id: _fingerprint(document) for document in documents}
    removed = sorted(stored.keys() - fingerprints.keys())
    changed = [document for document in documents if rebuild or fingerprints[document.id] != stored.get(document.id)]
    if rebuild:
        connection.execute("DELETE FROM documents")
    else:
        connection.executemany("DELETE FROM documents WHERE id = ?", ((id_,) for id_ in removed))
    connection.executemany(
        "INSERT OR REPLACE INTO documents VALUES (?, ?, ?)",
        ((document.id, fingerprints[document.id], _index_terms(document)) for document in changed),
    )
    if use_fts:
        _update_fts(connection, changed, removed, rebuild=rebuild)
    elif rebuild or changed or removed:
        connection.execute("UPDATE settings SET fts_current = 0")
    updated = sum(document.id in stored for document in changed)
    return {
        "backend": "fts5" if use_fts else "fallback",
        "indexed": len(documents), "inserted": len(changed) - updated,
        "updated": updated, "deleted": len(removed), "unchanged": len(documents) - len(changed),
        "rebuilt": rebuild,
    }


def _update_fts(connection: sqlite3.Connection, changed: list[Document], removed: list[str], *, rebuild: bool) -> None:
    connection.execute("CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(id UNINDEXED, terms)")
    current, = connection.execute("SELECT fts_current FROM settings").fetchone()
    if rebuild or not current:
        connection.execute("DELETE FROM knowledge_fts")
        connection.execute("INSERT INTO knowledge_fts SELECT id, terms FROM documents")
        connection.execute("UPDATE settings SET fts_current = 1")
    else:
        connection.executemany("DELETE FROM knowledge_fts WHERE id = ?", ((id_,) for id_ in removed))
        for document in changed:
            connection.execute("DELETE FROM knowledge_fts WHERE id = ?", (document.id,))
            connection.execute("INSERT INTO knowledge_fts SELECT id, terms FROM documents WHERE id = ?", (document.id,))


def build_index(catalog: KnowledgeCatalog, root: Path, *, rebuild: bool = False, force_fallback: bool = False) -> dict:
    """Synchronize the rebuildable cache at the fixed project-relative location."""
    path = _index_path(root, create=True)
    try:
        with _connect(path) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            stats = _synchronize(connection, catalog.documents, rebuild=rebuild, force_fallback=force_fallback)
    except sqlite3.DatabaseError as error:
        raise KnowledgeIndexError("cannot build knowledge index; move an invalid cache aside and retry") from error
    return {**stats, "path": INDEX_PATH.as_posix(), "bytes": path.stat().st_size}


def _candidate_ids(path: Path | None, documents: tuple[Document, ...], terms: set[str], *,
                   force_fallback: bool) -> set[str]:
    encoded = sorted(map(_encoded, terms))
    with _connect(path) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        stats = _synchronize(connection, documents, rebuild=False, force_fallback=force_fallback)
        if stats["backend"] == "fts5":
            rows = connection.execute("SELECT id FROM knowledge_fts WHERE knowledge_fts MATCH ?", (" OR ".join(encoded),))
        else:
            rows = connection.execute(
                "SELECT id FROM documents WHERE " + " OR ".join("terms LIKE ?" for _ in encoded),
                tuple(f"% {term} %" for term in encoded),
            )
        return {id_ for id_, in rows}


def _rank(document: Document, phrase: str, terms: set[str]) -> tuple[int, list[str]]:
    metadata = document.metadata
    title = _normalize(metadata["title"])
    aliases = {_normalize(value) for value in metadata.get("aliases", ())}
    keywords = {_normalize(value) for value in metadata.get("keywords", ())}
    entities = {_normalize(value) for key in _ENTITY_KEYS for value in metadata.get(key, ())}
    body = _normalize(document.body)
    score, reasons = 0, []
    for match, weight, reason in (
        (_normalize(document.id) == phrase, 1000, "exact identifier"),
        (title == phrase, 800, "exact title"),
        (phrase in aliases, 600, "exact alias"),
        (phrase in entities, 500, "exact technical identifier"),
        (phrase in keywords, 350, "exact keyword"),
    ):
        if match:
            score, reasons = weight, [reason]
            break
    if not score and _IDENTIFIER.fullmatch(phrase) and not re.search(rf"(?<![\w.]){re.escape(phrase)}(?![\w.])", body):
        return 0, []
    groups = (
        (title, 24, "title terms"), (" ".join(aliases), 20, "alias terms"),
        (" ".join(keywords), 16, "keyword terms"), (" ".join(entities), 12, "technical terms"),
        (f"{metadata['category']} {metadata['topic']}", 8, "topic terms"), (body, 4, "body terms"),
    )
    relevance = 0
    covered = set()
    for value, weight, reason in groups:
        hits = terms & _words(value)
        if hits:
            relevance += len(hits) * weight
            covered.update(hits)
            reasons.append(f"{reason}: {', '.join(sorted(hits))}")
    # Exact-match tiers retain their ordering even for long inputs.
    lexical_score = (relevance + len(covered) * 12) // len(terms)
    return score + lexical_score, reasons


def matches_filters(metadata: dict, *, category: str | None, module: str | None, model: str | None) -> bool:
    """Use exact metadata matches for structural search filters."""
    return (
        (category is None or _normalize(category) == _normalize(metadata["category"]))
        and (module is None or _normalize(module) in {_normalize(value) for value in metadata.get("modules", ())})
        and (model is None or _normalize(model) in {_normalize(value) for value in metadata.get("models", ())})
    )


def search(catalog: KnowledgeCatalog, query: str, *, version: str | None = None, edition: str | None = None,
           category: str | None = None, module: str | None = None, model: str | None = None,
           verified_only: bool = False, verification: str | None = None, freshness: str | None = None,
           limit: int | None = 10, overrides: dict | None = None, cache_root: Path | None = None,
           force_fallback: bool = False, community_revision: str | None = None) -> list[dict]:
    """Return deterministic records ranked by lexical relevance and scoped evidence."""
    phrase = _normalize(query)
    if not phrase:
        raise ValueError("search query must not be empty")
    if limit is not None and limit < 0:
        raise ValueError("limit must not be negative")
    catalog = knowledge_for(catalog, version, edition, revision=community_revision)
    catalog.validate_overrides(overrides)
    terms = _words(phrase)
    # SQLite receives only tokens, with a fixed upper bound on MATCH/LIKE clauses.
    terms = set(sorted(terms - _STOP_WORDS or terms)[:32])
    if not terms or limit == 0:
        return []
    cache = _index_path(cache_root, create=False) if cache_root is not None else None
    try:
        candidates = _candidate_ids(cache, catalog.documents, terms, force_fallback=force_fallback)
    except (sqlite3.DatabaseError, KnowledgeIndexError):
        if cache is None:
            raise
        candidates = _candidate_ids(None, catalog.documents, terms, force_fallback=force_fallback)
    results = []
    for document in catalog.documents:
        if document.id not in candidates or not document.applies(version, edition):
            continue
        if not matches_filters(document.metadata, category=category, module=module, model=model):
            continue
        scoped = catalog.verification(document, version, edition)
        if (verified_only and scoped != "VERIFIED") or (verification and scoped != verification):
            continue
        fresh = catalog.freshness(document, overrides)
        if freshness and fresh != freshness:
            continue
        score, reasons = _rank(document, phrase, terms)
        if not score:
            continue
        if version in document.metadata["versions"]:
            score += 6
            reasons.append(f"exact target series: {version}")
        score += _EVIDENCE_WEIGHT.get(scoped, 0)
        reasons.append(f"evidence: {scoped}")
        if fresh == "STALE":
            score -= 12
            reasons.append("source revision changed; revalidate")
        results.append({**document.record(), "verification_status": scoped,
                        "freshness": fresh, "score": score, "reasons": reasons})
    return sorted(results, key=lambda result: (-result["score"], result["id"]))[:limit]
