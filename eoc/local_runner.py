"""Operator-owned local execution ledger with one-shot, workflow-bound requests."""

import json
import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

from . import runner_runtime
from .distribution import resource_root
from .input_validation import require_shape
from .runner_contract import (
    CONTRACT,
    PINNED_COMMUNITY_REVISION,
    PROFILES,
    RUNTIME_OPERATIONS,
    SCHEMA_VERSION,
    date,
    find_module,
    hash_value,
    inventory,
    request_id,
    validate_request,
    validate_result,
)
from .workflow_catalog import load_workflow_catalog
from .workflow_engine import (
    _binding,
    _capability_decisions,
    _catalog_stages,
    _check_revision_files,
    _gate_requirements,
    _identity,
    _observed_files,
    _prior,
)
from .workflow_store import (
    WorkflowStore,
    WorkflowTransaction,
    approval_status,
    digest,
    utc_now,
    verify_artifact,
)

RUNNER_ID = "local-docker-v1"
REQUEST_BINDING = ("request_id", "request_digest", "project_id", "workflow_run_id", "stage_id", "module",
                   "module_sha256", "source_revision", "test_profile", "operation", "expected_output")
PROFILE_OPERATIONS = {
    "fast": {"environment_preflight", "validate_module"},
    "standard": {"environment_preflight", "validate_module", "clean_install", "run_module_tests"},
    "strict": set(CONTRACT),
}
APPLICATION_ID = 0x454F4352
REQUEST_ARTIFACT = "phase-seven-native-qa-runner-request"
PROPOSAL_ARTIFACT = "phase-seven-native-qa-proposal"


def _private_directory(path, *, create=True):
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("local runner state must be owned by the operator and private")


def _private_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o077:
        raise ValueError("unsafe private local runner state file")


