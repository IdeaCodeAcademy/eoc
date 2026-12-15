# Phase 11C.1 Ruff remediation

Ruff 0.16.1 reproduced the [Phase 11C baseline](phase-11c-lint.md). All
38 findings in maintained tests were corrected. The 99 remaining diagnostics
match the baseline by relative file, rule, line and column. They belong to
the three historical Phase 6.1 directories below. Full-tree Ruff still **fails**.
This review added no exclusions, inline suppressions or rule changes.

| Repository scope | Original | Corrected | Remaining |
| --- | ---: | ---: | ---: |
| Distributable Python package in `eoc/` | 0 | 0 | 0 |
| Maintained scripts, integration code and other evaluations | 0 | 0 | 0 |
| Tests in `tests/` | 38 | 38 | 0 |
| Historical evaluation oracle | 29 | 0 | 29 |
| Historical asset example | 6 | 0 | 6 |
| Historical QA examples | 64 | 0 | 64 |
| Other examples, intentional negative fixtures and committed generated files | 0 | 0 | 0 |
| **Repository total** | **137** | **38** | **99** |

## Changes to 25 test files

- `I001` (25) orders imports and normalizes import spacing.
- `SIM117` (6) combines nested context managers, preserving entry order,
  cleanup order and the scope of exception assertions.
- `UP017` (3) uses `datetime.UTC` for the same UTC singleton in workflow tests.
- `C408` (2) uses dictionary literals in context helpers.
- `PLW1510` (2) sets `check=False` explicitly in the
  [skill context](../tests/test_skill_context.py) and
  [source CLI](../tests/test_source_cli.py) subprocess helpers. The tests
  inspect exit codes, including expected nonzero exits, and diagnostic output.

A local syntax-tree comparison against the Phase 11C source ZIP normalized
the five edits above. All 25 test files matched after normalization, covering
200 test methods and 914 `self.assert*` calls. The focused run on CPython
3.14.8 passed 189 tests across 23 modules. The two Git fixture modules
`test_source_project` and `test_phase_7_changes` belong to the full regression
run and are outside this focused count.

## Preserved inputs

All 67 files under the following Phase 6.1 paths matched the archived Phase
11C source ZIP byte for byte. Preserve these records so prior diagnoses can
be checked against the original programs. Any maintained successor should
address the implementation issues before reuse.

| Evidence | Findings retained and rationale |
| --- | --- |
| [Recorded evaluation oracle](../evaluations/phase-6-1-final-runtime/native-v2-independent-diagnostics/executed_oracle.py) | 27 `F821` refer to the Odoo shell environment. Two `B023` flag loop captures that could observe a later iteration. Preserve the executed script. |
| [Asset example](../examples/phase-6-1-asset-register) | Three `F401` registration imports and one `B018` manifest follow the addon loading convention. Two `I001` are ordering issues in the same frozen input. |
| [QA examples](../examples/phase-6-1-native-qa) | 46 `F821` rely on shell `env` (40) or injected `UI_SETUP` (6). Four `BLE001`, two `B023`, two `PLW1510` and one `SIM115` warrant review of errors, callbacks, subprocesses and file lifetime before reuse. The remaining nine are four `I001` and one each of `UP022`, `F401`, `SIM102`, `UP017` and `F841`. |

The [intentional Phase 10 fixture](phase-11a-quality.md#phase-10-warning-investigation)
still demonstrates missing local dependency evidence and missing model access
declarations. Those EOC warnings remain separate from Ruff and introduce no
additional release criterion.

## Recheck

Run from the repository root with the existing project configuration.

```sh
ruff check --no-cache eoc scripts integration
ruff check --no-cache tests
ruff check --no-cache --output-format json .
```

The first two commands exited 0. The third exited 1 with 99 findings.
For the separate generated-addon check, follow the
[fixture generation procedure](phase-11c-fixtures.md#reproduce-an-example-without-starting-odoo)
outside the checkout. Run `ruff check --no-cache --config pyproject.toml
--statistics "$fixture_root"` from the checkout against just those outputs.
This scan exited 1 with 16 findings across ten addons. Ten `B018` entries are
Odoo manifest literals. Six `RUF012` entries are the declarative
`_sql_constraints` lists on 16.0–18.0. Preserve the reviewed declarations
and [fixture hashes](phase-11c1-addon-review.md). These external outputs
contribute zero to the repository total.
