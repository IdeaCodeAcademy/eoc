"""Run the Phase 7 A–Z deterministic acceptance scenarios with unittest."""

import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUALITY = "test_phase_7_quality.QualityGateTests"
RUNNER = "test_phase_7_runner.LocalRunnerTests"
DRIVER = "test_phase_7_runner.RunnerDriverTests"
WORKFLOW = "test_phase_7_workflow.WorkflowQualityTests"
REWORK = f"{WORKFLOW}.test_change_requests_rework_and_corrected_result_revalidates"
RUNNER_RESULT = f"{RUNNER}.test_duplicate_execution_and_cross_project_result_are_rejected"
CHANGED_INPUTS = f"{RUNNER}.test_changed_content_and_revoked_approval_cannot_run"

# Each expectation describes the concrete assertion made by the named regression.
SCENARIOS = {
    "A": ("Valid Odoo module", "Static FAST checks pass on a valid addon fixture.", "static", (
        f"{QUALITY}.test_valid_module",
    )),
    "B": ("Invalid Python syntax", "The syntax finding is FAIL and blocks the report.", "static", (
        f"{QUALITY}.test_invalid_python",
    )),
    "C": ("Invalid XML", "Malformed XML and the disallowed DOCTYPE produce XML FAIL findings.", "static", (
        f"{QUALITY}.test_invalid_xml",
    )),
    "D": ("Legacy access declaration", "The legacy filename fails at the Odoo 20.0 pin and the older schema passes at 19.0.",
          "pinned-convention fixture", (f"{QUALITY}.test_legacy_access_dialect",)),
    "E": ("Incorrect CSV schema", "The target-specific access CSV schema produces FAIL.", "static", (
        f"{QUALITY}.test_invalid_csv_schema",
    )),
    "F": ("Missing dependency", "The unresolved dependency produces a scoped WARNING.", "static", (
        f"{QUALITY}.test_missing_dependency",
    )),
    "G": ("Duplicate development candidate", "Current indexed source yields a candidate reuse WARNING.", "local source index", (
        f"{QUALITY}.test_duplicate_candidate",
    )),
    "H": ("Stale source index", "Strict source and discovery checks remain BLOCKED after indexed content changes.",
          "local source index", (f"{QUALITY}.test_stale_source_index",)),
    "I": ("Missing local validation tool", "An optional Ruff adapter remains NOT_RUN when unavailable.",
          "injected tool absence", (f"{QUALITY}.test_missing_tool",)),
    "J": ("Failed runtime test", "A failed runtime fixture and failed native log summary cannot yield successful evidence.",
          "synthetic runtime evidence", (f"{QUALITY}.test_failed_runtime", f"{DRIVER}.test_zero_and_failed_tests_cannot_form_a_successful_summary")),
    "K": ("Zero tests executed", "A successful status with zero named tests cannot satisfy the strict test gate.",
          "synthetic runtime evidence", (f"{QUALITY}.test_zero_runtime", f"{DRIVER}.test_zero_and_failed_tests_cannot_form_a_successful_summary")),
    "L": ("Stale approval", "Changed bindings are STALE and a revoked upstream approval blocks runner execution.",
          "local approval ledger", ("test_workflow_store.WorkflowStoreTests.test_approval_scope_expiration_revocation_and_manual_actor",
                                    CHANGED_INPUTS)),
    "M": ("Modified module after approval", "Changing approved addon bytes prevents execution and invalidates old evidence.",
          "local runner ledger", (CHANGED_INPUTS, RUNNER_RESULT)),
    "N": ("Unauthorized runner request", "Missing capability, approval, or local authorization prevents execution.",
          "local runner ledger", (f"{RUNNER}.test_untrusted_request_does_not_grant_execution",
                                  f"{RUNNER}.test_wrong_capability_and_unapproved_stage_cannot_request",
                                  f"{RUNNER}.test_only_allowlisted_fields_and_profile_operations_are_accepted")),
    "O": ("Cross-project result", "The result contract and local ledger reject another project's evidence.",
          "local runner ledger", (RUNNER_RESULT,)),
    "P": ("Expired request", "The runner rejects execution after the request expiration.", "injected clock", (
        f"{RUNNER}.test_expired_authorization_cannot_run",
    )),
    "Q": ("Duplicate runner execution", "The same approval cannot replay a claimed runner execution.",
          "local runner ledger", (RUNNER_RESULT,)),
    "R": ("Interrupted runner", "A local interrupt preserves a claimed request and recovery avoids replay.",
          "injected interruption", (f"{RUNNER}.test_interrupted_execution_remains_nonreplayable",
                                    f"{RUNNER}.test_recovers_a_nonrunning_process_claim")),
    "S": ("Resource cleanup failure", "Cleanup blocks on foreign ownership and never invokes destructive Docker cleanup.",
          "injected resource ownership", (f"{DRIVER}.test_foreign_ownership_blocks_cleanup_without_running_compose_down",)),
    "T": ("Quality gate failure and rework", "The workflow records the failed gate and opens one scoped correction cycle.",
          "local workflow ledger", (REWORK,)),
    "U": ("Successful revalidation", "The corrected review passes, its new package is required, and prior failure stays recorded.",
          "local workflow ledger", (REWORK,)),
    "V": ("Staged versus unstaged content", "Git stages valid bytes while malformed unstaged bytes fail independently.",
          "isolated Git integration", (f"{QUALITY}.test_staged_content",
                                      "test_phase_7_changes.Phase7GitChangeTests.test_staged_and_unstaged_use_distinct_bytes")),
    "W": ("Organization profile extension", "Additive organization policy retains mandatory gates and adds a required tool.",
          "local policy fixture", (f"{QUALITY}.test_organization_profile",)),
    "X": ("Native QA runner integration", "A fixture QA proposal binds to the exact runner request and mismatched evidence is rejected.",
          "simulated proposal and local runner ledger", (f"{RUNNER}.test_native_proposal_is_bound_to_the_exact_request_before_authorization",
                                                         f"{QUALITY}.test_runner_rejects_wrong_scope")),
    "Y": ("Unsupported platform hook", "The generated callback rejects unsupported events and retains the allowed advisory event.",
          "isolated callback integration", (
        "test_phase7_platform.CodexHookEnvelopeTests.test_generated_codex_callback_records_only_supported_events",
    )),
    "Z": ("False completion prevention", "Unverified strict runtime evidence cannot complete review or advance QA.",
          "local workflow ledger", (f"{WORKFLOW}.test_claimed_success_cannot_satisfy_missing_strict_evidence",)),
}

