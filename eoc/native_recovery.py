"""Admit an observed native child result once for its exact Phase 6 manual package."""

import json
from datetime import UTC, datetime

from .native_validation import (
    AGENT_PATH,
    ROLE,
    coordinator_evidence,
    inspect_recovery_child,
    sha256,
)
from .workflow_adapters import HASH
from .workflow_engine import (
    TERMINAL,
    _catalog_stages,
    _check_revision_files,
    _consume_manual_result,
    _identity,
    _prior,
    _refresh_files,
    _refresh_source,
)
from .workflow_store import digest, redact, utc_now, verify_artifact

ATTEMPT = "native-dispatch"
COORDINATOR = "native-coordinator-observation"
RECEIPT = "native-recovery-receipt"
MAX_PROMPT_BYTES = 96 * 1024


class _AdmissionRejected(ValueError):
    """Let the ledger roll back before recording a rejected import attempt."""


def _timestamp(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError("native host timestamp lacks a timezone")
    return stamp.astimezone(UTC)


def _current_package(run, tx, stage_id, artifacts):
    spec = _catalog_stages(run["plan"]).get(stage_id)
    stage = run["stages"].get(stage_id)
    if (not spec or not stage or run["mode"] != "MANUAL" or not ROLE.fullmatch(spec.get("agent") or "")
            or run["state"] in TERMINAL | {"PAUSED"} or stage["state"] != "WAITING_INPUT"):
        raise ValueError("native recovery requires a pending manual agent package")
    package = next((row for row in artifacts if row["id"] == stage["latest_artifact"]), None)
    identity = _identity(run, spec, _prior(run, tx, spec))
    if (not verify_artifact(package, project_id=run["project_id"], run_id=run["id"], stage_id=stage_id)
            or package["content"].get("outputs", {}).get("manual_package", {}).get("identity") != identity):
        raise ValueError("the pending native package is missing, corrupt, or stale")
    return package, identity, spec


def _decision(run, tx, stage_id, status, reason, **details):
    tx.event("native_recovery_decision", stage=stage_id if stage_id in run["stages"] else None,
             reason=reason, details={"status": status, **details})
    return {"status": status, "reason": reason, **details}


def reserve_native_attempt(store, run_id, stage_id, prompt, agent_path, *, actor="operator"):
    """Return bound stdin to one caller and retain only its digest in the ledger."""
    if (not isinstance(prompt, bytes) or not 1 <= len(prompt) <= MAX_PROMPT_BYTES
            or not isinstance(agent_path, str) or not AGENT_PATH.fullmatch(agent_path)):
        raise ValueError("invalid native prompt or direct agent path")
    _refresh_files(store, run_id, actor)
    _refresh_source(store, run_id, actor)

    def reserve(run, tx):
        artifacts = tx.artifacts(stage_id)
        package, identity, spec = _current_package(run, tx, stage_id, artifacts)
        _check_revision_files(store.root, run, stage_id)
        operation = {**identity, "package_id": package["id"], "package_sha256": package["hash"],
                     "role": spec["agent"], "agent_path": agent_path}
        envelope = b"EOC native invocation identity (local operator metadata): "
        bound_prompt = envelope + json.dumps(operation, sort_keys=True, separators=(",", ":")).encode() + b"\n\n" + prompt
        if len(bound_prompt) > MAX_PROMPT_BYTES:
            raise ValueError("bound native input exceeds the size limit")
        content = {**operation, "prompt_sha256": sha256(bound_prompt), "required_outputs": spec["required_outputs"]}
        previous = next((row for row in artifacts if row["kind"] == ATTEMPT
                         and row["content"]["package_id"] == package["id"]), None)
        if previous:
            status = "ALREADY_RESERVED" if previous["content"] == content else "CONFLICTING_RESERVATION"
            return _decision(run, tx, stage_id, status, "This package already has a recorded native dispatch",
                             attempt_id=previous["id"])
        attempt = tx.artifact(stage_id, ATTEMPT, content, revision=run["source_revision"], generation="LOCAL_OPERATOR")
        tx.event("native_dispatch_reserved", stage=stage_id, evidence=[package["id"], attempt["id"]],
                 details={"prompt_sha256": content["prompt_sha256"]})
        return {"status": "RESERVED", "attempt_id": attempt["id"], "prompt_sha256": content["prompt_sha256"],
                "prompt": bound_prompt}

    return store.transact(run_id, reserve, actor=actor, reason="Reserve one native invocation for the current package")


def _record_for(artifacts, kind, attempt_id):
    if kind == ATTEMPT:
        return next((row for row in artifacts if row["kind"] == kind and row["id"] == attempt_id), None)
    return next((row for row in artifacts if row["kind"] == kind and row["content"]["attempt_id"] == attempt_id), None)


def native_coordinator_thread(store, run_id, stage_id, attempt_id):
    """Return only the recorded parent identity used for scoped host index lookup."""
    observed = _record_for(store.artifacts(run_id, stage_id), COORDINATOR, attempt_id)
    return observed["content"]["coordinator"]["thread_id"] if observed else None


def record_native_observation(store, run_id, stage_id, attempt_id, coordinator_events, *, prompt_sha256,
                              exit_code, workspace_unchanged, ended_at=None, actor="operator"):
    """Record the coordinator observation for the exact reserved stdin and attempt."""
    coordinator = coordinator_evidence(coordinator_events)
    ended = _timestamp(ended_at or utc_now()).isoformat()
    if (not isinstance(prompt_sha256, str) or not HASH.fullmatch(prompt_sha256)
            or type(exit_code) is not int or type(workspace_unchanged) is not bool):
        raise ValueError("invalid native process observation")

    def record(run, tx):
        artifacts = tx.artifacts(stage_id)
        attempt = _record_for(artifacts, ATTEMPT, attempt_id)
        if not attempt or attempt["content"]["prompt_sha256"] != prompt_sha256:
            return _decision(run, tx, stage_id, "MISMATCHED_OPERATION", "Observed stdin does not match the reservation")
        if _timestamp(ended) < _timestamp(attempt["timestamp"]):
            return _decision(run, tx, stage_id, "MISMATCHED_OPERATION", "Coordinator ended before this dispatch")
        content = {"attempt_id": attempt_id, "prompt_sha256": prompt_sha256, "coordinator": coordinator,
                   "exit_code": exit_code, "workspace_unchanged": workspace_unchanged, "ended_at_utc": ended}
        previous = _record_for(artifacts, COORDINATOR, attempt_id)
        if previous:
            status = "ALREADY_OBSERVED" if previous["content"] == content else "CONFLICTING_OBSERVATION"
            return _decision(run, tx, stage_id, status, "Coordinator observation is already bound", attempt_id=attempt_id)
        parent = coordinator["thread_id"]
        if parent and any(row["kind"] == COORDINATOR and row["content"]["coordinator"]["thread_id"] == parent
                          for row in tx.artifacts()):
            return _decision(run, tx, stage_id, "MISMATCHED_OPERATION", "Coordinator belongs to an existing attempt")
        observed = tx.artifact(stage_id, COORDINATOR, content, generation="LOCAL_OPERATOR", evidence=[attempt_id])
        tx.event("native_coordinator_observed", stage=stage_id, evidence=[attempt_id, observed["id"]],
                 details={"exit_code": exit_code, "workspace_unchanged": workspace_unchanged})
        return {"status": "OBSERVED"}

    return store.transact(run_id, record, actor=actor, reason="Persist native coordinator observation")


def _inspect_children(workspace, operation, parent, traces):
    selected = None
    for events in traces:
        proof, outputs = inspect_recovery_child(events, workspace=workspace, parent=parent,
                                                role=operation["role"], agent_path=operation["agent_path"],
                                                fields=operation["required_outputs"])
        if proof["status"] == "UNRELATED":
            return {"status": "UNVERIFIED"}, None
        if selected:
            return {"status": "AMBIGUOUS"}, None
        selected = proof, outputs
    return selected or ({"status": "UNVERIFIED"}, None)


def recover_native_result(store, run_id, stage_id, attempt_id, child_traces, *, actor="operator"):
    """Reconcile trusted local host traces through the same atomic manual import gates."""
    _refresh_files(store, run_id, actor)
    _refresh_source(store, run_id, actor)
    artifacts = store.artifacts(run_id, stage_id)
    attempt = _record_for(artifacts, ATTEMPT, attempt_id)
    observed = _record_for(artifacts, COORDINATOR, attempt_id)
    coordinator = observed["content"] if observed else {}
    parent = coordinator.get("coordinator", {}).get("thread_id")
    if parent and attempt and coordinator.get("workspace_unchanged"):
        try:
            proof, outputs = _inspect_children(store.root, attempt["content"], parent, child_traces)
        except (OSError, TypeError, ValueError):
            proof, outputs = {"status": "UNVERIFIED"}, None
    else:
        proof, outputs = {"status": "UNVERIFIED"}, None

    def recover(run, tx):
        def decide(status, reason, **details):
            return _decision(run, tx, stage_id, status, reason, attempt_id=attempt_id, **details)

        if not attempt:
            return decide("MISMATCHED_OPERATION", "Native reservation was not found for this workflow and stage")
        artifacts = tx.artifacts(stage_id)
        receipt = _record_for(artifacts, RECEIPT, attempt_id)
        if receipt and run["stages"][stage_id]["latest_artifact"] == receipt["content"]["result_artifact_id"]:
            return decide("DUPLICATE", "A verified result already satisfied this attempt",
                          artifact_id=receipt["content"]["result_artifact_id"])
        try:
            package, identity, _ = _current_package(run, tx, stage_id, artifacts)
            _check_revision_files(store.root, run, stage_id)
        except ValueError:
            return decide("STALE", "The reserved package is no longer pending")
        operation = attempt["content"]
        if (package["id"] != operation["package_id"] or package["hash"] != operation["package_sha256"]
                or any(operation.get(key) != value for key, value in identity.items())):
            return decide("STALE", "The current package identity differs from the reserved native operation")
        if not parent or not coordinator.get("workspace_unchanged") or coordinator.get("exit_code") not in {0, 124}:
            return decide("UNVERIFIED", "Coordinator identity, allowed exit, or workspace integrity is unverified")
        if coordinator["exit_code"] == 0 and not coordinator["coordinator"]["hosted_turn_completed"]:
            return decide("UNVERIFIED", "Coordinator success has no terminal host observation")
        if proof["status"] in {"AMBIGUOUS", "AWAITING_CHILD"}:
            return decide(proof["status"], "A single completed native child cannot yet be established")
        if outputs is None or redact(outputs) != outputs:
            return decide("UNVERIFIED", "Child evidence or portable output could not be verified")
        try:
            started = _timestamp(proof["timestamp_utc"])
            completed = _timestamp(proof["completed_at_utc"])
            if started < _timestamp(attempt["timestamp"]) or completed < started:
                raise ValueError("invalid child timing for this attempt")
        except (KeyError, TypeError, ValueError):
            return decide("UNVERIFIED", "Child timestamp does not match the reserved operation")
        late = completed > _timestamp(coordinator["ended_at_utc"])
        try:
            artifact = _consume_manual_result(run, tx, stage_id, {
                **identity, "schema_version": 1, "outputs": outputs,
                "evidence": [{"reference": f"evidence/{stage_id}-{proof['raw_output_sha256']}.json",
                              "description": "Verified native child output retained by hash in the workflow ledger."}],
            })
        except ValueError as error:
            raise _AdmissionRejected from error
        if artifact["kind"] == "workflow-quality-report":
            return decide("QUALITY_BLOCKED", "Required quality evidence prevents admission",
                          quality_report_id=artifact["id"])
        receipt = tx.artifact(stage_id, RECEIPT, {
            "attempt_id": attempt_id, "result_artifact_id": artifact["id"], "result_artifact_sha256": artifact["hash"],
            "native_output_sha256": digest(outputs), "proof": proof, "late_completion": late,
        }, revision=run["source_revision"], generation="LOCAL_OPERATOR", evidence=[attempt_id, observed["id"], artifact["id"]])
        return decide("ADMITTED", "Verified native child was admitted by the existing workflow result checks",
                      artifact_id=artifact["id"], receipt_id=receipt["id"], late_completion=late)

    try:
        allow_rework = bool(store.snapshot(run_id)["permissions"].get("quality", {}).get("rework_target"))
        return store.transact(run_id, recover, actor=actor, reason="Reconcile native child without replaying execution",
                              allow_amend=allow_rework)
    except _AdmissionRejected:
        return store.transact(run_id, lambda run, tx: _decision(
            run, tx, stage_id, "UNVERIFIED", "Current workflow admission checks rejected the native result",
            attempt_id=attempt_id,
        ), actor=actor, reason="Audit the rejected native result")
