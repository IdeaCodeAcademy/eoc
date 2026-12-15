"""Private, read-only workflow handoff snapshots with live resume checks."""

import argparse
import hashlib
import json
from pathlib import Path
from uuid import uuid4

from .memory_database import protect, verified
from .memory_schema import clean_text
from .phase7_workflow import BINDING, REPORT
from .task_status import portable_path, stable_id
from .workflow_engine import DONE, _binding, _check_revision_files, _observed_files
from .workflow_store import (
    WorkflowStore,
    WorkflowTransaction,
    approval_status,
    digest,
    lease_expired,
    utc_now,
    verify_artifact,
)

APPLICATION_ID = 0x454F4350
UNAVAILABLE = (OSError, RuntimeError, ValueError, KeyError, TypeError, AttributeError)


def _source(project, run):
    """Bind the indexed inventory as well as its observed revision, even after rescans."""
    from .source_index import _snapshot, status
    from .source_project import load_project

    task = run["task"]
    config, revision = task.get("source_config"), run["source_revision"]
    observed_discovery = any(spec.get("operation") == "source_discovery"
                             and run["stages"][spec["id"]]["state"] == "COMPLETED"
                             for spec in run["plan"]["stages"])
    if not config and not revision and not observed_discovery:
        return {"state": "NOT_APPLICABLE"}
    scope = load_project(project, config=config, version=task["version"], edition=task["edition"])
    info = status(scope)
    if info["state"] != "CURRENT" or not scope.sources:
        return {"state": "STALE" if info["state"] == "STALE" else "UNKNOWN"}
    if any(item.version and item.version != task["version"] for item in scope.sources):
        return {"state": "STALE"}
    if revision:
        roots = [item for item in scope.sources if item.type == task["edition"]]
        if not roots or any(not root.revision for root in roots):
            return {"state": "UNKNOWN"}
        if any(root.revision != revision or root.dirty for root in roots):
            return {"state": "STALE"}
    fingerprint = hashlib.sha256(digest(info["sources"]).encode())
    with _snapshot(scope) as (db, _):
        for name, path, sha in db.execute("SELECT source, path, fingerprint FROM files ORDER BY source, path"):
            if not sha:
                return {"state": "UNKNOWN"}
            fingerprint.update(digest([name, path, sha]).encode())
    return {"state": "CURRENT", "fingerprint": fingerprint.hexdigest()}


def _decisions(project, run, identifiers):
    from .memory_store import MemoryStore

    task = run["task"]
    store = MemoryStore(project, source_config=task.get("source_config"))
    references = []
    for identifier in sorted(set(identifiers)):
        row = store.get(identifier)
        if (row["type"] != "architecture_decision" or not row["eligible"]
                or task["version"] not in row["versions"] or task["edition"] not in row["editions"]):
            raise ValueError("expected a current, authorized design decision for this target")
        references.append({"id": identifier, "hash": row["content_hash"]})
    return references


def _workflow(store, identifier):
    with store._connection() as db:
        if identifier is None:
            rows = db.execute("SELECT id FROM runs WHERE project_id=? LIMIT 2", (store.project_id,)).fetchall()
            if len(rows) != 1:
                raise ValueError("select a specific workflow using --run")
            identifier = rows[0][0]
        run = store._snapshot(db, identifier)
        if not all(key in run for key in ("plan", "task", "files", "permissions", "mode", "source_revision")):
            raise ValueError("checkpoint requires a Phase 6 workflow")
        tx = WorkflowTransaction(db, run, "operator", project=store.root)
        artifacts = tx.artifacts()
        by_id = {row["id"]: row for row in artifacts}
        if any(not verify_artifact(row, project_id=store.project_id, run_id=identifier) for row in artifacts):
            raise ValueError("checkpoint workflow artifacts failed integrity checks")
        for spec in run["plan"]["stages"]:
            stage = spec["id"]
            record = run["stages"][stage]
            latest = record.get("latest_artifact")
            if latest and by_id.get(latest, {}).get("stage_id") != stage:
                raise ValueError("workflow stage evidence missing")
            if record.get("lease") and lease_expired(record["lease"]):
                raise ValueError("workflow claim expired")
            if (spec["type"] == "approval" and record["state"] == "APPROVED"
                    and approval_status(tx.approvals(stage), _binding(run, tx, spec)) != "APPROVED"):
                raise ValueError("approval is no longer current")
    return run, artifacts


