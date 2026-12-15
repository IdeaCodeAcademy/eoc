"""Bound review-driven rework of a manually supervised native workflow stage."""

from .task_status import portable_text
from .workflow_adapters import CONTEXT_TASK_ALIASES, HASH
from .workflow_engine import (
    _binding,
    _catalog_stages,
    _check_revision_files,
    _descendants,
    _invalidate,
)
from .workflow_store import approval_status, verify_artifact

FINDINGS = "native-rework-findings"
REVIEWERS = frozenset({"odoo-code-reviewer", "odoo-qa-engineer"})


def reopen_uninvoked_package(store, run_id, stage, *, failure_sha256, actor="operator"):
    """Recover a corrected task alias before the first hosted invocation."""
    if not portable_text(actor) or actor.startswith(("odoo-", "agent:")):
        raise ValueError("a local operator must reconcile the manual package")

    def reopen(run, tx):
        spec = _catalog_stages(run["plan"]).get(stage)
        record = run["stages"].get(stage, {})
        rows = tx.artifacts(stage)
        failure = next((row for row in rows if row["id"] == record.get("latest_artifact")), None)
        if (run["mode"] != "MANUAL" or run["state"] != "FAILED" or not spec or spec["type"] != "agent"
                or spec.get("task") not in CONTEXT_TASK_ALIASES or record.get("state") != "FAILED"
                or record.get("error_code") != "INVALID_OPERATION_INPUT"
                or not verify_artifact(failure, project_id=run["project_id"], run_id=run_id, stage_id=stage)
                or failure["hash"] != failure_sha256 or failure["generation"] != "NOT_RUN"
                or failure["content"].get("actual_invocation") != "NOT RUN"
                or any(row["kind"] in {"native-dispatch", "manual-package-reconciliation"} for row in rows)):
            raise ValueError("no eligible uninvoked alias package failure for this stage")
        tx.artifact(stage, "manual-package-reconciliation", {
            "original_task": spec["task"], "context_task": CONTEXT_TASK_ALIASES[spec["task"]],
            "failed_package_hash": failure_sha256,
        }, revision=run["source_revision"], generation="LOCAL_OPERATOR", evidence=[failure["id"]])
        record.update(state="READY", error_code=None, latest_artifact=None)
        run["state"] = "READY"
        tx.event("manual_package_reconciled", stage=stage, evidence=[failure["id"]],
                 reason="Recovered one local task-alias failure before hosted invocation")

    store.transact(run_id, reopen, actor=actor, reason="Reconcile the uninvoked manual stage package", allow_amend=True)
    return store.snapshot(run_id)


def queue_qa_evidence_review(store, run_id, stage, *, request_id, runtime_sha256, module_sha256, actor="operator"):
    """Bind an observed local runtime report to the next QA evidence review."""
    if (not portable_text(actor) or actor.startswith(("odoo-", "agent:"))
            or not all(isinstance(value, str) and HASH.fullmatch(value) for value in (runtime_sha256, module_sha256))):
        raise ValueError("the operator must supply exact runtime and module digests")

    def attach(run, tx):
        spec = _catalog_stages(run["plan"]).get(stage)
        record = run["stages"].get(stage, {})
        request = next((row for row in tx.artifacts(stage) if row["id"] == request_id), None)
        if (run["mode"] != "MANUAL" or run["state"] != "WAITING_INPUT" or not spec
                or spec.get("agent") != "odoo-qa-engineer" or record.get("state") != "WAITING_INPUT"
                or stage in run.get("stage_evidence_inputs", {})
                or not verify_artifact(request, project_id=run["project_id"], run_id=run_id, stage_id=stage)
                or request["kind"] not in {"native-qa-execution-request", "operator-qa-execution-request"}
                or request["content"].get("package_id") != record.get("latest_artifact")
                or request["content"].get("module_sha256") != module_sha256):
            raise ValueError("the runtime report must follow a checked request for the current QA package and module")
        receipt = tx.artifact(stage, "native-qa-runtime-input", {
            "request_id": request_id, "runtime_sha256": runtime_sha256, "module_sha256": module_sha256,
            "execution": "authorized-local-operator", "qa_scope": "verification-only",
        }, revision=run["source_revision"], generation="LOCAL_OPERATOR", evidence=[request_id])
        run.setdefault("stage_evidence_inputs", {})[stage] = {"runtime_evidence_sha256": receipt["hash"]}
        _invalidate(run, tx, {stage}, "Bind observed runtime results for verification-only QA")
        tx.event("native_qa_evidence_review_requested", stage=stage, evidence=[receipt["id"]],
                 reason="Authorized local runner results were bound for native QA review")

    store.transact(run_id, attach, actor=actor, reason="Bind isolated operator runtime evidence", allow_amend=True)
    return store.snapshot(run_id)


