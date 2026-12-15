# Phase 1 acceptance

Phase 1 adds the core Odoo rule library and its offline tooling on top of the
[accepted Phase 0 baseline](phase-acceptance.md). Local source discovery,
workflow execution, Docker execution, and provider integration remain on the
[roadmap](../ROADMAP.md).

## Baseline before edits

Inspected the existing checkout and its master instructions, Phase 0
component specifications, architecture, roadmap, repository validator, and
JSON-compatible YAML configuration schema. The checkout contained the
accepted Phase 0 work on branch `20.0`, based on `aa3494b`.

| Check | Observed result |
| --- | --- |
| `python3 scripts/validate_repository.py` | PASS |
| `python3 -m unittest discover -s tests -v` | PASS, 10 Phase 0 tests |
| `git diff --check` | PASS |
| `LICENSE` and original local EOC notes | SHA-256 captured for final comparison |

## Acceptance criteria

| ID | Criterion | Status | Observed evidence |
| --- | --- | --- | --- |
| P1-01 | Phase 0 functionality preserved | PASS | Original descriptor, validator, and test files byte-identical to the baseline archive |
| P1-02 | Rule library implemented | PASS | 71 documented rules across 15 categories |
| P1-03 | Rule metadata validates | PASS | Rules CLI validated the 71 inventory entries with zero errors |
| P1-04 | Unique IDs enforced | PASS | Duplicate ID fixture rejected |
| P1-05 | Registry implemented | PASS | Complete catalog loaded; integration test exported all registered paths |
| P1-06 | Offline selection works | PASS | Backend, frontend, and migration selections; synthetic category, path, extension, severity, and ID checks |
| P1-07 | Mandatory controls cannot be omitted silently | PASS | All six global controls remained under narrowed selection; attempts to waive protected controls failed |
| P1-08 | Conflict detection implemented | PASS | Declared conflicts, opposing requirements, and scoped exceptions checked by synthetic fixtures |
| P1-09 | Series and edition filtering works | PASS | Scoped fixtures and live 20.0/21.0 selection test |
| P1-10 | AI behavior rules implemented | PASS | Reviewed seven AI rules and applicable related security guidance |
| P1-11 | Source verification statuses recorded | PASS | Summary reported 55 scoped source-backed rules and 16 generic rules labeled NOT_APPLICABLE |
| P1-12 | ChatGPT and Codex adapters updated | PASS | Reviewed both manual usage guides, instructions, and no-tool fallbacks |
| P1-13 | Automated tests executed | PASS | 26 tests on each of four available Python versions |
| P1-14 | Documentation updated | PASS | Reviewed authoring, metadata, selection, precedence, verification, customization, roadmap, and changelog; local links checked |
| P1-15 | Clean ZIP extraction validated | PASS | 125 entries checked against workspace bytes, archive integrity verified, both validators and all 26 tests passed from clean extraction |
| P1-16 | Phase 0 checks show no regressions | PASS | Baseline validator and original 10 tests rerun on all four interpreters |

## Commands and environments

```sh
python3 scripts/validate_repository.py
python3 -m eoc rules validate
python3 -m eoc rules summary --format json
python3 -m unittest discover -s tests -v
git diff --check
```

| CPython on macOS arm64 | Structural validators | Automated tests |
| --- | --- | --- |
| 3.11.15 | PASS | 26 passed |
| 3.12.13 | PASS | 26 passed |
| 3.13.16 | PASS | 26 passed |
| 3.14.8 | PASS | 26 passed |

## Evidence boundaries

The rule CLI validates structural metadata and selects guidance. The
structural checks and behavioral tooling tests require no network, Odoo
runtime, or API credentials. Source review is scoped to the authoritative
references in each rule. For pinned public Odoo examples, the Community
baseline is [revision 3cd2912](https://github.com/odoo/odoo/commit/3cd2912ec1fd23193316157c1fa0001226b5cda0).

**NOT RUN** covers Odoo Community and Enterprise runtime and install/upgrade
checks, project overlays and actual group enforcement, instance-specific
rounding and timezone outcomes, browser and Owl integration checks, and hosted
model evaluation. Verify licensed Enterprise behavior using authorized project
evidence. Conflict detection covers declared relationships and opposing
obligations on a shared key. Contradictions in prose remain a review task.
