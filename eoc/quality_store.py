"""Project-local quality history and static result reuse."""

import json
import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

from .change_detection import project_identity
from .platform_support import NOFOLLOW, private
from .workflow_store import digest

STORE = ".eoc/quality.sqlite3"


@contextmanager
def _connection(project, *, write=False):
    root = Path(project).resolve(strict=True)
    path = root / STORE
    if write:
        path.parent.mkdir(mode=0o700, exist_ok=True)
    try:
        directory = path.parent.lstat()
    except FileNotFoundError:
        yield None
        return
    if not stat.S_ISDIR(directory.st_mode) or not private(path.parent, directory, 0o022):
        raise ValueError("unsafe local quality state directory")
    if write:
        try:
            file = os.open(path, os.O_CREAT | os.O_EXCL | NOFOLLOW | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(file)
    try:
        info = path.lstat()
    except FileNotFoundError:
        yield None
        return
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not private(path, info):
        raise ValueError("unsafe local quality state file")
    uri = path.as_uri() + ("?mode=rw" if write else "?mode=ro")
    connection = None
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=10)
        with connection:
            connection.execute("PRAGMA trusted_schema = OFF")
            if write:
                connection.execute("CREATE TABLE IF NOT EXISTS reports (project TEXT, consumed INTEGER PRIMARY KEY, "
                                   "fingerprint TEXT, cache_key TEXT, payload TEXT, checksum TEXT)")
                connection.execute("CREATE INDEX IF NOT EXISTS quality_scope ON reports (project, cache_key, consumed)")
            yield connection
    except sqlite3.Error as error:
        raise ValueError("local quality history is unavailable") from error
    finally:
        if connection is not None:
            connection.close()


def get_report(project, *, fingerprint=None, cache_key=None):
    with _connection(project) as connection:
        if connection is None:
            return None
        conditions = ["project = ?"]
        args = [project_identity(project)]
        for column, value in (("fingerprint", fingerprint), ("cache_key", cache_key)):
            if value is not None:
                conditions.append(f"{column} = ?")
                args.append(value)
        row = connection.execute("SELECT payload, checksum FROM reports WHERE " + " AND ".join(conditions)
                                 + " ORDER BY consumed DESC LIMIT 1", args).fetchone()
    if row is None:
        return None
    payload = json.loads(row[0])
    if payload.get("schema_version") != 1 or payload["scope"].get("project_id") != args[0] or digest(payload) != row[1]:
        raise ValueError("stored quality report has changed or belongs to another project")
    if payload.get("fingerprint") != fingerprint and fingerprint is not None:
        raise ValueError("stored quality report fingerprint does not match")
    return payload


def save_report(project, report, *, cache_key=None):
    with _connection(project, write=True) as connection:
        connection.execute("INSERT INTO reports (project, fingerprint, cache_key, payload, checksum) VALUES (?, ?, ?, ?, ?)",
                           (project_identity(project), report["fingerprint"], cache_key,
                            json.dumps(report, ensure_ascii=False, sort_keys=True), digest(report)))