def _tests(project, run, artifacts):
    """Include IDs, status and hashes only. Ignore self-reported stage outputs."""
    from .local_runner import runner_results_for_quality

    results = {}
    for row in artifacts:
        if row["generation"] != "LOCAL_OPERATOR" or row["kind"] not in {REPORT, BINDING}:
            continue
        stage = row["stage_id"]
        data = row["content"]
        if row["kind"] == REPORT:
            evidence = {"kind": "quality", "status": data["status"], "profile": data["profile"]}
        else:
            evidence = {"kind": "runner", "request": data["request_id"], "result_digest": data["result_digest"]}
        results[(stage, row["kind"])] = {**evidence, "stage": stage, "id": row["id"], "hash": row["hash"]}
    for item in results.values():
        if item["kind"] == "runner":
            result = runner_results_for_quality(project, item["request"])
            if (result["result_digest"] != item["result_digest"] or result["workflow_run_id"] != run["id"]
                    or result["stage_id"] != item["stage"] or result["source_revision"] != run["source_revision"]):
                raise ValueError("runner evidence differs from the recorded workflow binding")
            item["status"] = result["status"]
    return list(results.values())


def _capture(project, identifier, *, changed_files, decisions, questions, next_action):
    if any(len(values) > 32 for values in (changed_files, decisions, questions)):
        raise ValueError("checkpoint accepts at most 32 entries per list")
    if any(not portable_path(path) or any(part.startswith(".") for part in path.split("/")) for path in changed_files):
        raise ValueError("changed files must be portable visible project paths")
    run, artifacts = _workflow(WorkflowStore(project), identifier)
    task, stages = run["task"], run["stages"]
    if run["files"] != _observed_files(project, task, run["permissions"]):
        raise ValueError("workflow files changed, reconcile the workflow first")
    for stage in run.get("stage_revisions", {}):
        _check_revision_files(project, run, stage)
    order = [item["id"] for item in run["plan"]["stages"]]
    pending = [key for key in order if stages[key]["state"] == "WAITING_APPROVAL"]
    open_stages = [key for key in order if stages[key]["state"] not in DONE]
    current = next((key for key in open_stages if stages[key]["state"] == run["state"]),
                   next(iter(open_stages), None))
    recommendation = ("Wait for the human decision on the pending workflow gate." if pending else
                      "Review the recorded workflow outcome." if not current else
                      f"Inspect the current stage {current} and confirm its prerequisites.")
    try:
        observation = _source(project, run)
    except UNAVAILABLE:
        observation = {"state": "UNKNOWN"}
    content = {
        "schema_version": 1, "type": "session_checkpoint", "project_id": run["project_id"],
        "task": clean_text(" ".join(task["objective"].split())), "run_id": run["id"],
        "workflow": run["plan"]["workflow"], "run_version": run["version"],
        "workflow_digest": digest([run, [(row["id"], row["hash"]) for row in artifacts]]),
        "mode": run["mode"], "state": run["state"], "stage": current,
        "completed_work": [key for key in order if stages[key]["state"] == "COMPLETED"],
        "decisions": _decisions(project, run, decisions),
        "questions": [clean_text(value, 500) for value in questions],
        "version": task["version"], "edition": task["edition"], "source_revision": run["source_revision"],
        "source": observation, "changed_files": _observed_files(project, {"relevant_files": changed_files}, {}),
        "test_evidence": _tests(project, run, artifacts), "pending_approvals": pending,
        "next_action": clean_text(next_action, 500) if next_action is not None else recommendation,
    }
    for key in ("workflow", "run_id", "mode", "state", "version", "edition"):
        clean_text(content[key], 150)
    for path in changed_files:
        clean_text(path, 350)
    if WorkflowStore(project).snapshot(run["id"]) != run:
        raise ValueError("workflow changed while preparing the checkpoint")
    return content


