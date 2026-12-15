# Phase 10 Ruff review

The initial Ruff report contained 56 errors in 26 Python modules under `eoc/`.
All were EOC-owned. Ruff classified every entry as an error. The risk ratings
below describe the impact of a mistake in that code or in its remediation.
They do not change lint severity. This review covers the package only.

| Review risk | Rules and baseline counts | Scope and decision | Remaining |
| --- | --- | --- | ---: |
| Medium | B023 (8) | Source analysis (5) and workflow stage observation (3). Bind each loop's declaration, stage and lease values when the callback is defined. This prevents a later iteration from changing what the callback sees. | 0 |
| Medium | BLE001 (1) | Hook validator worker. Keep the exception boundary pending a review of worker failure handling. | 1 |
| Low | TRY004 (11) | Validation of external inputs and results. Preserve the established exception contract. | 11 |
| Low | I001 (19), F401 (1), F402 (1) | Order imports, remove the unused hook CLI import and rename the XML loop variable shadowing an import. | 0 |
| Low | SIM102 (8), SIM114 (1) | Combine nested guards in change detection, hook selection and output handling, runner proof checks and the frontend, Python and XML parsers. Merge identical source project branches. Preserve left-to-right short-circuit evaluation. | 0 |
| Low | B018 (1), SIM905 (2), C401 (1), UP033 (1), UP034 (1) | Keep URL port validation explicit, use literal stop-word lists in both indexes, simplify the source set comprehension, use an equivalent unbounded selection cache and remove extra skill CLI parentheses. | 0 |

## Open findings

The 11 TRY004 findings recommend `TypeError` for invalid types. They cover
source configuration (3), source analysis (1), hook inputs (1), the local
runner (1), native validation (1), workflow quality (1), runner results (2)
and workflow adapters (1). These checks currently raise `ValueError`.
For example, the source and hook CLI handlers and workflow engine catch
`ValueError` to report controlled failures. A change requires reviewing
callers and testing malformed inputs across those boundaries.

The BLE001 finding is in `eoc/hooks.py` inside `_run`. The worker sends a
failure marker to the waiting thread when a registered validator raises an
exception. Narrowing that catch can leave the caller waiting until its
deadline and convert a validator failure into a timeout. Any redesign should
test both outcomes and keep private exception details out of reports.

## Verification

With Ruff 0.16.1, `ruff check --no-cache eoc` still exits with status 1.
The package has 12 outstanding errors in eight modules after 44 corrections.
No suppression or rule relaxation was added. To compare results on another
machine, check the effective rules with
`ruff check --no-cache --show-settings eoc/hooks.py`.

The following focused regression checks passed during the review.

| Command | Tests passed |
| --- | ---: |
| `python3 -B -m unittest discover -s tests -p 'test_source_parsers.py' -q` | 15 |
| `python3 -B -m unittest discover -s tests -p 'test_phase_7_*.py' -q` | 53 |