def request_rework(store, run_id, target, reviewer, findings_id, *, actor="operator", reason):
    """Invalidate a checked implementation and its dependents while preserving its approval."""
    if not portable_text(reason) or actor.startswith(("odoo-", "agent:")):
        raise ValueError("a local operator and a portable rework reason are required")

    def apply(run, tx):
        return apply_review_rework(store.root, run, tx, target, reviewer, findings_id, reason)

    store.transact(run_id, apply, actor=actor, reason="Reopen the reviewed implementation for scoped rework", allow_amend=True)
    return store.snapshot(run_id)


def apply_review_rework(project, run, tx, target, reviewer, findings_id, reason):
    """Apply the shared review rework policy in the caller's workflow transaction."""
    specs = _catalog_stages(run["plan"])
    target_spec, review_spec = specs.get(target), specs.get(reviewer)
    if (run["mode"] != "MANUAL" or run["state"] != "WAITING_INPUT" or not target_spec or not review_spec
            or target_spec["type"] != "agent" or review_spec.get("agent") not in REVIEWERS
            or reviewer == target or reviewer not in _descendants(run["plan"], {target})
            or run["stages"][target]["state"] != "COMPLETED"
            or run["stages"][reviewer]["state"] != "WAITING_INPUT"):
        raise ValueError("rework requires a completed implementation and its pending downstream review")
    for gate in specs.values():
        if gate["type"] != "approval" or target not in _descendants(run["plan"], {gate["id"]}):
            continue
        for prerequisite in gate["depends_on"]:
            _check_revision_files(project, run, prerequisite)
        if (run["stages"][gate["id"]]["state"] != "APPROVED"
                or approval_status(tx.approvals(gate["id"]), _binding(run, tx, gate)) != "APPROVED"):
            raise ValueError("rework cannot reuse a stale or missing approval")
    implementation, package = (run["stages"][name]["latest_artifact"] for name in (target, reviewer))
    findings = next((row for row in tx.artifacts(reviewer) if row["id"] == findings_id), None)
    if (not verify_artifact(findings, project_id=run["project_id"], run_id=run["id"], stage_id=reviewer)
            or findings["kind"] != FINDINGS or findings["content"].get("status") != "CHANGES_REQUIRED"
            or findings["content"].get("implementation_artifact_id") != implementation
            or findings["content"].get("review_package_id") != package):
        raise ValueError("the findings must be verified and bound to the current implementation and review")
    count = run["rework_attempts"]
    if count >= min(3, run["plan"].get("max_rework_attempts", 1)):
        tx.event("rework_exhausted", stage=reviewer, reason="No additional implementation rework is authorized",
                 evidence=[findings_id])
        run["stages"][reviewer].update(state="BLOCKED", error_code="REWORK_EXHAUSTED")
        run["state"] = "BLOCKED"
        return
    affected = _invalidate(run, tx, {target}, reason)
    if bindings := run.get("stage_evidence_inputs"):
        for affected_stage in affected:
            bindings.pop(affected_stage, None)
    run["rework_attempts"] = count + 1
    run.setdefault("stage_rework", {})[target] = {"number": count + 1, "findings_sha256": findings["hash"]}
    run["state"] = "CHANGES_REQUESTED"
    tx.event("native_rework_requested", stage=target, reason=reason, evidence=[implementation, findings_id],
             details={"reviewer_stage": reviewer, "attempt": count + 1})

