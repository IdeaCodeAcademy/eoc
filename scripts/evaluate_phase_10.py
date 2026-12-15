"""Exercise Phase 10 A–Z using named assertions and disposable installations."""

import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

INSTALL = "test_phase_10_installer.InstallerTests.test_"
PROJECT = "test_phase_10_projects.ProjectTests.test_"
ADAPTER = "test_phase_10_adapters.AdapterTests.test_"
LIFECYCLE = INSTALL + "offline_lifecycle"
RECOVERY = INSTALL + "update_recovery"
INTEGRITY = INSTALL + "release_integrity"

# Never emit the observation unless every referenced assertion ran and succeeded.
SCENARIOS = {
    "A": ("Fresh installation", "A local wheel created an executable launcher and a populated resource inventory.",
          LIFECYCLE),
    "B": ("Existing installation", "An owned root was reused. An unrelated launcher and a PATH conflict were refused.",
          LIFECYCLE, INSTALL + "conflict"),
    "C": ("Repeated installation", "The same release retained its manifest and a second Codex setup added no files.",
          LIFECYCLE, ADAPTER + "codex_setup"),
    "D": ("Unsupported Python version", "A simulated Python 3.10 interpreter was rejected before root creation.",
          INSTALL + "unsupported_python"),
    "E": ("Missing optional dependency", "The full profile required a wheelhouse and missing SDK setup made no edits.",
          INSTALL + "missing_wheelhouse", ADAPTER + "optional_mcp"),
    "F": ("Invalid configuration", "Unsafe discovery settings and invalid version constraints were refused.",
          PROJECT + "f_invalid_configuration"),
    "G": ("Existing AGENTS.md", "A managed section was idempotent. Removal restored the exact original bytes.",
          PROJECT + "g_existing_instructions", ADAPTER + "existing_instructions"),
    "H": ("Existing Codex configuration", "A separate TOML entry survived setup and removal. Conflicts produced patches.",
          PROJECT + "h_codex_configuration", ADAPTER + "existing_codex", ADAPTER + "conflicting_config"),
    "I": ("Existing Git hook", "Initialization detected a Git hook and detachment preserved its original content.",
          PROJECT + "i_existing_hook"),
    "J": ("Path containing spaces", "A spaced project and addon path resolved correctly. The spaced launcher ran.",
          PROJECT + "j_space_path", LIFECYCLE),
    "K": ("Unicode project directory", "A Myanmar project retained its language choice and kept local paths private.",
          PROJECT + "k_unicode_path"),
    "L": ("Read-only destination", "A read-only directory was rejected and stayed empty.", INSTALL + "read_only_root"),
    "M": ("Interrupted installation", "An injected staging interrupt left no active receipt, launcher or generation.",
          INSTALL + "interrupted_install"),
    "N": ("Interrupted update", "A simulated staging interrupt preserved the active receipt byte for byte.", RECOVERY),
    "O": ("Modified release artifact", "Changed wheel bytes and an incorrect independent manifest pin were rejected.",
          INTEGRITY),
    "P": ("Missing packaged resource", "A rebuilt wheel missing one rule failed its internal resource inventory.",
          INTEGRITY),
    "Q": ("Failed update health check", "Injected health failure removed the candidate and kept the active receipt.",
          RECOVERY),
    "R": ("Successful rollback", "The 0.1.1 fixture reverted to the original product version with a stable identity.",
          LIFECYCLE),
    "S": ("Incompatible rollback", "A simulated incompatible memory schema blocked reactivation.", LIFECYCLE),
    "T": ("Modified user configuration", "A manual ignore-file edit blocked reinitialization and detachment.",
          PROJECT + "t_modified_configuration"),
    "U": ("Project detachment", "Detachment restored ignore rules and retained four synthetic private state files.",
          PROJECT + "u_detach"),
    "V": ("Safe uninstall", "Edited or unowned files blocked removal. A clean uninstall retained unrelated preferences.",
          LIFECYCLE, INSTALL + "direct_python_scope_and_cache"),
    "W": ("Offline installation", "An isolated core install used a local wheel and ran rule validation outside EOC.",
          LIFECYCLE),
    "X": ("Multiple project isolation", "20.0 and 17.0 fixture identities differed. Moved and copied roots were denied.",
          PROJECT + "x_project_isolation"),
    "Y": ("Organization profile initialization", "The fictional policy retained required rules and denied weaker settings.",
          PROJECT + "y_organization"),
    "Z": ("Codex project integration", "Setup wrote 48 skill entries and 18 role files. Repeated setup and removal passed.",
          ADAPTER + "codex_setup", ADAPTER + "preserve_native_hook"),
}


class Evidence(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.passed = set()

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.add(test.id())


def evaluate():
    # Contiguous class groups let unittest manage setUpClass and tearDownClass once per class.
    names = sorted({method for _, _, *methods in SCENARIOS.values() for method in methods})
    evidence = Evidence()
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        suite = unittest.TestLoader().loadTestsFromNames(names)
        suite.run(evidence)
    skipped = {case.id() for case, _ in evidence.skipped}
    cases = {}
    for key, (expected, observation, *tests) in SCENARIOS.items():
        missing = set(tests) - evidence.passed
        status = "PASS" if not missing else "NOT RUN" if missing <= skipped else "FAIL"
        cases[key] = {"expected": expected, "tests": tests, "status": status,
                      "observed": observation if not missing else "Missing successful assertion. Rerun named tests."}
    count = sum(item["status"] == "PASS" for item in cases.values())
    complete = evidence.wasSuccessful() and evidence.testsRun == len(names) and not evidence.skipped
    passed = complete and count == len(cases) == 26
    return {
        "schema_version": 1, "status": "PASS" if passed else "FAIL",
        "metrics": {"scenarios_passed": [count, len(cases)], "unique_tests": len(names),
                    "tests_run": evidence.testsRun, "tests_passed": len(evidence.passed),
                    "skips": len(evidence.skipped), "errors": len(evidence.errors), "failures": len(evidence.failures)},
        "scenarios": cases,
        "scope": "Isolated local Python installations, synthetic Odoo projects and local adapter file checks.",
        "limits": [
            "Scenario methods are shared with the automated suite. Reused methods run once per evaluation.",
            "Interruption, Python rejection, incompatible schemas, failed health and missing SDK checks use injection.",
            "Core installation uses local files with pip indexes disabled. This suite does not disable OS networking.",
            "Codex file tests do not invoke a model. The TOML merge test substitutes the optional SDK prerequisite.",
            "The 17.0 fixture checks project identity only. No live Odoo, hosted ChatGPT or production action is tested.",
        ],
    }


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(0 if report["status"] == "PASS" else 1)
