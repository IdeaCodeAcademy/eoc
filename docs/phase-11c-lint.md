# Phase 11C lint and fixture review

Ruff 0.16.1 was run with the existing rule selection. The
[previous review](phase-11b-acceptance.md#static-quality) counted the package
inside the repository total. The 12 package findings therefore contributed
to the original 149 only once. No exclusions, rule changes or suppression
comments were introduced.

| Scope | Baseline | Phase 11C review | Decision |
| --- | ---: | ---: | --- |
| `eoc/` production package | 12 | 0 | Preserve error handling contracts and isolate validator exceptions |
| Scripts | 0 | 0 | Recheck with the production package |
| Historical evaluation evidence | 29 | 29 | Preserve the recorded Phase 6.1 oracle |
| Phase 6.1 asset demonstration | 6 | 6 | Preserve the exact demonstration inputs |
| Phase 6.1 native QA examples | 64 | 64 | Keep the original scripts for evidence review only |
| Existing tests | 38 | 38 | Preserve the historical regression inputs and assertions |
| **Repository** | **149** | **137** | **FAIL** for full-tree Ruff |

`ruff check --no-cache eoc scripts` passed during this review.
`ruff check --no-cache . --statistics` exited 1 with the 137 items above.
Reports cover the local checkout and configured rule set. A clean production
package result cannot establish Odoo behavior, production readiness or a clean
working tree.

## Production package

The [Phase 10 investigation](phase-10-lint.md) identified eleven `TRY004`
diagnostics at external data boundaries. Missing or malformed inputs must keep
raising `ValueError` for the existing CLI, workflow and runner callers.
The shared `require_shape` guard keeps that contract and the original diagnostic
strings. Invalid discovery documents and source lists account for three checks.
The remaining eight are criterion decisions, hooks, runner source paths, native
event records, workflow stage selection, two runner result structures and
acceptance criteria. The helper does not catch implementation errors.

One `BLE001` involved the hook worker. A validator can raise its own exception
type and include private input in its message. The adapter now chains such
exceptions into a private `_ValidatorFailure` inside the worker. The queue sends
only the existing failure marker. The waiting thread reports `FAIL` immediately
when it receives that marker. A genuine deadline still reports `BLOCKED`.
The catch applies only around the validator call. Exceptions from the queue and
process-level control signals are outside this translation.

The six [new contract regressions](../tests/test_phase_11c_validation.py)
and eleven existing hook tests passed during the focused review. These tests
belong to the ordinary offline suite.

## Findings outside the package

- The [archived oracle](../evaluations/phase-6-1-final-runtime/native-v2-independent-diagnostics/executed_oracle.py)
  has 27 `F821` references to the Odoo shell environment and two `B023`
  loop captures. It preserves what ran. Reusing a delayed callback could
  observe another iteration's model or values.
- The [asset demonstration](../examples/phase-6-1-asset-register/eoc_demo_asset_register)
  has three `F401` initializer imports for module or test registration,
  one `B018` manifest dictionary and two `I001` import ordering findings.
  Removing registration imports or assigning the manifest would change its
  load behavior.
- The [native QA examples](../examples/phase-6-1-native-qa) have 46 `F821`
  references. The Odoo shell supplies `env` in 40 cases and the example
  browser runner prepends `UI_SETUP` for six others. Two `B023` loop captures
  resemble the archived oracle, which is a separate file. Review the four
  `BLE001` catches, two `PLW1510` subprocess calls and one `SIM115` open
  archive before reuse. The remaining nine findings are four `I001` entries
  and one each of `UP022`, `F401`, `SIM102`, `UP017` and `F841`.
  The historical scripts are outside the Phase 11C execution path.
- The tests have 25 `I001`, six `SIM117`, three `UP017`, two `C408` and two
  `PLW1510` findings. Both subprocess helpers explicitly assert the expected
  exit status, including negative cases. An unconditional exception on a
  nonzero exit would prevent those assertions. No historical test was changed
  in this review.
- No additional diagnostic was attributed to documentation or a committed
  generated file outside those categories. Ruff's Python file scan does not
  evaluate embedded snippets, Markdown or behavior of negative fixtures.

## Separate fixture checks

The [Phase 10 fixture](phase-11a-quality.md#phase-10-warning-investigation)
intentionally lacks local evidence for its `base` dependency and has a regular
model without access declarations. The EOC checks `manifest-dependency` and
`access-model` remain valid. The 14 Phase 11A quality regressions, including
the warning diagnosis, passed again. These two warnings are independent of Ruff.

A separate scan generated both revisions of `eoc_matrix_asset` for each of
the five Community series in a fresh directory outside the checkout, using
`eoc.runtime_fixture.build`. Ruff reported 46 diagnostics across the ten
temporary addons on the first scan. Explicit registration exports removed 20
`F401` diagnostics and corrected test import ordering removed ten `I001`
diagnostics. A new scan over regenerated outputs found **16 remaining**.
Ten `B018` entries arise from literal Odoo manifest dictionaries. Six
`RUF012` entries refer to the declarative `_sql_constraints` lists on
16.0–18.0. Keep the framework declarations for these versions. The temporary
outputs are outside the repository count by location and absent from the
package scan. A generator change requires new hashes and repeated runtime
checks. The separate generated-addon scan remains **FAIL**.
