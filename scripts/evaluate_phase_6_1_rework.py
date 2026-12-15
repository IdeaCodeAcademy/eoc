"""Exercise the Phase 6.1 bounded rework path with a disposable Python fixture."""

from __future__ import annotations

import difflib
import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ACTOR = "fixture-operator"
WORKFLOW = "phase-rework"
MAX_REWORK = 2
CHECK = ["-I", "-B", "test_asset_state.py"]
RETIRED_BUG = '"retired": {"active"},'
RETIRED_FIX = '"retired": set(),'
FIXTURE = '''
ALLOWED = {
    "draft": {"active"},
    "active": {"retired"},
    "retired": {"active"},
}


def transition(current, target):
    if target not in ALLOWED[current]:
        raise ValueError("transition is prohibited")
    return target
'''.lstrip()
REGRESSION = '''
import importlib.util
import unittest
from pathlib import Path


fixture = Path(__file__).with_name("asset.py")
spec = importlib.util.spec_from_file_location("asset_fixture", fixture)
asset = importlib.util.module_from_spec(spec)
spec.loader.exec_module(asset)


class AssetRetirementTests(unittest.TestCase):
    def test_allowed_state_changes(self):
        self.assertEqual(asset.transition("draft", "active"), "active")
        self.assertEqual(asset.transition("active", "retired"), "retired")

    def test_retired_cannot_reactivate(self):
        with self.assertRaisesRegex(ValueError, "transition is prohibited"):
            asset.transition("retired", "active")


if __name__ == "__main__":
    unittest.main(verbosity=2)
'''.lstrip()


def _require(condition, message):
    if not condition:
        raise RuntimeError(message)


def _write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _stage(id_, kind, *, depends=(), outputs=(), capabilities=(), **kwargs):
    return {"id": id_, "title": id_.replace("-", " ").title(), "type": kind, "depends_on": list(depends),
            "required_outputs": list(outputs), "required_capabilities": list(capabilities),
            "max_attempts": 1, "retryable_errors": [], "backoff_seconds": 0, **kwargs}


def _extension(project):
    from eoc.workflow_catalog import load_workflow_catalog

    plans = {
        WORKFLOW: [
            _stage("review-failure", "agent", agent="odoo-code-reviewer", task="review", outputs=("review_findings",)),
            _stage("correction-approval", "approval", action="approve-fixture-correction", depends=("review-failure",)),
            _stage("developer", "agent", agent="odoo-backend-developer", task="backend",
                   depends=("review-failure", "correction-approval"), outputs=("proposed_change",),
                   capabilities=("code_proposal",)),
            _stage("regression", "agent", agent="odoo-qa-engineer", task="review", depends=("developer",),
                   outputs=("test_evidence",), capabilities=("test_generation",)),
            _stage("report", "local", operation="report_generation", depends=("regression",), outputs=("workflow_report",)),
        ],
        "phase-handoff-check": [
            _stage("handoff", "local", operation="handoff_validation", outputs=("handoff_verdict",)),
        ],
    }
    files = []
    for slug, stages in plans.items():
        filename = slug + ".yaml"
        _write(project / filename, {
            "id": slug, "version": "1.0", "title": slug, "purpose": "Evaluate an isolated deterministic fixture.",
            "selection": {"triggers": [slug], "tasks": [], "agents": []}, "stages": stages,
            "terminal_states": ["COMPLETED", "CANCELLED", "FAILED", "REJECTED"], "max_rework_attempts": MAX_REWORK,
        })
        files.append(filename)
    manifest = "workflow-fixture.yaml"
    _write(project / manifest, {"schema_version": 1, "namespace": "phase", "workflows": files})
    return load_workflow_catalog(ROOT, project=project, extension_config=manifest)


def _sha(value):
    return hashlib.sha256(value).hexdigest()


def _fixture(project):
    root = project / "fixture-original"
    root.mkdir()
    (root / "asset.py").write_text(FIXTURE, encoding="utf-8")
    (root / "test_asset_state.py").write_text(REGRESSION, encoding="utf-8")
    return root


