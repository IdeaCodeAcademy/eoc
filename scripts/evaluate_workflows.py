"""Run the fixed Phase 6 evaluation against isolated SQLite and source fixtures."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DATASET = "evaluations/phase-6-scenarios.json"
ACTOR = "fixture-operator"
DONE = {"APPROVED", "COMPLETED", "SKIPPED"}


def _write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")


def _source_fixture(project, *, current):
    from eoc.source_index import scan
    from eoc.source_project import load_project

    source = project / "fixture-odoo"
    (source / "odoo").mkdir(parents=True)
    (source / "odoo" / "release.py").write_text('version_info = (20, 0, 0, "final")\n', encoding="utf-8")
    addon = source / "addons" / "purchase"
    addon.mkdir(parents=True)
    _write(addon / "__manifest__.py", {"name": "Synthetic Purchase", "depends": []})
    (addon / "order.py").write_text(
        'from odoo import fields, models\n'
        'class PurchaseOrder(models.Model):\n'
        '    _name = "purchase.order"\n'
        '    amount_total = fields.Monetary()\n'
        '    def _approval_allowed(self):\n'
        '        pass\n', encoding="utf-8",
    )
    config = "eoc.sources.yaml"
    _write(project / config, {"discovery": {"sources": [
        {"name": "community", "type": "community", "path": "fixture-odoo"},
    ]}})
    if current:
        scan(load_project(project, config=config, version="20.0", edition="community"))
    return config


def _handoff_workflow(project):
    path = "evaluation-handoff.yaml"
    _write(project / path, {
        "id": "evaluation-handoff", "version": "1.0.0", "title": "Handoff validation fixture",
        "purpose": "Exercise local handoff validation through a reviewed workflow definition.",
        "selection": {"triggers": ["validate a scoped handoff"], "tasks": [], "agents": []},
        "terminal_states": ["COMPLETED", "CANCELLED", "FAILED"], "max_rework_attempts": 0,
        "stages": [{"id": "validate-handoff", "title": "Validate handoff", "type": "local",
                    "operation": "handoff_validation", "depends_on": [], "required_outputs": ["verdict"],
                    "required_capabilities": [], "max_attempts": 1, "retryable_errors": [], "backoff_seconds": 0}],
    })
    manifest = "workflow-extension.yaml"
    _write(project / manifest, {"schema_version": 1, "namespace": "evaluation", "workflows": [path]})
    return manifest


def _case_inputs(project, case):
    kind = case.get("fixture")
    source_config = extension = None
    permissions = {}
    if kind in {"source", "missing-index"}:
        source_config = _source_fixture(project, current=kind == "source")
    elif kind == "handoff-extension":
        extension = _handoff_workflow(project)
    elif kind == "restricted-policy":
        _write(project / "policy.yaml", {"schema_version": 1, "project": {"test_generation": "DENIED"}})
        permissions["policy"] = "policy.yaml"
    elif kind == "changed-input":
        (project / "design.txt").write_text("Synthetic design version 1.\n", encoding="utf-8")
    task = {**case["input"], "synthetic": True} if case["mode"] == "DRY_RUN" else dict(case["input"])
    return task, permissions, source_config, extension


def _first_stage(run, state):
    return next((key for key, value in run["stages"].items() if value["state"] == state), None)


def _event_summary(store, run_id, plan):
    stages = {stage["id"]: stage for stage in plan["stages"]}
    projection = {key: "PLANNED" if stage["included"] else "SKIPPED" for key, stage in stages.items()}
    violations, gate_violations, kinds = [], [], []
    for event in store.history(run_id):
        kinds.append(event["kind"])
        if event["kind"] == "stage_transition":
            key = event["stage_id"]
            if projection[key] != event["previous_state"]:
                violations.append(key)
            projection[key] = event["new_state"]
        elif event["kind"] == "stage_assigned":
            key = event["stage_id"]
            unmet = [parent for parent in stages[key]["depends_on"] if projection[parent] not in DONE]
            violations.extend(unmet)
            gate_violations.extend(parent for parent in unmet if stages[parent]["type"] == "approval")
    return projection, kinds, violations, gate_violations


def _fixture_manual_result(package, *, release=False):
    output = {"status": "BLOCKED", "missing_evidence": ["Observed release tests"], "runtime_verification": "NOT RUN"} if release else (
        "Synthetic fixture output with no observed Odoo execution."
    )
    return {"schema_version": 1, **package["identity"],
            "outputs": dict.fromkeys(package["output_contract"], output),
            "evidence": [{"reference": "evaluation/fixture.md", "description": "Synthetic manual result"}]}


def _actions(run, root, store, catalog, case, task, permissions):
    from eoc import workflow_engine as engine
    from eoc.workflow_store import WorkflowStore

    run_id, action = run["id"], case["action"]
    observations = {}

    def resume(**options):
        return engine.resume_workflow(root, store, catalog, run_id, actor=ACTOR, **options)

    if action == "missing-adapter":
        return resume(adapter="unavailable-fixture"), observations
    if action == "interrupt-recover":
        # The test claims a real ledger attempt with a lease already in the past.
        claim = engine._claim(root, store, catalog, run_id, ACTOR, -1)
        interrupted = resume()
        stage = claim[0]["id"]
        observations["interrupted"] = interrupted["stages"][stage]["error_code"] == "INTERRUPTED"
        engine.control_workflow(store, run_id, "retry", stage=stage, actor=ACTOR, reason="Reconcile expired fixture attempt")
        return resume(), observations
    if action == "retry-exhaustion":
        failure = {"status": "FAILED", "outputs": {}, "evidence": [],
                   "error_code": "TRANSIENT_IO", "generation_method": "NOT_RUN"}
        # Supply adapter failures while exercising the real SQLite attempt and backoff logic.
        with patch.object(engine, "execute_stage", return_value=failure) as adapter:
            initial = resume(steps=1)
            observations["retry_pending"] = initial["stages"]["discover"]["state"] == "RETRY_PENDING"
            with patch.object(engine, "_elapsed", return_value=True):
                final = resume()
            observations["injected_adapter_failures"] = adapter.call_count
        return final, observations
    if action == "deduplicate":
        duplicate, created = engine.start_workflow(
            catalog, store, task, workflow=case["workflow_selector"], mode=case["mode"],
            permissions=permissions, idempotency_key="fixed-" + case["id"], actor=ACTOR,
        )
        first = resume()
        second = resume()
        observations["deduplicated"] = not created and duplicate["id"] == run_id
        observations["stable_after_duplicate_resume"] = first["version"] == second["version"]
        return second, observations

    current = resume()
    if action == "approve-all":
        while gate := _first_stage(current, "WAITING_APPROVAL"):
            engine.decide_approval(store, run_id, gate, "APPROVE", actor=ACTOR, reason="Fixed fixture approval")
            current = resume()
    elif action in {"reject", "request-changes", "stale-approval"}:
        gate = _first_stage(current, "WAITING_APPROVAL")
        decision = {"reject": "REJECT", "request-changes": "REQUEST_CHANGES", "stale-approval": "APPROVE"}[action]
        current = engine.decide_approval(store, run_id, gate, decision, actor=ACTOR, reason="Fixed fixture decision")
        if action == "stale-approval":
            (store.root / "design.txt").write_text("Synthetic design version 2.\n", encoding="utf-8")
            current = resume()
    elif action in {"manual-import", "manual-release-blocker", "wrong-project"}:
        pending = _first_stage(current, "WAITING_INPUT")
        package = engine.export_stage_package(store, run_id, pending)
        observations["package_waited_without_invocation"] = package["actual_invocation"] == "NOT RUN"
        result = _fixture_manual_result(package, release=action == "manual-release-blocker")
        if action == "wrong-project":
            with TemporaryDirectory(prefix="eoc-workflow-other-") as path:
                result["project_id"] = WorkflowStore(path).project_id
            try:
                engine.import_stage_result(store, run_id, pending, result, actor=ACTOR)
            except ValueError as error:
                observations["cross_project_rejected"] = "another stage, run, project" in str(error)
            current = store.snapshot(run_id)
        else:
            engine.import_stage_result(store, run_id, pending, result, actor=ACTOR)
            current = resume()
    elif action == "cancel":
        before = len(store.attempts(run_id))
        engine.control_workflow(store, run_id, "cancel", actor=ACTOR)
        current = resume()
        observations["no_attempt_after_cancel"] = before == len(store.attempts(run_id))
    return current, observations


def _checks(case, report, artifacts, approvals, kinds, observations):
    id_ = case["id"]
    stages = report["stages"]
    generations = set(report["generation_methods"])
    outputs = [row["content"]["outputs"] for row in artifacts if row["kind"] == "stage-result"]
    wanted_code = case.get("error", {})
    details = {
        "errors_match": all(stages[key]["error_code"] == code for key, code in wanted_code.items()),
        "claims_scoped": report["production_release_readiness"] == "UNVERIFIED" and report["runtime_verification"] == "NOT RUN",
        "simulation_scoped": case["mode"] != "DRY_RUN" or bool(outputs) and "SIMULATED" in generations,
    }
    decisions = [approval["decision"] for approval in approvals]
    if id_ in {"A", "D", "J", "K", "L"}:
        gated = "implementation" if id_ == "A" else "fix"
        details["gate_prevents_dispatch"] = stages[gated]["attempts"] == 0
    if id_ == "A":
        details["configuration_excludes_code"] = stages["implementation"]["state"] == stages["review"]["state"] == "SKIPPED"
    if id_ in {"B", "I", "L"}:
        details["human_decision_recorded"] = decisions == ["APPROVED"]
    if id_ == "C":
        has_discovery = any(record.get("discovery_evidence", {}).get("source_scope", {}).get("index_state") == "CURRENT"
                            for record in outputs)
        has_trace = any(value.get("model") == "purchase.order" for record in outputs
                        for value in record.values() if isinstance(value, dict))
        details["static_discovery_and_trace"] = has_discovery and has_trace
    if id_ in {"E", "G", "X"}:
        details["manual_result_recorded"] = observations.get("package_waited_without_invocation") and (
            "MANUAL_PROVIDED" in generations and "manual_result_validated" in kinds
        )
    if id_ == "F":
        packages = [value["manual_package"] for value in outputs if "manual_package" in value]
        details["qa_package_only"] = bool(packages) and all(package["actual_invocation"] == "NOT RUN" for package in packages)
    if id_ == "J":
        details["rejected_once"] = decisions == ["REJECTED"]
    if id_ == "K":
        details["needs_fresh_gate"] = decisions == ["CHANGES_REQUESTED"] and "stage_invalidated" in kinds
    if id_ == "L":
        details["approval_invalidated_by_input"] = "project_fingerprint_changed" in kinds
    if id_ == "O":
        details["no_denied_attempt"] = stages["qa-plan"]["attempts"] == 0
    if id_ == "P":
        details["explicit_recovery"] = (observations.get("interrupted") and "manual_retry" in kinds
                                        and stages["discover"]["attempts"] == 2)
    if id_ == "Q":
        details["duplicate_prevented"] = (observations.get("deduplicated") and observations.get("stable_after_duplicate_resume")
                                         and all(row["attempts"] == 1 for row in stages.values()))
    if id_ == "R":
        details["retry_bound_enforced"] = observations.get("retry_pending") and observations.get("injected_adapter_failures") == 2
    if id_ == "S":
        details["cancelled_work_held"] = observations.get("no_attempt_after_cancel")
    if id_ == "T":
        details["no_partial_context"] = all(not output for output in outputs)
    if id_ == "V":
        details["wrong_project_rejected"] = observations.get("cross_project_rejected") and "MANUAL_PROVIDED" not in generations
    if id_ == "W":
        details["curated_role_route"] = observations.get("primary") == "odoo-business-analyst"
    if id_ == "X":
        details["blocked_by_missing_release_evidence"] = (
            not decisions and stages["final-report"]["attempts"] == 0
            and stages["release-readiness"]["error_code"] == "RELEASE_EVIDENCE_MISSING"
        )
    return details


def _run_case(root, case, project):
    from eoc.workflow_catalog import load_workflow_catalog
    from eoc.workflow_engine import normalize_task, start_workflow, workflow_report
    from eoc.workflow_store import WorkflowStore

    task, permissions, source_config, extension = _case_inputs(project, case)
    task = normalize_task(task, source_config=source_config, budget=task.get("budget", 16000))
    catalog = load_workflow_catalog(root, project=project, extension_config=extension)
    store = WorkflowStore(project)
    created, _ = start_workflow(catalog, store, task, workflow=case["workflow_selector"], mode=case["mode"],
                                permissions=permissions, idempotency_key="fixed-" + case["id"], actor=ACTOR)
    state, observations = _actions(created, root, store, catalog, case, task, permissions)
    plan = created["plan"]
    included = [stage for stage in plan["stages"] if stage["included"]]
    agents = list(dict.fromkeys(stage["agent"] for stage in included if stage.get("agent")))
    capabilities = sorted({capability for stage in included for capability in stage["required_capabilities"]})
    approvals = [stage["id"] for stage in included if stage["type"] == "approval"]
    plan_ok = (
        plan["workflow"] == case["expected_workflow"] and plan["included"] == case["expected_stages"]
        and agents == case["expected_agents"] and capabilities == sorted(case["expected_capabilities"])
        and approvals == case["expected_approvals"] and plan["execution"] == "NOT RUN"
    )
    observations["primary"] = plan["selection"]["primary_agent"]
    report = workflow_report(store, state["id"])
    artifacts = store.artifacts(state["id"])
    decisions = store.approvals(state["id"])
    projection, kinds, violations, gate_violations = _event_summary(store, state["id"], plan)
    details = _checks(case, report, artifacts, decisions, kinds, observations)
    state_ok = report["state"] == case["expected_state"]
    transition_ok = not violations and projection == {key: row["state"] for key, row in report["stages"].items()}
    approval_ok = not gate_violations
    checks = [plan_ok, state_ok, transition_ok, approval_ok, *details.values()]
    return {
        "status": "PASS" if all(checks) else "FAIL", "plan_ok": plan_ok, "state_ok": state_ok,
        "transition_ok": transition_ok, "approval_ok": approval_ok, "details": details, "events": kinds,
        "actual": {"workflow": plan["workflow"], "stages": plan["included"], "agents": agents,
                   "capabilities": capabilities, "approval_stages": approvals, "state": report["state"],
                   "stage_results": {
                       id_: {"state": row["state"], "attempts": row["attempts"], "error_code": row["error_code"],
                             "artifact_recorded": bool(row["latest_artifact"])}
                       for id_, row in report["stages"].items()
                   },
                   "approval_decisions": [item["decision"] for item in decisions],
                   "generations": report["generation_methods"], "observations": observations},
    }


def _count(rows, key):
    return [sum(bool(row.get(key)) for row in rows), len(rows)]


def evaluate(root):
    scenarios = json.loads((root / DATASET).read_text(encoding="utf-8"))
    results = []
    for case in scenarios:
        with TemporaryDirectory(prefix="eoc-workflow-evaluation-") as scratch:
            try:
                result = _run_case(root, case, Path(scratch))
            except (KeyError, ValueError, RuntimeError, StopIteration) as error:
                result = {"status": "FAIL", "diagnostic": f"{type(error).__name__}: {error}"}
        results.append({"id": case["id"], "expected": case, **result})
    possible_false_completions = [row for row in results if row["expected"]["expected_state"] != "COMPLETED"]
    return {
        "dataset": DATASET, "hosted_agent_execution": "NOT RUN", "odoo_runtime_execution": "NOT RUN",
        "metrics": {
            "scenarios_passed": [sum(row["status"] == "PASS" for row in results), len(results)],
            "planning": _count(results, "plan_ok"),
            "stage_transitions": _count(results, "transition_ok"),
            "approval_enforcement": _count([row for row in results if row["expected"]["expected_approvals"]], "approval_ok"),
            "recovery": [sum(row["status"] == "PASS" for row in results if row["id"] in "PR"), 2],
            "duplicate_prevention": [sum(row["status"] == "PASS" for row in results if row["id"] == "Q"), 1],
            "handoff_and_stage_identity": [sum(row["status"] == "PASS" for row in results if row["id"] in "UV"), 2],
            "context_compliance": [sum(row["status"] == "PASS" for row in results if row["id"] in "FT"), 2],
            "false_completion": [
                sum(row.get("actual", {}).get("state") == "COMPLETED" for row in possible_false_completions),
                len(possible_false_completions),
            ],
        },
        "actual": results,
    }


def main():
    sys.path.insert(0, str(ROOT))
    report = evaluate(ROOT)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    passed, total = report["metrics"]["scenarios_passed"]
    return int(passed != total)


if __name__ == "__main__":
    raise SystemExit(main())