def _format(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _source_paths(source_root, source_git):
    paths = []
    for candidate in (source_root, source_git):
        require_shape(isinstance(candidate, (str, os.PathLike)),
                      "runtime authorization requires a pinned local source tree and Git checkout")
        path = Path(candidate).resolve(strict=True)
        if not path.is_dir() or any(char in str(path) for char in "\n\r,:"):
            raise ValueError("invalid local source selection")
        info = path.stat()
        paths.append({"path": str(path), "device": info.st_dev, "inode": info.st_ino})
    return paths


class Runner:
    def __init__(self, root, project, *, state_directory=None):
        self.root = Path(root).resolve(strict=True)
        self.workflow = WorkflowStore(project)
        self.project = self.workflow.root
        configured = (Path(state_directory) if state_directory is not None
                      else Path.home() / ".local" / "state" / "eoc" / "runner-v1")
        if configured.is_symlink() or configured.resolve().is_relative_to(self.project):
            raise ValueError("operator runner state must be outside the addon project")
        self.base = configured.resolve()
        self.directory = self.base / self.workflow.project_id
        self.ledger = self.directory / "runner.sqlite3"

    def _initialize_state(self):
        self.base.parent.mkdir(parents=True, exist_ok=True)
        _private_directory(self.base)
        _private_directory(self.directory)

    @contextmanager
    def _locked(self, *, create=False, exclusive=False):
        if os.name != "posix":
            raise ValueError("Local runner operations require the POSIX operator lock. Use a POSIX runner.")
        import fcntl

        if create:
            self._initialize_state()
        elif not self.directory.is_dir():
            raise ValueError("no runner state exists for the selected project")
        _private_directory(self.base, create=False)
        _private_directory(self.directory, create=False)
        lock = self.directory / "operator.lock"
        flags = os.O_RDWR | os.O_CREAT if exclusive else os.O_RDONLY
        descriptor = os.open(lock, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            _private_file(lock)
            kind = fcntl.LOCK_EX | fcntl.LOCK_NB if exclusive else fcntl.LOCK_SH | fcntl.LOCK_NB
            try:
                fcntl.flock(descriptor, kind)
            except BlockingIOError as error:
                raise ValueError("the operator runner is busy for this project") from error
            yield
        finally:
            os.close(descriptor)

    @contextmanager
    def _connect(self, *, create=False, read_only=False):
        if create:
            descriptor = os.open(self.ledger, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
            os.close(descriptor)
        _private_file(self.ledger)
        journal = self.ledger.with_name(self.ledger.name + "-journal")
        if journal.exists() or journal.is_symlink():
            _private_file(journal)
        mode = "?mode=ro" if read_only else "?mode=rw"
        with closing(sqlite3.connect(self.ledger.as_uri() + mode, uri=True, timeout=2)) as connection, connection:
            connection.execute("PRAGMA trusted_schema = OFF")
            application = connection.execute("PRAGMA application_id").fetchone()[0]
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if create and (application, version) == (0, 0):
                if connection.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                    raise ValueError("existing ledger does not belong to the EOC runner")
                connection.execute("BEGIN IMMEDIATE")
                connection.execute("""CREATE TABLE requests (
                    id TEXT PRIMARY KEY, request TEXT NOT NULL, state TEXT NOT NULL, authorization TEXT,
                    result TEXT, cleanup TEXT, updated_at TEXT NOT NULL
                )""")
                connection.execute("""CREATE TABLE events (
                    seq INTEGER PRIMARY KEY, request_id TEXT NOT NULL, event TEXT NOT NULL, recorded_at TEXT NOT NULL
                )""")
                connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif (application, version) != (APPLICATION_ID, SCHEMA_VERSION):
                raise ValueError("unsupported local runner ledger")
            yield connection

    @staticmethod
    def _change(connection, identifier, state, *, authorization=None, result=None, cleanup=None):
        stamp = utc_now()
        connection.execute("""UPDATE requests SET state=?, authorization=COALESCE(?, authorization),
                             result=COALESCE(?, result), cleanup=COALESCE(?, cleanup), updated_at=? WHERE id=?""",
                           (state, _format(authorization) if authorization else None, _format(result) if result else None,
                            _format(cleanup) if cleanup else None, stamp, identifier))
        connection.execute("INSERT INTO events(request_id, event, recorded_at) VALUES (?,?,?)", (identifier, state, stamp))

    @staticmethod
    def _read(connection, identifier):
        if not request_id(identifier):
            raise ValueError("invalid local runner request ID")
        row = connection.execute("SELECT request,state,authorization,result,cleanup,updated_at FROM requests WHERE id=?",
                                 (identifier,)).fetchone()
        if not row:
            raise ValueError("request does not belong to the selected project and runner")
        request, state, authorization, result, cleanup, updated = row
        return (validate_request(json.loads(request)), state, json.loads(authorization or "null"),
                json.loads(result or "null"), json.loads(cleanup or "null"), updated)

    def _binding(self, run_id, stage_id, *, completed=False, request=None, linked=False):
        def verify(run, tx):
            if (run["state"] in {"CANCELLED", "FAILED", "REJECTED", "BLOCKED", "CHANGES_REQUESTED"}
                    or run["mode"] not in {"MANUAL", "SUPERVISED"} or run["permissions"].get("scope") != "disposable"
                    or run["source_revision"] != PINNED_COMMUNITY_REVISION):
                raise ValueError("runner requires an active disposable scoped workflow at the supported source pin")
            target = run["task"]
            catalog = load_workflow_catalog(self.root, project=self.project,
                                            extension_config=run["task"].get("workflow_config"),
                                            agent_config=run["task"].get("agent_config"),
                                            skill_config=run["task"].get("skill_config"))
            stage = _catalog_stages(run["plan"]).get(stage_id)
            eligible_states = {"WAITING_INPUT", "COMPLETED"} if completed else {"WAITING_INPUT"}
            if (target.get("version") != "20.0" or target.get("edition") != "community" or stage is None
                    or stage.get("agent") != "odoo-qa-engineer" or run["stages"][stage_id]["state"] not in eligible_states
                    or catalog.agents.agent("odoo-qa-engineer").metadata["fingerprint"] != stage.get("role_fingerprint")
                    or _capability_decisions(catalog, self.workflow, run, stage)["test_execution"]["effective"] != "ALLOWED"):
                raise ValueError("expected an eligible QA stage with explicitly authorized disposable test execution")
            if _observed_files(self.project, run["task"], run["permissions"]) != run["files"]:
                raise ValueError("workflow files changed since the scoped review")
            _check_revision_files(self.project, run, stage_id)
            gate_ids = [gate["stage"] for gate in _gate_requirements(run, stage_id)]
            if not gate_ids:
                raise ValueError("runner requires an upstream human approval gate")
            records = []
            for gate in gate_ids:
                spec = _catalog_stages(run["plan"])[gate]
                binding = _binding(run, tx, spec)
                decisions = tx.approvals(gate)
                if (run["stages"][gate]["state"] != "APPROVED" or approval_status(decisions, binding) != "APPROVED"):
                    raise ValueError("required workflow approval is missing, expired, revoked or stale")
                records.append(decisions[-1])
            identity = _identity(run, stage, _prior(run, tx, stage))
            if request and request.get("proposal_artifact_id"):
                self._proposal(run, tx, request, identity, linked=linked)
            return {
                "authorization_ref": records[-1]["id"],
                "approval_digest": digest([record["record_digest"] for record in records]),
                "stage_input_hash": identity["input_hash"],
            }

        with self.workflow._connection() as connection:
            run = self.workflow._snapshot(connection, run_id)
            return verify(run, WorkflowTransaction(connection, run, "local-runner"))

    @staticmethod
    def _proposal(run, tx, request, identity, *, linked):
        stage_id = request["stage_id"]
        artifacts = tx.artifacts(stage_id)
        record = next((row for row in artifacts if row["id"] == request["proposal_artifact_id"]), {})
        content = record.get("content", {})
        proof = content.get("proof", {})
        lines = content.get("proposal", {}).get("verification", [])
        valid = verify_artifact(record, project_id=run["project_id"], run_id=run["id"], stage_id=stage_id)
        if (not valid or record.get("kind") != PROPOSAL_ARTIFACT or record.get("generation") != "LOCAL_OPERATOR"
                or record.get("hash") != request["proposal_artifact_digest"]
                or record.get("source_revision") != request["source_revision"]
                or content.get("status") != "REQUEST_RECOMMENDED" or content.get("module_sha256") != request["module_sha256"]
                or (run["stages"][stage_id]["state"] == "WAITING_INPUT"
                    and content.get("package_id") != run["stages"][stage_id]["latest_artifact"])
                or proof.get("status") != "EXECUTED" or proof.get("artifact_status") != "VALID"
                or proof.get("role") != "odoo-qa-engineer" or proof.get("stage_identity") != identity
                or not isinstance(lines, list)
                or not all(line in lines for line in ("QA_REQUEST", f"OPERATION {request['operation']}",
                                                       f"MODULE_SHA256 {request['module_sha256']}",
                                                       f"SOURCE_REVISION {request['source_revision']}"))):
            raise ValueError("native QA proposal does not match the current reviewed request and workflow stage")
        if linked and not any(row["kind"] == REQUEST_ARTIFACT and row["content"] == request and verify_artifact(
            row, project_id=run["project_id"], run_id=run["id"], stage_id=stage_id
        ) for row in artifacts):
            raise ValueError("native QA proposal is missing its verified workflow request link")

    def _scope(self, request, *, completed=False, linked=True):
        parts = self._binding(request["workflow_run_id"], request["stage_id"], completed=completed,
                              request=request, linked=linked)
        if request["project_id"] != self.workflow.project_id or any(request[key] != value for key, value in parts.items()):
            raise ValueError("runner request has stale workflow evidence")
        addon = find_module(self.project, request["module"])
        if inventory(addon)["sha256"] != request["module_sha256"]:
            raise ValueError("candidate addon bytes changed since the request")
        return addon

    def request(self, *, module, profile, run_id, stage_id, operation=None, ttl=1800, proposal_artifact=None):
        if not isinstance(profile, str) or profile not in PROFILES:
            raise ValueError("unknown runner test profile")
        operation = operation or PROFILES[profile]
        if not isinstance(operation, str) or operation not in PROFILE_OPERATIONS[profile]:
            raise ValueError("operation is not permitted for the selected test profile")
        if type(ttl) is not int or not 1 <= ttl <= 3600:
            raise ValueError("runner request lifetime must be 1 to 3600 seconds")
        stamp = utc_now()
        request = {
            "schema_version": SCHEMA_VERSION, "request_id": f"runner-{uuid4().hex}", "project_id": self.workflow.project_id,
            "workflow_run_id": run_id, "stage_id": stage_id, "operation": operation, "module": module,
            "module_sha256": inventory(find_module(self.project, module))["sha256"], "test_profile": profile,
            "source_revision": PINNED_COMMUNITY_REVISION, "target_version": "20.0", "edition": "community",
            "expected_output": CONTRACT[operation], "created_at": stamp,
            "expires_at": (date(stamp) + timedelta(seconds=ttl)).isoformat(),
            **self._binding(run_id, stage_id),
        }
        if proposal_artifact is not None:
            artifact = next((row for row in self.workflow.artifacts(run_id, stage_id)
                             if row["id"] == proposal_artifact), None)
            if artifact is None:
                raise ValueError("native QA proposal artifact does not belong to this workflow stage")
            request.update(proposal_artifact_id=artifact["id"], proposal_artifact_digest=artifact["hash"])
        request["request_digest"] = digest(request)
        return self.register(request)

    def register(self, request):
        """Accept reviewed structured request data without attributing authority to it."""
        validate_request(request)
        self._current(request)
        self._scope(request, linked=False)
        identifier = request["request_id"]
        with self._locked(create=True, exclusive=True), self._connect(create=True) as connection:
            cursor = connection.execute("INSERT OR IGNORE INTO requests(id, request, state, updated_at) VALUES (?,?,?,?)",
                                        (identifier, _format(request), "REQUESTED", utc_now()))
            recorded = self._read(connection, identifier)
            if recorded[0] != request:
                raise ValueError("conflicting request ID reuse")
            if cursor.rowcount:
                self._change(connection, identifier, "REQUESTED")
        if request.get("proposal_artifact_id"):
            self._record_proposal_request(request)
        return request

    def _record_proposal_request(self, request):
        stage_id = request["stage_id"]

        def record(run, tx):
            stage = _catalog_stages(run["plan"])[stage_id]
            if run["stages"][stage_id]["state"] != "WAITING_INPUT":
                raise ValueError("native QA stage moved before the request could be recorded")
            identity = _identity(run, stage, _prior(run, tx, stage))
            self._proposal(run, tx, request, identity, linked=False)
            if not any(row["kind"] == REQUEST_ARTIFACT and row["content"] == request for row in tx.artifacts(stage_id)):
                tx.artifact(stage_id, REQUEST_ARTIFACT, request, revision=run["source_revision"], generation="DETERMINISTIC")

        self.workflow.transact(request["workflow_run_id"], record, actor="local-runner",
                               reason="Bind the structured request to the recorded native QA proposal")

    @staticmethod
    def _current(request):
        now = date(utc_now())
        if not date(request["created_at"]) <= now < date(request["expires_at"]):
            raise ValueError("runner request has expired or was issued in the future")
        if request["operation"] not in PROFILE_OPERATIONS[request["test_profile"]]:
            raise ValueError("profile does not authorize this runner operation")

    def authorize(self, identifier, *, expected_digest, source_root=None, source_git=None):
        """Record one explicit local authorization for the reviewed addon and exact request."""
        with self._locked(exclusive=True), self._connect() as connection:
            request, state, _, _, _, _ = self._read(connection, identifier)
            if (state != "REQUESTED" or not hash_value(expected_digest)
                    or expected_digest != request["module_sha256"]):
                raise ValueError("authorization must name a fresh request and its exact reviewed addon SHA-256")
            self._current(request)
            self._scope(request)
            needs_source = request["operation"] in RUNTIME_OPERATIONS
            if not needs_source and (source_root is not None or source_git is not None):
                raise ValueError("source paths are used only for approved native Odoo operations")
            authorization = {
                "request_digest": request["request_digest"], "module_sha256": expected_digest,
                "granted_at": utc_now(), "runner": RUNNER_ID, "operator_uid": os.getuid(), "namespace": uuid4().hex,
                "source": _source_paths(source_root, source_git) if needs_source else [],
            }
            authorization["digest"] = digest(authorization)
            self._change(connection, identifier, "AUTHORIZED", authorization=authorization)
        return {key: value for key, value in authorization.items() if key != "source"}

    @staticmethod
    def _verify_authorization(request, authorization, *, execution=False):
        if (not isinstance(authorization, dict) or authorization.get("runner") != RUNNER_ID
                or authorization.get("operator_uid") != os.getuid()
                or authorization.get("request_digest") != request["request_digest"]
                or authorization.get("module_sha256") != request["module_sha256"]
                or authorization.get("digest") != digest({key: value for key, value in authorization.items() if key != "digest"})
                or not date(request["created_at"]) <= date(authorization["granted_at"]) < date(request["expires_at"])):
            raise ValueError("required local execution authorization is missing or invalid")
        if execution and authorization["source"]:
            paths = _source_paths(*(entry["path"] for entry in authorization["source"]))
            if paths != authorization["source"]:
                raise ValueError("locally authorized source selection changed")

    def execute(self, identifier):
        with self._locked(exclusive=True):
            with self._connect() as connection:
                request, state, authorization, _, _, _ = self._read(connection, identifier)
                if state != "AUTHORIZED":
                    raise ValueError("execution requires unused local authorization")
                self._current(request)
                self._verify_authorization(request, authorization, execution=True)
                addon = self._scope(request)
                execution_dir = self.directory / identifier
                _private_directory(execution_dir)
                started = utc_now()
                self._change(connection, identifier, "RUNNING")
            try:
                sealed = execution_dir / "addons" / request["module"]
                snapshot = inventory(addon, copy_to=sealed)
                if snapshot["sha256"] != request["module_sha256"]:
                    raise ValueError("addon changed while creating the reviewed snapshot")
                for folder, _, entries in os.walk(sealed):
                    Path(folder).chmod(0o755)
                    for name in entries:
                        (Path(folder) / name).chmod(0o644)
                def confirm():
                    self._current(request)
                    self._verify_authorization(request, authorization, execution=True)
                    self._scope(request)

                outcome = runner_runtime.execute(self.root, execution_dir, request, authorization, confirm=confirm)
                self._scope(request)
            except KeyboardInterrupt:
                with self._connect() as connection:
                    self._change(connection, identifier, "INTERRUPTED")
                raise
            except (OSError, ValueError, runner_runtime.RuntimeBlocked):
                outcome = runner_runtime.outcome("BLOCKED", "Authorization, working tree, or environment changed")
            result = {
                "schema_version": SCHEMA_VERSION, "execution": "TRUSTED_LOCAL_RUNNER",
                **{key: request[key] for key in REQUEST_BINDING}, **outcome,
                "authorization_digest": authorization["digest"], "started_at": started, "ended_at": utc_now(),
                "content_fingerprint": request["module_sha256"],
            }
            result["result_digest"] = digest(result)
            validate_result(request, result)
            with self._connect() as connection:
                self._change(connection, identifier, result["status"], result=result,
                             cleanup=result["evidence"].get("cleanup"))
        # Release the runner lock before asking the learner to recheck the ledger.
        from .memory_learning import auto_collect

        auto_collect(self.project, "runner", identifier)
        return result

    def results(self, identifier):
        with self._locked(), self._connect(read_only=True) as connection:
            request, state, authorization, result, _, _ = self._read(connection, identifier)
            if result is None or state != result.get("status"):
                raise ValueError("no trusted completed result for this request")
            self._verify_authorization(request, authorization)
            if result.get("authorization_digest") != authorization["digest"]:
                raise ValueError("result authorization binding mismatch")
            self._scope(request, completed=True)
            return validate_result(request, result)

    def status(self, identifier):
        with self._locked(), self._connect(read_only=True) as connection:
            request, state, authorization, result, cleanup, updated = self._read(connection, identifier)
            history = connection.execute("SELECT event, recorded_at FROM events WHERE request_id=? ORDER BY seq",
                                         (identifier,)).fetchall()
            return {
                "request": request, "state": state, "has_local_authorization": authorization is not None,
                "result_digest": result["result_digest"] if result else None, "cleanup": cleanup, "updated_at": updated,
                "events": [{"event": name, "recorded_at": stamp} for name, stamp in history],
            }

    def cleanup(self, identifier):
        """Recover an interrupted request or reconcile only its runner-owned resources."""
        with self._locked(exclusive=True):
            with self._connect() as connection:
                request, state, authorization, _, _, _ = self._read(connection, identifier)
                self._verify_authorization(request, authorization)
                if state in {"REQUESTED", "AUTHORIZED"}:
                    raise ValueError("an unexecuted request owns no runtime resources")
                if state == "RUNNING":
                    state = "INTERRUPTED"
                    self._change(connection, identifier, state)
            if request["operation"] not in RUNTIME_OPERATIONS:
                runner_runtime.discard_snapshot(self.directory / identifier)
                return {"status": "PASS", "resources_remaining": 0, "reason": "No runtime resources were allocated"}
            evidence = runner_runtime.cleanup(self.directory / identifier, request, authorization)
            with self._connect() as connection:
                self._change(connection, identifier, state, cleanup=evidence)
            return evidence


def runner_results_for_quality(project, request_id, *, root=None):
    """Review results through the local authority boundary before computing quality gates."""
    return Runner(root or resource_root(), project).results(request_id)