def _check(fixture):
    completed = subprocess.run(
        [sys.executable, *CHECK], stdin=subprocess.DEVNULL, capture_output=True, text=True,
        cwd=fixture, timeout=15, check=False,
    )
    observed = (completed.stdout + completed.stderr).replace(str(fixture), fixture.name).strip()
    cases = re.search(r"Ran (\d+) tests?", observed)
    count = int(cases.group(1)) if cases else 0
    _require(count == 2, "The expected two regression cases did not execute.")
    return {
        "runner": "isolated standard library Python unittest", "command": ["python", *CHECK],
        "python_version": platform.python_version(),
        "exit_code": completed.returncode, "test_count": count, "status": "PASS" if completed.returncode == 0 else "FAIL",
        "output": observed, "output_sha256": _sha(observed.encode()),
        "test_sha256": _sha((fixture / "test_asset_state.py").read_bytes()),
        "code_sha256": _sha((fixture / "asset.py").read_bytes()),
    }


def _review(failed):
    from eoc.agent_plan import review_provenance

    _require(failed["status"] == "FAIL" and "ValueError not raised" in failed["output"],
             "The independent test did not detect the intended retired-to-active rule violation.")
    return {
        "method": "DETERMINISTIC_VALIDATION", "criterion_ids": ["NO-REACTIVATE"],
        "provenance": review_provenance("deterministic_validator", evidence=failed["output_sha256"]),
        "severity": "high", "file": "fixture-original/asset.py", "symbol": "transition",
        "evidence": "The retired-to-active regression expected ValueError and observed none.",
        "business_impact": "A retired asset can be returned to active use.",
        "recommended_fix": "Remove active from the allowed targets of the retired state.",
        "regression_test": "AssetRetirementTests.test_retired_cannot_reactivate",
        "observed_test_result": failed,
    }


def _submit(store, run_id, stage, output, reference):
    from eoc.workflow_engine import export_stage_package, import_stage_result

    packet = export_stage_package(store, run_id, stage)
    _require(len(packet["output_contract"]) == 1, "Fixture expects one structured output.")
    result = {"schema_version": 1, **packet["identity"], "outputs": {packet["output_contract"][0]: output},
              "evidence": [{"reference": reference}]}
    import_stage_result(store, run_id, stage, result, actor=ACTOR)
    return store.artifacts(run_id, stage)[-1]


def _received_finding(store, run_id, record, catalog):
    from eoc.agent_cli import references
    from eoc.handoff import validate_handoff
    from eoc.workflow_engine import export_stage_package
    from eoc.workflow_store import verify_artifact

    package = export_stage_package(store, run_id, "developer")
    run = store.snapshot(run_id)
    pointers = package["metadata"]["predecessor_artifacts"]
    matching = next((pointer for pointer in pointers if pointer["id"] == record["id"]), None)
    _require(matching and matching["hash"] == record["hash"] and verify_artifact(
        record, project_id=run["project_id"], run_id=run_id, stage_id="review-failure",
    ), "Developer did not receive the integrity-checked review artifact.")
    packets = [row for row in store.artifacts(run_id, "developer") if row["kind"] == "incoming-handoffs"]
    _require(bool(packets) and len(packets[-1]["content"]) == 1, "Missing persisted reviewer-to-developer handoff.")
    document, = packets[-1]["content"]
    outcome = validate_handoff(
        catalog.agents, document, **references(ROOT, catalog.agents), project_id=run["project_id"],
        source_revision=run["source_revision"], tree_fingerprint=run["tree_fingerprint"],
        target_version="20.0", target_edition="community",
    )
    _require(outcome["valid"] and document["from_agent"] == "odoo-code-reviewer"
             and document["to_agent"] == "odoo-backend-developer", "The reviewer-to-developer handoff failed validation.")
    finding = record["content"]["outputs"]["review_findings"]
    _require(finding["observed_test_result"]["status"] == "FAIL", "The developer did not receive the failed evidence.")
    return finding, {"handoff_artifact_id": packets[-1]["id"], "finding_artifact_id": record["id"],
                     "finding_hash": record["hash"], "validation": outcome,
                     "role": package["role"], "estimated_units": package["estimated_units"]}


def _correct(project, original, finding):
    _require(finding["file"] == "fixture-original/asset.py" and finding["symbol"] == "transition"
             and finding["criterion_ids"] == ["NO-REACTIVATE"], "Fixture generator requires the specific validated finding.")
    before = (original / "asset.py").read_text(encoding="utf-8")
    _require(before.count(RETIRED_BUG) == 1, "Expected an unmodified failed fixture.")
    after = before.replace(RETIRED_BUG, RETIRED_FIX)
    corrected = project / "fixture-corrected"
    corrected.mkdir()
    (corrected / "asset.py").write_text(after, encoding="utf-8")
    (corrected / "test_asset_state.py").write_bytes((original / "test_asset_state.py").read_bytes())
    diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                        fromfile="fixture-original/asset.py", tofile="fixture-corrected/asset.py"))
    return corrected, diff


