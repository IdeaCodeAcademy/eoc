"""Run fixed A-Z scenarios, measure a balanced ACL sample and replay the five-project receipt."""

import json
import sys
import unittest
from pathlib import Path
from string import ascii_uppercase

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from demonstrate_phase_11a import demonstrate
from test_phase_11a_isolation import IsolationTests
from test_phase_11a_quality import VersionQualityTests
from test_phase_11a_selection import SelectionTests
from test_phase_11a_versions import VersionTests

from eoc.compatibility import check

SCENARIOS = [
    *((VersionTests, name) for name in ("a_source_20", "b_source_19", "c_source_18", "d_source_17", "e_source_16",
                                       "f_legacy", "g_unknown", "h_branch_conflict", "i_docker_conflict",
                                       "j_enterprise_missing", "k_enterprise_dependency")),
    (VersionQualityTests, "l_security_access_matrix"),
    (VersionQualityTests, "m_view_conventions_and_action_modes"),
    (VersionQualityTests, "n_orm_signatures_and_known_field_declarations"),
    (SelectionTests, "unknown_or_incompatible_knowledge_and_stale_references"),
    (SelectionTests, "every_selected_body_and_metadata_excludes_native_procedures"),
    (IsolationTests, "q_memory"), (IsolationTests, "r_indexes"), (IsolationTests, "s_branch"),
    (IsolationTests, "t_revision"), (VersionQualityTests, "u_unverified_api_claim_and_local_override"),
    (VersionQualityTests, "v_gate_and_cache_isolation"), (VersionTests, "w_addon_only"),
    (SelectionTests, "selection_checks_dependencies_and_never_grants_execution"),
    (VersionTests, "y_mcp"), (VersionTests, "z_clean_installer"),
]


def measure_security():
    counts = {"false_positives": 0, "false_negatives": 0, "correct": 0, "inconclusive": 0}
    fixture = VersionQualityTests()
    fixture.setUp()
    try:
        for modern in (False, True):
            file = fixture.access(unified=modern)
            for version in ("16.0", "17.0", "18.0", "19.0", "20.0"):
                actual = check(fixture.project, version=version)["status"]
                expected_issue = modern != (version == "20.0")
                if actual not in ("VERIFIED_COMPATIBILITY", "CONFIRMED_INCOMPATIBILITY"):
                    counts["inconclusive"] += 1
                elif expected_issue == (actual == "CONFIRMED_INCOMPATIBILITY"):
                    counts["correct"] += 1
                else:
                    counts["false_negatives" if expected_issue else "false_positives"] += 1
            file.unlink()
    finally:
        fixture.doCleanups()
    return counts


def evaluate():
    results = {}
    for key, (case, suffix) in zip(ascii_uppercase, SCENARIOS, strict=True):
        name = f"{case.__name__}.test_{suffix}"
        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromName("test_" + suffix, case).run(result)
        success = result.wasSuccessful() and result.testsRun == 1 and not result.skipped
        for _, detail in result.failures + result.errors:
            print(detail, file=sys.stderr)
        results[key] = {"test": name, "status": "PASS" if success else "FAIL"}

    def score(keys):
        return [sum(results[k]["status"] == "PASS" for k in keys), len(keys)]

    acl = measure_security()
    receipt = demonstrate()
    replay = json.loads((ROOT / "evaluations/phase-11a-projects.json").read_bytes()) == receipt
    units = {p["version"]: p["context"]["estimated_units"] for p in receipt["projects"]}
    budget = sum(n <= 8000 for n in units.values())
    passed = score(ascii_uppercase)
    ok = passed == [26, 26] and replay and budget == receipt["isolated_projects"] == 5 and acl["correct"] == 10
    return {"status": "PASS" if ok else "FAIL", "runtime": "NOT RUN", "scenarios": results,
            "scope": "Fixed synthetic tests. Positive classification denotes an incompatible access declaration.",
            "metrics": {"scenarios_passed": passed, "source_detection": score("ABCDEF"),
                        "selection": score("LMNOPX"), "missing_evidence": score("GJUW"),
                        "conflicts": score("HIK"), "isolation": score("QRSTY"),
                        "failed_leakage_scenarios": 6 - score("OPQRTY")[0], "access_declarations": acl,
                        "projects": receipt["isolated_projects"], "receipt_match": replay,
                        "within_8000": [budget, 5], "context_units": units}}


if __name__ == "__main__":
    data = evaluate()
    print(json.dumps(data, indent=2, sort_keys=True))
    raise SystemExit(int(data["status"] != "PASS"))
