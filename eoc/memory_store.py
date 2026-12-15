"""Project-scoped memory repository, explicit decisions and evidence admission."""

import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from . import memory_database as sql
from .change_detection import project_identity
from .distribution import resource_root
from .memory_evidence import Evidence, constraints, policy
from .memory_schema import (
    IDENTITY,
    INPUT_FIELDS,
    REVISION,
    STATES,
    clean_text,
    validate_input,
)
from .platform_support import BINARY, NOFOLLOW
from .workflow_store import digest, utc_now

ROOT = resource_root()
TRANSITIONS = {
    "review": ({"CANDIDATE"}, "PENDING_REVIEW"),
    "approve": ({"PENDING_REVIEW"}, "APPROVED"),
    "activate": ({"APPROVED"}, "ACTIVE"),
    "reject": ({"CANDIDATE", "PENDING_REVIEW", "APPROVED", "CONFLICTED"}, "REJECTED"),
    "stale": ({"APPROVED", "ACTIVE"}, "STALE"),
    "revalidate": ({"STALE", "CONFLICTED", "ACTIVE", "APPROVED"}, "PENDING_REVIEW"),
    "archive": (set(STATES) - {"ARCHIVED"}, "ARCHIVED"),
    "supersede": ({"ACTIVE", "CONFLICTED", "APPROVED", "STALE"}, "SUPERSEDED"),
}
CLOSED = {"REJECTED", "ARCHIVED", "SUPERSEDED"}
ORIGINS = {"operator", "collector", "fixture", "import", "promotion"}


def _normalized(value):
    return " ".join(value.casefold().split())


def _topic(row):
    identifier = row.get("decision_id") or row.get("topic") or row.get("error_signature") or row["title"]
    return digest(_normalized(identifier))


def _relation(row, other):
    if not (set(row["versions"]) & set(other["versions"]) and set(row["editions"]) & set(other["editions"])):
        return "incompatible target"
    if _normalized(row.get("resolution", row["summary"])) != _normalized(other.get("resolution", other["summary"])):
        return "conflicting resolution"
    return "similar candidate"


def _identity(row):
    # Only candidate fields participate. Distinct evidence remains attributable.
    normalized = {key: " ".join(value.split()) if isinstance(value, str) else value
                  for key, value in row.items() if key in INPUT_FIELDS and key != "evidence"}
    return digest(normalized)


def _hash(row):
    return digest({key: value for key, value in row.items()
                   if key in INPUT_FIELDS or key in ("project_id", "fingerprints", "origin", "repository_id")})


def _deadline(days):
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def _operator(actor):
    if (not isinstance(actor, str) or not IDENTITY.fullmatch(actor)
            or actor.lower().startswith(("agent", "odoo-", "system", "assistant", "collector"))):
        raise ValueError("a named local operator is required")
    return clean_text(actor)


def _record(db, row, action, actor, reason="", *, new=False):
    now = utc_now()
    row.update(updated_at=now, content_hash=_hash(row))
    encoded = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    checksum = digest(row)
    if new:
        db.execute("INSERT INTO memories VALUES (?,?,?,?,?,?,?,?,?)",
                   (row["id"], row["scope"], row["scope_id"], row["type"], row["status"],
                    _identity(row), _topic(row), encoded, checksum))
        sql.index_row(db, row)
    else:
        db.execute("UPDATE memories SET state=?,payload=?,checksum=? WHERE id=?",
                   (row["status"], encoded, checksum, row["id"]))
    db.execute("INSERT INTO revisions(id,payload,checksum) VALUES (?,?,?)", (row["id"], encoded, checksum))
    db.execute("INSERT INTO audit(id,action,actor,at,reason,checksum) VALUES (?,?,?,?,?,?)",
               (row["id"], action, actor, now, reason, checksum))


def _decode(record):
    row = sql.verified(*record)
    if row["content_hash"] != _hash(row):
        raise ValueError("memory content changed")
    return row