def exercise_rework(project, *, exhaust=False):
    """Record real fixture commands through the ordinary persisted manual workflow."""
    from eoc.workflow_engine import (
        decide_approval,
        normalize_task,
        resume_workflow,
        start_workflow,
        workflow_report,
    )
    from eoc.workflow_store import WorkflowStore

    original = _fixture(project)
    failed = _check(original)
    finding = _review(failed)
    task = normalize_task({
        "objective": "Verify that a retired synthetic asset cannot be reactivated.",
        "criteria": [{"id": "NO-REACTIVATE", "description": "Retired to active must raise a validation error."}],
        "file_scopes": {"review-failure": ["fixture-original/asset.py", "fixture-original/test_asset_state.py"]},
        "fixture_type": "DETERMINISTIC_SYNTHETIC",
    }, budget=24000)
    catalog = _extension(project)
    store = WorkflowStore(project)
    run, _ = start_workflow(catalog, store, task, workflow=WORKFLOW, mode="MANUAL", actor=ACTOR)
    run_id = run["id"]

    def resume():
        return resume_workflow(ROOT, store, catalog, run_id, actor=ACTOR)

    resume()
    initial = _submit(store, run_id, "review-failure", finding, "fixture-original/test_asset_state.py")
    _require(resume()["state"] == "WAITING_APPROVAL", "Review prerequisite did not reach the fixture approval gate.")
    changed = decide_approval(store, run_id, "correction-approval", "REQUEST_CHANGES", actor=ACTOR,
                              reason="Observed failing regression violates NO-REACTIVATE.")
    _require(changed["state"] == "CHANGES_REQUESTED", "The observed failure did not trigger persisted rework.")
    rounds = [changed["state"]]
    reviews = [initial["id"]]
    if exhaust:
        while changed["state"] == "CHANGES_REQUESTED":
            resume()
            latest = _submit(store, run_id, "review-failure", finding, initial["id"])
            reviews.append(latest["id"])
            resume()
            changed = decide_approval(store, run_id, "correction-approval", "REQUEST_CHANGES", actor=ACTOR,
                                      reason="The failing fixture remains uncorrected.")
            rounds.append(changed["state"])
        _require(changed["stages"]["correction-approval"]["error_code"] == "REWORK_EXHAUSTED"
                 and changed["stages"]["developer"]["attempts"] == 0, "The rework bound did not block dispatch.")
        _require(len(reviews) == MAX_REWORK + 1, "The number of admitted rework rounds exceeded the configured bound.")
        return {"state": changed["state"], "error": "REWORK_EXHAUSTED", "admitted_rework_rounds": len(reviews) - 1,
                "configured_limit": MAX_REWORK, "requests": len(rounds), "states": rounds, "review_artifacts": reviews}

    resume()
    delivered = _submit(store, run_id, "review-failure", finding, initial["id"])
    reviews.append(delivered["id"])
    _require(resume()["state"] == "WAITING_APPROVAL", "Rework could not present its scoped fixture plan.")
    decide_approval(store, run_id, "correction-approval", "APPROVE", actor=ACTOR,
                    reason="Fixture-only operator decision to exercise the deterministic correction.")
    _require(resume()["state"] == "WAITING_INPUT", "The developer stage did not receive a redacted package.")
    checked_finding, handoff = _received_finding(store, run_id, delivered, catalog)
    corrected, diff = _correct(project, original, checked_finding)
    developed = _submit(store, run_id, "developer", {
        "method": "DETERMINISTIC_FIXTURE_GENERATOR", "criterion_ids": ["NO-REACTIVATE"],
        "diff": diff, "finding_artifact": handoff["finding_artifact_id"],
    }, "fixture-corrected/asset.py")
    _require(resume()["state"] == "WAITING_INPUT", "The regression stage was unable to resume.")
    passed = _check(corrected)
    _require(passed["status"] == "PASS" and failed["test_sha256"] == passed["test_sha256"],
             "The unmodified regression suite did not pass on the corrected fixture.")
    rerun = _submit(store, run_id, "regression", {"criterion_ids": ["NO-REACTIVATE"], **passed},
                    "fixture-corrected/test_asset_state.py")
    finished = resume()
    artifacts = {row["id"]: row for row in store.artifacts(run_id)}
    old_result = artifacts[initial["id"]]["content"]["outputs"]["review_findings"]["observed_test_result"]
    _require(finished["state"] == "COMPLETED" and old_result == failed
             and _sha((original / "asset.py").read_bytes()) == failed["code_sha256"],
             "The original fixture or preserved failing result changed.")
    return {
        "fixture_scope": "DETERMINISTIC_SYNTHETIC", "review_independence": "DETERMINISTIC_VALIDATION",
        "native_invocation": "NOT RUN", "odoo_runtime_execution": "NOT RUN",
        "configured_limit": MAX_REWORK, "admitted_rework_rounds": len(reviews) - 1,
        "states": [*rounds, finished["state"]], "original_failure_preserved": True,
        "failed_result": failed, "corrected_result": passed, "finding": finding, "handoff": handoff, "diff": diff,
        "records": {"initial_finding": initial["id"], "corrected_fixture": developed["id"], "regression_rerun": rerun["id"]},
        "workflow": workflow_report(store, run_id),
    }


