"""Project-bound SQLite transactions and derived lexical indexes."""

import json
import os
import sqlite3
import stat
from contextlib import contextmanager, suppress

from .memory_schema import ARRAYS, TEXT, tokens
from .platform_support import NOFOLLOW, private
from .workflow_store import digest

APPLICATION = 0x454F434D
VERSION = 2
SCHEMA = (
    "CREATE TABLE meta (project TEXT PRIMARY KEY, backend TEXT NOT NULL)",
    """CREATE TABLE memories (
        id TEXT PRIMARY KEY, scope TEXT NOT NULL, subject TEXT NOT NULL, kind TEXT NOT NULL,
        state TEXT NOT NULL, identity TEXT UNIQUE NOT NULL, topic TEXT NOT NULL,
        payload TEXT NOT NULL, checksum TEXT NOT NULL)""",
    "CREATE INDEX scope_lookup ON memories(scope,subject,state,kind)",
    "CREATE INDEX topic_lookup ON memories(topic,scope,subject)",
    """CREATE TABLE audit (
        seq INTEGER PRIMARY KEY, id TEXT NOT NULL, action TEXT NOT NULL,
        actor TEXT NOT NULL, at TEXT NOT NULL, reason TEXT NOT NULL, checksum TEXT NOT NULL)""",
    "CREATE INDEX audit_lookup ON audit(id,seq)",
    """CREATE TABLE revisions (
        seq INTEGER PRIMARY KEY, id TEXT NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL)""",
    "CREATE INDEX revision_lookup ON revisions(id,seq)",
)


def protect(path, *, directory=False, create=False):
    if create:
        if directory:
            path.mkdir(mode=0o700, exist_ok=True)
        else:
            try:
                file = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | NOFOLLOW, 0o600)
            except FileExistsError:
                pass
            else:
                os.close(file)
    info = path.lstat()
    if not private(path, info, 0o022 if directory else 0o077):
        raise ValueError("unsafe memory state permissions")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("expected a local state directory")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("expected an unlinked regular memory file")


def terms_for(row):
    pieces = [row.get(key, "") for key in (*TEXT, "id", "type")]
    for key in ARRAYS:
        pieces.extend(row[key])
    pieces.extend(item["path"] for item in row["evidence"])
    return sorted(tokens(" ".join(pieces)))


def encoded(words):
    # FTS5 unicode61 and the fallback must recognize the same Myanmar syllables.
    return ["t" + word.encode().hex() for word in words]


def _index(db, row, fts):
    terms = terms_for(row)
    db.executemany("INSERT INTO keywords(term,id) VALUES (?,?)", ((word, row["id"]) for word in terms))
    if fts:
        db.execute("INSERT INTO lexicon(id,terms) VALUES (?,?)", (row["id"], " ".join(encoded(terms))))


def verified(payload, checksum):
    row = json.loads(payload)
    if digest(row) != checksum:
        raise ValueError("memory record integrity mismatch")
    return row


def rebuild(db, *, fallback=False):
    db.execute("DROP TABLE IF EXISTS keywords")
    db.execute("CREATE TABLE keywords(term TEXT, id TEXT, PRIMARY KEY(term,id)) WITHOUT ROWID")
    db.execute("CREATE INDEX keyword_owner ON keywords(id)")
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='lexicon'").fetchone():
        db.execute("DROP TABLE lexicon")
    backend = "fallback"
    if not fallback:
        try:
            db.execute("CREATE VIRTUAL TABLE lexicon USING fts5(id UNINDEXED,terms)")
            backend = "fts5"
        except sqlite3.OperationalError as exc:
            if "no such module" not in str(exc):
                raise
    for payload, checksum in db.execute("SELECT payload,checksum FROM memories"):
        _index(db, verified(payload, checksum), backend == "fts5")
    db.execute("UPDATE meta SET backend=?", (backend,))
    return backend


def backend(db):
    return db.execute("SELECT backend FROM meta").fetchone()[0]


def index_row(db, row):
    _index(db, row, backend(db) == "fts5")


def remove_index(db, identifier):
    db.execute("DELETE FROM keywords WHERE id=?", (identifier,))
    if backend(db) == "fts5":
        db.execute("DELETE FROM lexicon WHERE id=?", (identifier,))


def match_clause(db, words, fallback):
    words = sorted(set(words))
    if len(words) > 256:
        raise ValueError("memory query exceeds 256 terms")
    if not words:
        return "1", []
    if not fallback and backend(db) == "fts5":
        try:
            db.execute("SELECT rowid FROM lexicon LIMIT 0")
        except sqlite3.OperationalError as exc:
            if "no such module" not in str(exc):
                raise
        else:
            return "id IN (SELECT id FROM lexicon WHERE lexicon MATCH ?)", [" OR ".join(encoded(words))]
    placeholders = ",".join("?" for _ in words)
    return f"id IN (SELECT id FROM keywords WHERE term IN ({placeholders}))", words


def _prepare(db, project_id, write, fallback):
    app = db.execute("PRAGMA application_id").fetchone()[0]
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if write and (app, version) == (0, 0) and not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        for sql in SCHEMA:
            db.execute(sql)
        db.execute("INSERT INTO meta VALUES (?, 'fallback')", (project_id,))
        db.execute(f"PRAGMA application_id={APPLICATION}")
        db.execute("PRAGMA user_version=1")
        app, version = APPLICATION, 1
    if app != APPLICATION or version not in (1, VERSION):
        raise ValueError("unsupported memory database")
    if db.execute("SELECT project FROM meta").fetchall() != [(project_id,)]:
        raise ValueError("memory database belongs to another project")
    if version == 1:
        if not write:
            raise ValueError("memory index migration required, run memory init")
        rebuild(db, fallback=fallback)
        db.execute(f"PRAGMA user_version={VERSION}")


@contextmanager
def transaction(store, *, write=False, create=False, path=None):
    path = path or store.path
    db = None
    try:
        protect(path.parent, directory=True, create=create)
        protect(path, create=create)
        for suffix in ("-journal", "-wal", "-shm"):
            extra = path.with_name(path.name + suffix)
            # A concurrent writer may finish and remove a journal during this check.
            with suppress(FileNotFoundError):
                protect(extra)
        db = sqlite3.connect(path.as_uri() + ("?mode=rw" if write else "?mode=ro"),
                             uri=True, isolation_level=None, timeout=10)
        db.execute("PRAGMA trusted_schema=OFF")
        if write:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        _prepare(db, store.project_id, write, store.force_fallback)
        yield db
        db.commit()
    except sqlite3.Error as error:
        raise ValueError("memory database transaction or integrity check failed") from error
    finally:
        if db is not None:
            db.close()