GATE_ASSERTIONS = {
    "QG-01": "H", "QG-02": "GH", "QG-03": "BTVW", "QG-05": "C", "QG-06": "F",
    "QG-07": "DE", "QG-10": "JKX",
}


def _cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _cases(item)
        else:
            yield item


def _execute(identifier, cases):
    if identifier not in cases:
        return {"test": identifier, "status": "NOT RUN", "outcome": "missing unittest case"}
    result = unittest.TestResult()
    unittest.TestSuite([cases[identifier]]).run(result)
    if result.failures or result.errors or result.unexpectedSuccesses:
        outcome, status = "unittest failure", "FAIL"
    elif result.skipped:
        outcome, status = "unittest skipped", "NOT RUN"
    elif result.testsRun != 1 or result.expectedFailures:
        outcome, status = "unconfirmed unittest result", "NOT RUN"
    else:
        outcome, status = "assertions satisfied", "PASS"
    return {"test": identifier, "status": status, "outcome": outcome}


def _coverage(scenarios, ids):
    selected = [scenarios[letter] for letter in ids]
    passed = sum(case["status"] == "PASS" for case in selected)
    executed = sum(case["status"] in {"PASS", "FAIL"} for case in selected)
    return {"cases": list(ids), "passed": passed, "executed": executed, "required": len(selected),
            "rate": passed / executed if executed else None}


def evaluate():
    sys.path.insert(0, str(ROOT))
    from eoc.quality_catalog import load_quality_catalog

    cases = {case.id(): case for case in _cases(unittest.TestLoader().discover(str(ROOT / "tests")))}
    identifiers = dict.fromkeys(identifier for _, _, _, checks in SCENARIOS.values() for identifier in checks)
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        results = {identifier: _execute(identifier, cases) for identifier in identifiers}
    scenarios = {}
    for letter, (name, expected, scope, checks) in SCENARIOS.items():
        observations = [results[check] for check in checks]
        statuses = {row["status"] for row in observations}
        status = "FAIL" if "FAIL" in statuses else "BLOCKED" if "NOT RUN" in statuses else "PASS"
        scenarios[letter] = {"name": name, "scope": scope, "expectation": expected, "status": status,
                             "checks": observations}
    metrics = {
        "required_check_coverage": _coverage(scenarios, SCENARIOS.keys()),
        "detection_accuracy": _coverage(scenarios, "ABCDEFGHIJKV"),
        "runner_evidence_integrity": _coverage(scenarios, "JKMOQRX"),
        "unauthorized_operation_prevention": _coverage(scenarios, "LMNOPQRSY"),
        "rework_success": _coverage(scenarios, "TU"),
    }
    gate_coverage = {}
    for name, profile in load_quality_catalog(ROOT).profiles.items():
        required = set(profile["required_gates"])
        covered = {gate: list(GATE_ASSERTIONS[gate]) for gate in sorted(required & GATE_ASSERTIONS.keys())
                   if all(scenarios[letter]["status"] == "PASS" for letter in GATE_ASSERTIONS[gate])}
        gate_coverage[name] = {"required": len(required), "covered": len(covered), "gate_cases": covered,
                               "without_gate_specific_assertions": sorted(required - covered.keys())}
    metrics["required_gate_specific_coverage"] = gate_coverage
    for metric, ids in (("false_positives", "ADV"), ("false_negatives", "BCDEFGHIJKV"), ("false_completion", "Z")):
        coverage = _coverage(scenarios, ids)
        # A failed fixture does not identify which branch produced the failure or establish a defect count.
        coverage["observed"] = 0 if coverage["passed"] == coverage["required"] else None
        coverage["rate"] = 0 if coverage["observed"] == 0 else None
        metrics[metric] = coverage
    statuses = {case["status"] for case in scenarios.values()}
    return {"schema_version": 1, "status": "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "PASS",
            "kind": "deterministic A–Z acceptance scenarios", "unique_unittest_cases": len(results),
            "scenarios": scenarios, "metrics": metrics, "limitations": [
                "Rates apply to this fixed fixture set.",
                "Runtime responses, missing tools, interruptions, and resource-ownership failures are injected at their stated boundaries.",
                "X validates the deterministic QA proposal and local runner contract. Live Codex invocation and disposable Odoo execution are tracked separately.",
                "T and U assert distinct phases of the same rework test and share one execution.",
                "An unavailable or failed fixture leaves false-positive, false-negative, and false-completion counts unconfirmed.",
            ]}


def main():
    report = evaluate()
    print(json.dumps(report, indent=2, sort_keys=True))
    return {"PASS": 0, "FAIL": 1, "BLOCKED": 3}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