def _start(store, catalog, payload, workflow):
    from eoc.workflow_engine import normalize_task, start_workflow

    task = normalize_task(payload, budget=20000)
    run, _ = start_workflow(catalog, store, task, workflow=workflow, mode="MANUAL", actor=ACTOR)
    return run["id"]


def _expired(project):
    from eoc import workflow_engine as engine
    from eoc.workflow_store import WorkflowStore, approval_status

    store = WorkflowStore(project)
    catalog = _extension(project)
    run_id = _start(store, catalog, {"objective": "Verify expiry of a disposable correction approval."}, WORKFLOW)
    engine.resume_workflow(ROOT, store, catalog, run_id)
    _submit(store, run_id, "review-failure", "Fixture analysis is ready for a scoped decision.", "DISCUSSION-1")
    engine.resume_workflow(ROOT, store, catalog, run_id)
    expiry = datetime.now(UTC) + timedelta(minutes=1)
    engine.decide_approval(store, run_id, "correction-approval", "APPROVE", actor=ACTOR, expires_at=expiry.isoformat())
    # Advance the comparison clock. The actual approval, binding, invalidation and audit remain real.
    with patch.object(engine, "approval_status", side_effect=lambda values, binding: approval_status(
        values, binding, now=expiry + timedelta(seconds=1),
    )):
        current = engine.resume_workflow(ROOT, store, catalog, run_id)
    kinds = [event["kind"] for event in store.history(run_id)]
    _require(current["state"] == "WAITING_APPROVAL" and current["stages"]["developer"]["attempts"] == 0
             and "approval_invalidated" in kinds, "An expired approval was reused.")
    return {"state": current["state"], "audit_event": "approval_invalidated", "developer_attempts": 0,
            "clock": "INJECTED_FUTURE_COMPARISON"}


def _missing_artifact(project, *, approval_stage=False, already_approved=False):
    from eoc import workflow_engine as engine
    from eoc.workflow_store import WorkflowStore

    store = WorkflowStore(project)
    catalog = _extension(project)
    workflow = WORKFLOW if approval_stage else "requirement-analysis"
    preceding, blocked_stage = ("review-failure", "correction-approval") if approval_stage else ("analyze", "final-report")
    run_id = _start(store, catalog, {"objective": "Analyze requirements for a disposable asset register."}, workflow)
    engine.resume_workflow(ROOT, store, catalog, run_id)
    result = _submit(store, run_id, preceding, "Retired assets must remain retired.", "CRITERION-1")
    if already_approved:
        engine.resume_workflow(ROOT, store, catalog, run_id)
        engine.decide_approval(store, run_id, blocked_stage, "APPROVE", actor=ACTOR)

    def remove_pointer(snapshot, _transaction):
        snapshot["stages"][preceding]["latest_artifact"] = "art-fixture-missing"

    store.transact(run_id, remove_pointer, actor=ACTOR, reason="Inject a missing prerequisite reference without removing evidence")
    blocked = engine.resume_workflow(ROOT, store, catalog, run_id)
    _require(blocked["state"] == "BLOCKED" and blocked["stages"][blocked_stage]["error_code"] == "INVALID_HANDOFF"
             and blocked["stages"][blocked_stage]["attempts"] == 0
             and (not approval_stage or blocked["stages"]["developer"]["attempts"] == 0)
             and result["id"] in {entry["id"] for entry in store.artifacts(run_id)}, "The missing proof bypassed preconditions.")
    return {"state": blocked["state"], "error": "INVALID_HANDOFF", "original_artifact_preserved": True}