class CheckpointStore(WorkflowStore):
    """Private project-local journal. Saving does not mutate the workflow or memory."""

    def __init__(self, project):
        super().__init__(project)
        self.path = self.root / ".eoc" / "checkpoints.sqlite3"

    def _safe_files(self, *, create):
        protect(self.path.parent, directory=True, create=create)
        super()._safe_files(create=create)
        protect(self.path)

    def _check_database(self, connection, *, create):
        app = connection.execute("PRAGMA application_id").fetchone()[0]
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if create and (app, version) == (0, 0):
            if connection.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise ValueError("unrecognized checkpoint store")
            connection.execute("CREATE TABLE project (id TEXT PRIMARY KEY)")
            connection.execute("INSERT INTO project VALUES (?)", (self.project_id,))
            connection.execute("""CREATE TABLE checkpoints (
                seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL)""")
            connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
            connection.execute("PRAGMA user_version=1")
            return
        if (app, version) != (APPLICATION_ID, 1):
            raise ValueError("unsupported checkpoint schema")
        if connection.execute("SELECT id FROM project").fetchall() != [(self.project_id,)]:
            raise ValueError("checkpoint belongs to another project")

    def save(self, run_id=None, *, changed_files=(), decisions=(), questions=(), next_action=None):
        content = _capture(self.root, run_id, changed_files=changed_files, decisions=decisions,
                           questions=questions, next_action=next_action)
        row = {**content, "id": "cp-" + uuid4().hex, "created_at": utc_now()}
        checksum = digest(row)
        with self._connection(write=True, create=True) as db:
            db.execute("INSERT INTO checkpoints(id,payload,checksum) VALUES (?,?,?)",
                       (row["id"], json.dumps(row, ensure_ascii=False), checksum))
        return {**row, "digest": checksum}

    def load(self, identifier=None):
        if identifier is not None and not stable_id(identifier):
            raise ValueError("invalid checkpoint ID")
        with self._connection() as db:
            result = db.execute("SELECT id,payload,checksum FROM checkpoints WHERE ? IS NULL OR id=? "
                                "ORDER BY seq DESC LIMIT 1", (identifier, identifier)).fetchone()
        if result is None:
            raise ValueError("checkpoint unavailable")
        row = verified(result[1], result[2])
        if (row.get("id") != result[0] or row.get("project_id") != self.project_id
                or row.get("schema_version") != 1 or row.get("type") != "session_checkpoint"):
            raise ValueError("invalid checkpoint binding")
        return {**row, "digest": result[2]}

    def validate(self, identifier=None, *, resume=False):
        row = self.load(identifier)
        try:
            current = _capture(self.root, row["run_id"], changed_files=list(row["changed_files"]),
                               decisions=[item["id"] for item in row["decisions"]], questions=row["questions"],
                               next_action=row["next_action"])
        except UNAVAILABLE:
            return {"status": "BLOCKED", "freshness": "UNKNOWN", "id": row["id"],
                    "issues": ["Workflow, approval, source, file or decision evidence is stale or unavailable."]}
        changed = sorted(key for key in current if row.get(key) != current[key])
        if current["source"]["state"] not in {"CURRENT", "NOT_APPLICABLE"}:
            return {"status": "BLOCKED", "freshness": current["source"]["state"], "id": row["id"],
                    "issues": ["Source evidence is stale or unavailable."]}
        if changed:
            return {"status": "BLOCKED", "freshness": "STALE", "id": row["id"], "issues": changed}
        outcome = {"status": "PASS", "freshness": "CURRENT", "id": row["id"], "issues": []}
        if resume:
            outcome.update(context=row, session_loaded="UNKNOWN", workflow_modified=False)
        return outcome

    def forget(self, identifier, *, confirm=False):
        if not stable_id(identifier) or confirm is not True:
            raise ValueError("checkpoint removal requires an exact ID and explicit confirmation")
        with self._connection(write=True) as db:
            db.execute("PRAGMA secure_delete=ON")
            if db.execute("DELETE FROM checkpoints WHERE id=?", (identifier,)).rowcount != 1:
                raise ValueError("checkpoint unavailable")
        return {"status": "DELETED", "id": identifier}


def markdown(row):
    """Use an indented data block so user-provided text cannot create Markdown links."""
    lines = ["# EOC session checkpoint", "", "Historical data only. Revalidate before reuse.", ""]
    labels = ("id", "created_at", "task", "workflow", "run_id", "mode", "state", "stage", "completed_work",
              "decisions", "questions", "version", "edition", "source_revision", "source", "changed_files",
              "test_evidence", "pending_approvals", "next_action", "digest")
    for key in labels:
        lines.append(f"    {key} = {json.dumps(row[key], ensure_ascii=False, sort_keys=True)}")
    return "\n".join(lines)


def add_checkpoint_parser(groups):
    group = groups.add_parser("checkpoint", help="save and revalidate a workflow handoff")
    group.add_argument("--project", type=Path, default=Path.cwd())
    actions = group.add_subparsers(dest="action", required=True)
    for action in ("save", "show", "validate", "resume", "forget"):
        command = actions.add_parser(action)
        command.add_argument("--project", type=Path, default=argparse.SUPPRESS)
        command.add_argument("--format", choices=("text", "json", "markdown"), default="json")
        if action == "save":
            command.add_argument("--run", "--workflow-run", help="run ID, optional for a single workflow")
            for item in ("decision", "changed-file", "question"):
                command.add_argument("--" + item, action="append", default=[])
            command.add_argument("--next-action")
        elif action == "forget":
            command.add_argument("checkpoint_id")
            command.add_argument("--confirm", action="store_true")
        else:
            command.add_argument("checkpoint_id", nargs="?", help="defaults to the latest saved checkpoint")


def run_checkpoint_command(args):
    store = CheckpointStore(args.project)
    if args.action == "save":
        result = store.save(args.run, changed_files=args.changed_file, decisions=args.decision,
                            questions=args.question, next_action=args.next_action)
    elif args.action == "show":
        result = store.load(args.checkpoint_id)
    elif args.action == "forget":
        result = store.forget(args.checkpoint_id, confirm=args.confirm)
    else:
        result = store.validate(args.checkpoint_id, resume=args.action == "resume")
    if args.format == "json" or result.get("status") == "BLOCKED" or args.action in {"validate", "forget"}:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(markdown(result.get("context", result)))
    return 2 if result.get("status") == "BLOCKED" else 0
