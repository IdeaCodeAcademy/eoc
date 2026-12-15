"""Exercise a restarted local workflow using a simulated interrupted read."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def _exercise(project):
    from eoc.agent_cli import read_portable_file
    from eoc.workflow_catalog import load_workflow_catalog
    from eoc.workflow_engine import (
        control_workflow,
        decide_approval,
        normalize_task,
        resume_workflow,
        start_workflow,
        workflow_report,
    )
    from eoc.workflow_store import WorkflowStore

    task = normalize_task(read_portable_file(ROOT / "examples" / "phase-6-synthetic-task.yaml"))
    catalog = load_workflow_catalog(ROOT)
    store = WorkflowStore(project)
    run, _ = start_workflow(catalog, store, task, workflow="feature-development", mode="DRY_RUN")
    id_ = run["id"]
    resume_workflow(ROOT, store, catalog, id_, steps=1)

    def interrupt(saved, tx):
        claim = {"token": "fixture-interrupted-read", "expires_at": "2000-01-01T00:00:00Z"}
        saved["state"] = "RUNNING"
        saved["stages"]["discover"].update(state="RUNNING", attempts=1, lease=claim)
        tx.attempt("discover", claim["token"], "RUNNING", details={"fixture": "Injected expired read claim"})

    store.transact(id_, interrupt, reason="Simulate process exit after a read-only claim")
    reopened = WorkflowStore(project)
    stalled = resume_workflow(ROOT, reopened, catalog, id_)
    assert stalled["state"] == "BLOCKED" and stalled["stages"]["discover"]["error_code"] == "INTERRUPTED"
    control_workflow(reopened, id_, "retry", stage="discover", reason="Fixture operator reconciled the interrupted read")
    gate = resume_workflow(ROOT, reopened, catalog, id_)
    assert gate["state"] == "WAITING_APPROVAL"
    decide_approval(reopened, id_, "design-approval", "APPROVE", actor="fixture-operator",
                    reason="Approve the isolated simulated design for this demonstration")
    completed = resume_workflow(ROOT, reopened, catalog, id_)
    assert completed["state"] == "COMPLETED"
    return {"kind": "SYNTHETIC_RECOVERY_DEMONSTRATION", "reopened_store": True, "interruption": "INJECTED_EXPIRED_READ_CLAIM",
            "observed_states": [stalled["state"], gate["state"], completed["state"]], "runtime_execution": "NOT RUN",
            "report": workflow_report(reopened, id_), "artifacts": reopened.artifacts(id_), "events": reopened.history(id_),
            "attempts": reopened.attempts(id_), "approvals": reopened.approvals(id_)}


def main():
    sys.path.insert(0, str(ROOT))
    with TemporaryDirectory(prefix="eoc-workflow-recovery-") as scratch:
        result = _exercise(Path(scratch).resolve())
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