def _stale_handoff(project):
    from eoc.agent_cli import references
    from eoc.handoff import create_handoff, validate_handoff
    from eoc.workflow_engine import resume_workflow
    from eoc.workflow_store import WorkflowStore

    store = WorkflowStore(project)
    catalog = _extension(project)
    known = references(ROOT, catalog.agents)
    handoff = create_handoff(catalog.agents, "odoo-business-analyst", "odoo-architect", {
        "task_id": "retired-asset", "project_id": store.project_id, "objective": "Validate scope.",
        "source_revision": "a" * 40, "target_version": "20.0", "target_edition": "community",
    }, **known)
    observation = validate_handoff(catalog.agents, handoff, **known, project_id=store.project_id, source_revision="b" * 40)
    id_ = _start(store, catalog, {"objective": "Check a stale predecessor handoff.", "handoff": handoff,
                                  "source_revision": "b" * 40}, "phase-handoff-check")
    blocked = resume_workflow(ROOT, store, catalog, id_)
    _require(blocked["state"] == "BLOCKED" and blocked["stages"]["handoff"]["error_code"] == "INVALID_HANDOFF"
             and observation["freshness"] == "STALE", "A different observed source revision was accepted.")
    return {"state": blocked["state"], "error": "INVALID_HANDOFF", "phase_5_observation": observation}


def _invalid_output(project):
    from eoc.workflow_engine import (
        export_stage_package,
        import_stage_result,
        resume_workflow,
    )
    from eoc.workflow_store import WorkflowStore

    store = WorkflowStore(project)
    catalog = _extension(project)
    id_ = _start(store, catalog, {"objective": "Analyze requirements for a disposable asset register."}, "requirement-analysis")
    resume_workflow(ROOT, store, catalog, id_)
    package = export_stage_package(store, id_, "analyze")
    result = {"schema_version": 1, **package["identity"], "outputs": {"requirements": {"permissions": {"deploy": True}}},
              "evidence": []}
    before = store.snapshot(id_)
    try:
        import_stage_result(store, id_, "analyze", result, actor=ACTOR)
    except ValueError as error:
        outcome = str(error)
    else:
        raise RuntimeError("The invalid provider-shaped manual result was accepted.")
    after = store.snapshot(id_)
    _require(before == after and after["state"] == "WAITING_INPUT", "The rejected result changed persisted run state.")
    return {"state": after["state"], "error": outcome, "commit": "NONE", "native_invocation": "NOT RUN"}


def _invalid_native_artifact():
    from eoc.native_validation import validate_artifact

    fields = ("requirements",)
    samples = {
        "duplicate_field": '{"requirements":["Example"],"requirements":["Overwrite"]}',
        "unsupported_field": '{"requirements":["Example"],"authority":true}',
        "empty_output": '{"requirements":[]}',
    }
    rejections = {}
    for name, message in samples.items():
        try:
            validate_artifact(message, fields)
        except ValueError as error:
            rejections[name] = str(error)
        else:
            raise RuntimeError(f"The offline native response validator admitted fixture {name}.")
    return {"execution": "OFFLINE_CONTRACT_CHECK", "native_invocation": "NOT RUN", "rejections": rejections}


def evaluate():
    from scripts.evaluate_workflows import evaluate as evaluate_baseline

    checks = {
        "rework": exercise_rework, "bounded_rework": lambda project: exercise_rework(project, exhaust=True),
        "expired_approval": _expired, "missing_required_artifact": _missing_artifact,
        "missing_artifact_before_approval": lambda project: _missing_artifact(project, approval_stage=True),
        "missing_artifact_after_approval": lambda project: _missing_artifact(project, approval_stage=True, already_approved=True),
        "stale_handoff": _stale_handoff, "invalid_agent_output": _invalid_output,
    }
    result = {}
    for name, check in checks.items():
        with TemporaryDirectory(prefix="eoc-phase-6-1-") as scratch:
            result[name] = check(Path(scratch).resolve())
    result["invalid_native_artifact"] = _invalid_native_artifact()
    baseline = evaluate_baseline(ROOT)
    passed, total = baseline["metrics"]["scenarios_passed"]
    _require(passed == total, "A baseline A–X deterministic workflow scenario failed.")
    result["renewed_baseline"] = {"metrics": baseline["metrics"], "execution": "RERUN",
                                  "scenario_statuses": {row["id"]: row["status"] for row in baseline["actual"]}}
    return result


def main():
    sys.path.insert(0, str(ROOT))
    print(json.dumps(evaluate(), ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
