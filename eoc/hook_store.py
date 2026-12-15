"""Project-scoped SQLite event claims, history and validation cache."""

import json

from .workflow_store import WorkflowStore, WorkflowStoreError, redact

_APPLICATION_ID = 0x454F4348


class HookStore(WorkflowStore):
    """A private hook database with workflow-grade local file safety."""

    def __init__(self, project):
        super().__init__(project)
        self.path = self.root / ".eoc" / "hooks.sqlite3"

    def _check_database(self, connection, *, create):
        application = connection.execute("PRAGMA application_id").fetchone()[0]
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if create and application == 0 and version == 0:
            if connection.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise WorkflowStoreError("database does not belong to EOC hooks")
            connection.execute("CREATE TABLE project (id TEXT PRIMARY KEY)")
            connection.execute("INSERT INTO project VALUES (?)", (self.project_id,))
            connection.execute("""CREATE TABLE events (
                ordinal INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, fingerprint TEXT NOT NULL,
                event TEXT NOT NULL, result TEXT)""")
            connection.execute("CREATE TABLE cache (fingerprint TEXT PRIMARY KEY, output TEXT NOT NULL)")
            connection.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
            connection.execute("PRAGMA user_version = 1")
            return
        if application != _APPLICATION_ID or version != 1:
            raise WorkflowStoreError("unsupported hook history schema")
        if connection.execute("SELECT id FROM project").fetchone() != (self.project_id,):
            raise WorkflowStoreError("hook history belongs to a different project")

    def claim(self, event, fingerprint):
        with self._connection(write=True, create=True) as connection:
            row = connection.execute("SELECT fingerprint, result FROM events WHERE id=?", (event["event_id"],)).fetchone()
            if row is not None:
                if row[0] != fingerprint:
                    raise ValueError("hook event ID is already bound to a different event")
                return (False, json.loads(row[1]) if row[1] is not None else None)
            connection.execute("INSERT INTO events (id, fingerprint, event) VALUES (?, ?, ?)",
                               (event["event_id"], fingerprint, json.dumps(redact(event))))
            return True, None

    def cached(self, fingerprint):
        with self._connection() as connection:
            row = connection.execute("SELECT output FROM cache WHERE fingerprint=?", (fingerprint,)).fetchone()
            return json.loads(row[0]) if row is not None else None

    def finish(self, event_id, output, cache):
        with self._connection(write=True) as connection:
            connection.execute("UPDATE events SET result=? WHERE id=? AND result IS NULL",
                               (json.dumps(redact(output), allow_nan=False), event_id))
            connection.executemany("INSERT OR IGNORE INTO cache VALUES (?, ?)",
                                   ((key, json.dumps(redact(value), allow_nan=False)) for key, value in cache.items()))

    def history(self, limit):
        if not self.path.exists() and not self.path.is_symlink():
            return []
        with self._connection() as connection:
            rows = connection.execute("SELECT event, result FROM events ORDER BY ordinal DESC LIMIT ?", (limit,))
            return [json.loads(summary) if summary is not None else
                    {"status": "BLOCKED", "reason": "event still running or interrupted", "event": json.loads(event),
                     "results": [], "reused": False}
                    for event, summary in rows]
