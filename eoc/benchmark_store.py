"""Operator-only SQLite journal with per-record integrity checks and scoped cleanup."""

import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .benchmark_experiment import digest

IDENTIFIER = re.compile("[a-f0-9]{32}")


class Journal:
    def __init__(self, path, catalog):
        home = Path(path).absolute()
        if home.is_symlink() or home.resolve().is_relative_to(catalog.resolve()):
            raise ValueError("Use a private result directory outside the dataset.")
        if home.parent.exists() and home.parent.is_symlink():
            raise ValueError("Redirected journal directory.")
        self.home = home.resolve()
        self.file = self.home / "benchmark.sqlite3"

    @contextmanager
    def _open(self, *, create=False):
        if create:
            self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.home.exists():
            yield None
            return
        for path in [self.home, *self.home.glob("benchmark.sqlite3*")]:
            info = path.lstat()
            if (path.is_symlink() or (path != self.home and (not path.is_file() or info.st_nlink != 1))
                    or (os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
                raise ValueError("Expected local, owner-only benchmark storage.")
        if not self.file.exists():
            if not create:
                yield None
                return
            os.close(os.open(self.file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        db = sqlite3.connect(self.file, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("PRAGMA trusted_schema=OFF")
                if create:
                    db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, kind TEXT, stamp TEXT, "
                               "payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
                yield db
        finally:
            db.close()

    def save(self, kind, payload):
        if kind not in ("dry-run", "calibrate"):
            raise ValueError("This phase records local dry runs and calibrations only.")
        row = {"id": uuid.uuid4().hex, "kind": kind, "stamp": datetime.now(UTC).isoformat(), "payload": payload}
        sha = digest(row)
        with self._open(create=True) as db:
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?)", (row["id"], kind, row["stamp"],
                       json.dumps(payload, allow_nan=False, ensure_ascii=False), sha))
        return {"run_id": row["id"], "sha256": sha}

    def read(self, identifier=None):
        if identifier is not None and not IDENTIFIER.fullmatch(identifier):
            raise ValueError("Invalid run ID.")
        with self._open() as db:
            if db is None:
                rows = []
            else:
                sql = "SELECT * FROM runs WHERE id=?" if identifier else "SELECT * FROM runs ORDER BY rowid DESC"
                rows = [dict(r) for r in db.execute(sql, (identifier,) if identifier else ())]
        if identifier and not rows:
            raise ValueError("Unknown run ID.")
        for row in rows:
            stored = row.pop("sha256")
            row["payload"] = json.loads(row["payload"])
            if stored != digest(row):
                raise ValueError("Benchmark result integrity mismatch.")
            row["sha256"] = stored
        return rows

    def remove(self, identifier):
        record, = self.read(identifier)
        with self._open() as db:
            count = db.execute("DELETE FROM runs WHERE id=? AND sha256=?", (identifier, record["sha256"])).rowcount
        if count != 1:
            raise ValueError("The receipt changed before removal.")
        return {"status": "PASS", "removed": identifier, "scope": "Selected local journal record only"}