class MemoryStore:
    def __init__(self, project, *, root=None, agent=None, task_id=None, session_id=None,
                 source_config=None, revision=None, force_fallback=False, allow_source=True,
                 allow_organization=True, ledgers=None):
        self.project = Path(project).resolve(strict=True)
        self.root = Path(root or ROOT).resolve(strict=True)
        self.project_id = project_identity(self.project)
        self.path = self.project / ".eoc/memory.sqlite3"
        self.agent = agent
        self.task_id = task_id
        self.session_id = session_id
        self.source_config = source_config
        self.revision = revision
        self.force_fallback = force_fallback
        self.allow_source = allow_source
        self.allow_organization = allow_organization
        self.ledgers = ledgers
        for value in (agent, task_id, session_id):
            if value is not None and not IDENTITY.fullmatch(clean_text(value, 128)):
                raise ValueError("invalid host scope")
        if revision and not REVISION.fullmatch(revision):
            raise ValueError("expected exact source revision")

    @property
    def exists(self):
        return self.path.exists()

    def initialize(self):
        self._subjects()
        with sql.transaction(self, write=True, create=True) as db:
            return {"status": "PASS", "project_id": self.project_id, "schema_version": sql.VERSION,
                    "backend": sql.backend(db)}

    def _subjects(self):
        config = policy(self.project)
        if self.agent and self.agent in config.get("denied_agents", []):
            raise ValueError("memory access denied for this role")
        return {"project": self.project_id, "repository": config.get("repository", self.project_id),
                "organization": config.get("organization") if self.allow_organization else None, "agent": self.agent,
                "task": self.task_id, "session": self.session_id}

    def _visible_evidence(self, row):
        """A restricted host must authorize a linked ledger before reading its contents."""
        if self.ledgers is not None:
            for ref in row["evidence"]:
                if ref["origin"] == "ledger" and ref["path"].partition(":")[0] not in self.ledgers:
                    return False
                if ref["origin"] in {"project", "source"} and not self.allow_source:
                    return False
        return True

    def _access(self):
        entries = [(name, subject) for name, subject in self._subjects().items() if subject]
        clauses = ["(scope=? AND subject=?)" for _ in entries]
        return "(" + " OR ".join(clauses) + ")", [value for pair in entries for value in pair]

    def _read(self, db, identifier):
        access, params = self._access()
        record = db.execute(f"SELECT payload,checksum FROM memories WHERE id=? AND {access}",
                            [identifier, *params]).fetchone()
        if not record:
            raise ValueError("memory is unavailable in this scope")
        row = _decode(record)
        if not self._visible_evidence(row):
            raise ValueError("memory is unavailable in this scope")
        if (row["project_id"] != self.project_id or row["id"] != identifier
                or self._subjects().get(row["scope"]) != row["scope_id"]):
            raise ValueError("memory scope binding mismatch")
        return row

    def _new(self, value, evidence, *, origin, shared=False):
        row = validate_input(value)
        config = policy(self.project)
        scope = row["scope"]
        subject = self._subjects()[scope]
        if not subject or row.get("scope_id", subject) != subject:
            raise ValueError("memory scope is unavailable to this host")
        if scope == "organization" and not shared:
            raise ValueError("organization memory requires a separate authorized promotion")
        if scope == "agent" and row["agents"] != [subject]:
            raise ValueError("agent scope requires the exact owning role")
        row["scope_id"] = subject
        row["review_days"] = min(config.get("review_days", 3650), row.get("review_days", config.get("review_days", 90)))
        row["expiry_days"] = min(config.get("expiry_days", 3650), row.get("expiry_days", config.get("expiry_days", 365)))
        row["fingerprints"] = evidence.inspect(row, enforce=True)
        for item in row["evidence"]:
            item["sha256"] = row["fingerprints"][item["origin"] + ":" + item["path"]]
        now = utc_now()
        row.update(id=f"mem-{uuid4().hex}", project_id=self.project_id, repository_id=config.get("repository", self.project_id),
                   origin=origin, status="CANDIDATE", approval=None, verification="UNVERIFIED",
                   confidence="linked evidence awaiting independent review", occurrences=1, created_at=now,
                   last_verified=None, review_due=_deadline(row["review_days"]), expires_at=_deadline(row["expiry_days"]))
        return row

    def _insert(self, db, row, actor):
        existing = db.execute("SELECT id FROM memories WHERE identity=?", (_identity(row),)).fetchone()
        if existing:
            prior = self._read(db, existing[0])
            # A repeat must never silently replace approved evidence or extend its lifetime.
            incident = digest([row["origin"], row["evidence"]])
            if (row["evidence"] != prior["evidence"] or row["origin"] != prior["origin"]) and not db.execute(
                "SELECT 1 FROM audit WHERE id=? AND action='repeat' AND reason=?", (prior["id"], incident)
            ).fetchone():
                prior["occurrences"] += 1
                _record(db, prior, "repeat", actor, incident)
            return {**prior, "duplicate": True}
        _record(db, row, "capture", actor, new=True)
        return row

    def add(self, data, *, origin="operator", actor="operator"):
        return self.add_many([data], origin=origin, actor=actor)[0]

    def add_many(self, values, *, origin="operator", actor="operator"):
        if origin not in ORIGINS:
            raise ValueError("unknown candidate origin")
        actor = clean_text(actor, 128)
        evidence = Evidence(self)
        with sql.transaction(self, write=True, create=True) as db:
            return [self._insert(db, self._new(value, evidence, origin=origin), actor) for value in values]

    def _assess(self, row, evidence, config, version=None, edition=None):
        status = row["status"]
        reasons = []
        if status != "ACTIVE":
            reasons.append("lifecycle " + status)
        if version and version not in row["versions"]:
            reasons.append("incompatible Odoo version")
        if edition and edition not in row["editions"]:
            reasons.append("incompatible Odoo edition")
        if row["verification"] != "VERIFIED" or (row["approval"] or {}).get("hash") != row["content_hash"]:
            reasons.append("current approval and verification required")
        conflict = constraints(row, config)
        reasons.extend(conflict)
        freshness, issues = evidence.freshness(row)
        reasons.extend(issues)
        return {**row, "freshness": freshness, "eligible": not reasons, "reasons": reasons,
                "conflict_reasons": conflict}

    def get(self, identifier):
        with sql.transaction(self) as db:
            row = self._assess(self._read(db, identifier), Evidence(self), policy(self.project))
            self._overlap(db, row, self._access())
            return row

    def _overlap(self, db, row, access, version=None, edition=None):
        """Narrower permissions may expose a competing decision. Never mutate the wider scope."""
        if row["status"] != "ACTIVE":
            return
        clause, values = access
        query = ("SELECT payload,checksum FROM memories WHERE topic=? AND scope!=? "
                 "AND state IN ('ACTIVE','CONFLICTED') AND " + clause)
        for record in db.execute(query, [_topic(row), row["scope"], *values]):
            other = _decode(record)
            if ((version and version not in other["versions"]) or (edition and edition not in other["editions"])):
                continue
            if _relation(row, other) == "conflicting resolution":
                reason = ("conflicting resolution in visible scope " + other["id"]
                          if self._visible_evidence(other) else "conflicting resolution")
                row["reasons"].append(reason)
                row["conflict_reasons"].append(reason)
                row["eligible"] = False

    def candidates(self, terms, *, version=None, edition=None, kinds=None, scope=None, explain=False,
                   status=None, limit=None):
        if not self.exists:
            return []
        access, subjects_access = self._access()
        params = list(subjects_access)
        clauses = [access]
        if not explain:
            clauses.append("state='ACTIVE'")
        if status:
            clauses.append("state=?")
            params.append(status)
        if scope:
            clauses.append("scope=?")
            params.append(scope)
        if kinds:
            clauses.append("kind IN (" + ",".join("?" for _ in kinds) + ")")
            params.extend(kinds)
        config = policy(self.project)
        evidence = Evidence(self)
        result = []
        with sql.transaction(self) as db:
            match, words = sql.match_clause(db, terms, self.force_fallback)
            clauses.append(match)
            query = "SELECT payload,checksum FROM memories WHERE " + " AND ".join(clauses) + " ORDER BY id"
            if limit is not None:
                if type(limit) is not int or not 1 <= limit <= 10000:
                    raise ValueError("invalid result limit")
                query += " LIMIT ?"
                words.append(limit)
            subjects = self._subjects()
            for record in db.execute(query, params + words):
                row = _decode(record)
                if row["project_id"] != self.project_id or subjects.get(row["scope"]) != row["scope_id"]:
                    raise ValueError("memory record escaped project scope")
                if not self._visible_evidence(row):
                    continue
                item = self._assess(row, evidence, config, version, edition)
                self._overlap(db, item, (access, subjects_access), version, edition)
                if explain or item["eligible"]:
                    result.append(item)
        return result

    def list(self, *, status=None, memory_type=None, scope=None, limit=100):
        return self.candidates((), kinds=[memory_type] if memory_type else None, scope=scope, status=status,
                               limit=limit, explain=True)

    def _related(self, db, row):
        matches = db.execute("""SELECT payload,checksum FROM memories
                              WHERE topic=? AND scope=? AND subject=? AND id!=?
                              AND state NOT IN ('ARCHIVED','SUPERSEDED','REJECTED') ORDER BY id""",
                             (_topic(row), row["scope"], row["scope_id"], row["id"]))
        for match in matches:
            other = _decode(match)
            yield other, _relation(row, other)

    def related(self, identifier):
        with sql.transaction(self) as db:
            return [{"id": row["id"], "reason": reason, "status": row["status"]}
                    for row, reason in self._related(db, self._read(db, identifier))]

    def transition(self, identifier, action, *, actor, reason, replacement=None, evidence=None):
        """Human decisions bind verified evidence to the current version only."""
        actor = _operator(actor)
        reason = clean_text(reason, 400)
        if action not in TRANSITIONS:
            raise ValueError("unknown lifecycle action")
        allowed, target = TRANSITIONS[action]
        with sql.transaction(self, write=True) as db:
            row = self._read(db, identifier)
            if row["status"] not in allowed:
                raise ValueError("invalid lifecycle transition")
            verifier = Evidence(self)
            config = policy(self.project)
            if action == "revalidate":
                candidate = {name: value for name, value in row.items() if name in INPUT_FIELDS}
                if evidence:
                    candidate["evidence"] = evidence
                else:
                    candidate["evidence"] = [{"origin": item["origin"], "path": item["path"]}
                                             for item in row["evidence"]]
                observed = self._new(candidate, verifier, origin=row["origin"], shared=row["scope"] == "organization")
                if row.get("source_revision") and verifier.current_revision() != row["source_revision"]:
                    raise ValueError("a changed target needs a new scoped candidate")
                dependencies = {key for key in row["fingerprints"] if key.startswith(("method:", "module:"))}
                if dependencies - observed["fingerprints"].keys():
                    raise ValueError("revalidation requires the original source declarations")
                if observed["fingerprints"] == row["fingerprints"]:
                    raise ValueError("fresh evidence is required for revalidation")
                row.update(fingerprints=observed["fingerprints"], evidence=observed["evidence"], approval=None,
                           verification="UNVERIFIED", confidence="revalidation awaits human review",
                           review_due=observed["review_due"], expires_at=observed["expires_at"])
                sql.remove_index(db, identifier)
                sql.index_row(db, row)
            elif action in ("approve", "activate"):
                freshness, _ = verifier.freshness(row)
                if freshness != "CURRENT" or constraints(row, config):
                    raise ValueError("approval requires current, compatible evidence and policy")
                if action == "approve":
                    now = utc_now()
                    row.update(approval={"actor": actor, "at": now, "reason": reason, "hash": row["content_hash"]},
                               verification="VERIFIED", last_verified=now, confidence="operator reviewed linked evidence")
                elif (row["approval"] or {}).get("hash") != row["content_hash"] or row["verification"] != "VERIFIED":
                    raise ValueError("fresh approval required")
                else:
                    for other, relation in list(self._related(db, row)):
                        if relation == "conflicting resolution" and other["status"] in {"ACTIVE", "CONFLICTED"}:
                            target = "CONFLICTED"
                            if other["status"] == "ACTIVE":
                                other["status"] = "CONFLICTED"
                                _record(db, other, "conflict", actor, row["id"])
            elif action == "supersede":
                newer = self._read(db, replacement)
                if (newer["status"] not in {"APPROVED", "ACTIVE", "CONFLICTED"} or newer["id"] == identifier
                        or newer["scope_id"] != row["scope_id"] or newer["scope"] != row["scope"]
                        or _topic(newer) != _topic(row) or verifier.freshness(newer)[0] != "CURRENT"
                        or not set(newer["versions"]) & set(row["versions"])
                        or not set(newer["editions"]) & set(row["editions"])):
                    raise ValueError("supersession requires a related current approved replacement")
                row["superseded_by"] = newer["id"]
                if newer["status"] == "CONFLICTED":
                    newer["status"] = "APPROVED"
                    _record(db, newer, "resolve", actor, identifier)
            row["status"] = target
            _record(db, row, action, actor, reason)
            return row

    def refresh(self):
        evidence = Evidence(self)
        config = policy(self.project)
        access, params = self._access()
        changed = []
        with sql.transaction(self, write=True) as db:
            records = db.execute("SELECT payload,checksum FROM memories WHERE state IN ('ACTIVE','APPROVED') AND "
                                 + access, params).fetchall()
            for record in records:
                row = _decode(record)
                conflicts = constraints(row, config)
                freshness, issues = evidence.freshness(row)
                if conflicts or freshness != "CURRENT":
                    row["status"] = "CONFLICTED" if conflicts else "STALE"
                    _record(db, row, "freshness", "system", ", ".join(conflicts or issues)[:400])
                    changed.append(row["id"])
        return changed

    def audit(self, identifier=None, *, history=False):
        access, params = self._access()
        with sql.transaction(self) as db:
            if identifier:
                self._read(db, identifier)
                access += " AND id=?"
                params.append(identifier)
            condition = f" WHERE id IN (SELECT id FROM memories WHERE {access})"
            if history:
                subjects = self._subjects()
                rows = []
                for uid, payload, checksum in db.execute("SELECT id,payload,checksum FROM revisions" + condition
                                                        + " ORDER BY seq", params):
                    row = _decode((payload, checksum))
                    if (row["id"] != uid or row["project_id"] != self.project_id
                            or subjects.get(row["scope"]) != row["scope_id"]):
                        raise ValueError("memory revision binding mismatch")
                    rows.append(row)
                return rows
            cursor = db.execute("SELECT * FROM audit" + condition + " ORDER BY seq", params)
            names = [column[0] for column in cursor.description]
            return [dict(zip(names, row)) for row in cursor]

    def forget(self, identifier, *, actor, confirm=False):
        if confirm is not True:
            raise ValueError("explicit deletion confirmation required")
        actor = _operator(actor)
        with sql.transaction(self, write=True) as db:
            row = self._read(db, identifier)
            sql.remove_index(db, identifier)
            for table in ("memories", "revisions", "audit"):
                db.execute(f"DELETE FROM {table} WHERE id=?", (identifier,))
            db.execute("INSERT INTO audit(id,action,actor,at,reason,checksum) VALUES (?,?,?,?,?,?)",
                       (identifier, "forget", actor, utc_now(), "", row["content_hash"]))
        return {"status": "DELETED", "id": identifier}

    def stats(self):
        access, params = self._access()
        with sql.transaction(self) as db:
            counts = dict(db.execute("SELECT state,count(*) FROM memories WHERE " + access + " GROUP BY state", params))
            return {"backend": sql.backend(db), "total": sum(counts.values()), "counts": counts,
                    "schema_version": sql.VERSION, "project_id": self.project_id}

    def validate(self):
        with sql.transaction(self) as db:
            self._validate_db(db)
        return {"status": "PASS", **self.stats()}

    def _validate_db(self, db):
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("memory database integrity failure")
        fts = sql.backend(db) == "fts5"
        lexicon = dict(db.execute("SELECT id,terms FROM lexicon")) if fts else {}
        if fts and len(lexicon) != db.execute("SELECT count(*) FROM lexicon").fetchone()[0]:
            raise ValueError("duplicate memory index rows")
        for identifier, state, scope, subject, identity, topic, kind, payload, checksum in db.execute(
            "SELECT id,state,scope,subject,identity,topic,kind,payload,checksum FROM memories"
        ):
            row = _decode((payload, checksum))
            if kind != row["type"] or topic != _topic(row):
                raise ValueError("memory classification mismatch")
            if (row["id"], row["status"], row["scope"], row["scope_id"], _identity(row), row["project_id"]) != (
                    identifier, state, scope, subject, identity, self.project_id):
                raise ValueError("memory index binding mismatch")
            terms = [item[0] for item in db.execute("SELECT term FROM keywords WHERE id=? ORDER BY term", (identifier,))]
            if terms != sql.terms_for(row):
                raise ValueError("memory search index needs rebuilding")
            if fts and lexicon.pop(identifier, None) != " ".join(sql.encoded(terms)):
                raise ValueError("memory FTS index needs rebuilding")
        if lexicon or db.execute("SELECT id FROM keywords EXCEPT SELECT id FROM memories").fetchone():
            raise ValueError("orphan search index row")
        latest = {}
        for identifier, payload, checksum in db.execute("SELECT id,payload,checksum FROM revisions ORDER BY seq"):
            revision = _decode((payload, checksum))
            if (revision["id"], revision["project_id"]) != (identifier, self.project_id):
                raise ValueError("memory revision binding mismatch")
            latest[identifier] = checksum
        if latest != dict(db.execute("SELECT id,checksum FROM memories")):
            raise ValueError("memory history and current records disagree")
        history = db.execute("SELECT id,checksum FROM revisions ORDER BY seq")
        events = db.execute("SELECT id,checksum FROM audit WHERE action!='forget' ORDER BY seq")
        if list(history) != list(events):
            raise ValueError("audit and revision history disagree")

    def rebuild(self):
        with sql.transaction(self, write=True) as db:
            return {"status": "PASS", "backend": sql.rebuild(db, fallback=self.force_fallback)}

    def backup(self, name):
        self._require_admin()
        if not IDENTITY.fullmatch(name):
            raise ValueError("use a short backup label")
        target = self.path.with_name(f"memory-{name}.backup")
        with sql.transaction(self) as db:
            self._validate_db(db)
            fd = os.open(target, os.O_EXCL | os.O_CREAT | os.O_WRONLY | NOFOLLOW | BINARY, 0o600)
            os.close(fd)
            output = sqlite3.connect(target)
            try:
                db.backup(output)
            finally:
                output.close()
        return {"status": "PASS", "backup": name}

    def restore(self, name, *, confirm=False):
        self._require_admin()
        if not confirm or not IDENTITY.fullmatch(name):
            raise ValueError("explicit restore confirmation and backup label required")
        target = self.path.with_name(f"memory-{name}.backup")
        with sql.transaction(self, path=target) as source, sql.transaction(self, write=True, create=True) as db:
            self._validate_db(source)
            forgotten = list(db.execute("SELECT * FROM audit WHERE action='forget'"))
            if any(source.execute("SELECT 1 FROM memories WHERE id=?", (item[1],)).fetchone() for item in forgotten):
                raise ValueError("backup contains forgotten records")
            for table in ("memories", "audit", "revisions"):
                db.execute(f"DELETE FROM {table}")
                entries = source.execute(f"SELECT * FROM {table}")
                marks = ",".join("?" for _ in entries.description)
                db.executemany(f"INSERT INTO {table} VALUES ({marks})", entries)
            for _, identifier, action, actor, at, reason, checksum in forgotten:
                if not db.execute("SELECT 1 FROM audit WHERE id=?", (identifier,)).fetchone():
                    db.execute("INSERT INTO audit(id,action,actor,at,reason,checksum) VALUES (?,?,?,?,?,?)",
                               (identifier, action, actor, at, reason, checksum))
            # A backup is historical evidence. Rollback of trust decisions requires fresh review.
            for record in db.execute("SELECT payload,checksum FROM memories WHERE state IN ('ACTIVE','APPROVED')").fetchall():
                row = _decode(record)
                row["status"] = "STALE"
                _record(db, row, "restore", "operator", "Review evidence after restore")
            sql.rebuild(db, fallback=self.force_fallback)
            self._validate_db(db)
        return {"status": "PASS", **self.stats()}

    def _require_admin(self):
        if self.agent or self.task_id or self.session_id:
            raise ValueError("a project operator is required for database maintenance")
