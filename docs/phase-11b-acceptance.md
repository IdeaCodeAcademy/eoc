# Phase 11B · Local engineering acceptance

This review covers the unsigned EOC 0.2.0a1 alpha on branch `20.0`.
Production is BLOCKED. Human release approval and independently admitted
rollback evidence are outstanding. Local installer rollback provides no
evidence about database restores. Runtime migration was outside the scope.
No customer checkout, live database, Enterprise code or external publication was used.

## Evidence boundaries

- The prior repository ZIP contains 748 files. Source samples keep the 236
  revision-bound compatibility facts separate from project declarations.
- The [comparison evidence](../evaluations/phase-11b-community.json) covers five
  Community pins and four directed pairs. None is a full repository assessment.
- The [transition exercise](../evaluations/phase-11b-transition.json) combines
  fictional private dependencies and custom requirements with inspected public
  Community samples. It reuses the Phase 11A asset-register fixture.
- The [evaluation receipt](../evaluations/phase-11b-results.json) is a fixed
  regression set. The small binary fixture does not establish real-world accuracy.
- See the [guide](phase-11b-guide.md), [MCP permissions](phase-11b-mcp.md),
  [benchmark](phase-11b-performance.md) and [recovery steps](phase-11b-product.md).


See the [decision brief](phase-11b-findings.md) for the architecture inputs, four
directional comparisons, security changes, edition proposals, data examples,
review dependencies and work sequence. The [architecture diagram](phase-11b-guide.md#architecture)
connects the source index to these decisions.

## Baseline and compatibility

The prior Phase 11A repository archive had SHA-256
`c852410b34e0e2db19e4b3f3a00d1bf26b69e7204fac7383d0c3a62d2458eba6`.
The initial comparison covered all 748 packaged files. The previous six-build
matrix reproduced 489 offline and 28 SDK tests, 195 named scenarios including
six supplemental cases, nine validators and six clean wheel installs.
Catalog counts were 236 facts, 71 rules, 31 knowledge documents, 48 skills
and 18 agents. All prior acceptance and evaluation files remain byte-identical.

All earlier test cases remain. Two historical test files have three narrow
version edits. The installer test explicitly constructs the original 0.1.0
fixture for its 0.1.1 lifecycle exercise. Two CLI and product expectations in
the Phase 11A tests now assert 0.2.0a1. The archive comparison checked these
exact substitutions and 226 other protected files byte for byte. Local prompt
notes, private caches, credentials, source checkouts, installers and generated
reports stay outside the repository archive as appropriate.

### Static quality

Ruff 0.16.1 exits 1 on the package and full working tree. No rule was disabled
or relaxed. The package subset is included in the overall totals. No new
finding was added. The [prior analysis](phase-10-lint.md) explains the
exception contracts. The two [synthetic warnings](phase-11a-quality.md#phase-10-warning-investigation)
are separate addon checks. `manifest-dependency` lacks local base evidence and
`access-model` reports a new model with no access declarations. Both remain
useful warnings. Neither is counted in Ruff.

| Scope | Before | After | Review priority and disposition |
| --- | ---: | ---: | --- |
| Python package | 12 | 12 | Low for 11 TRY004 input exception contracts. Medium for the BLE001 validator worker boundary |
| Scripts | 21 | 0 | Medium callback binding issue fixed. Low import, stale suppression, guard and simplification findings fixed |
| Historical evaluations | 29 | 29 | Medium if reused as code. Preserve 27 F821 fixture references and two B023 findings as historical evidence |
| Examples | 70 | 70 | Review undefined symbols, broad catches and callback capture before reuse. Preserve demonstration and negative fixtures |
| Existing tests | 38 | 38 | Mostly low import and idiom findings. Preserve regression semantics |
| Total | 170 | 149 | Existing findings remain open. All scripts and new Phase 11B Python modules and tests passed scoped lint |

### Distribution and resource measurements

The offline wheel contains 98 modules and 283 resources verified by the installed
doctor. Its compressed size is 1,012,388 bytes. Across the six clean environments,
installed package plus distribution metadata occupied 3,639,390 bytes each,
excluding interpreter, entry points, optional dependencies and bytecode.
The build frontend produced a wheel identical to the release tool's wheel.

Using the bootstrap from the new kit, a disposable installation went from the
actual Phase 11A 0.1.0 wheel to the new alpha and back to the original generation.
Three health checks passed and the same installation identity, eight project
files including two SQLite stores and user preferences survived. Uninstall
then completed. The original numeric-only updater cannot parse the alpha.
The signed release, remote publication and production recovery gates remain open.


## Regression evidence

Each CPython build on the same Apple Silicon host ran 552 offline tests and 29
optional SDK tests without skips. The 581 tests include 64 additions. The 207
named scenarios include 12 new ones and six supplemental Phase 9 cases.
They reuse tests and must be counted separately. The ten binary synthetic
cases recorded zero false positives in five negatives and zero false negatives
in five positives. The prior bounded context exercise still used 7,188–7,984
units under its 8,000-unit ceiling. These counts describe controlled inputs.

| CPython | Offline | SDK | Named scenarios | Validators | Fresh wheel |
| --- | ---: | ---: | ---: | ---: | --- |
| 3.11.15 | 552 | 29 | 207 | 9 | PASS |
| 3.12.13 | 552 | 29 | 207 | 9 | PASS |
| 3.13.16 | 552 | 29 | 207 | 9 | PASS |
| 3.14.6 | 552 | 29 | 207 | 9 | PASS |
| 3.14.8 | 552 | 29 | 207 | 9 | PASS |
| 3.14.10 | 552 | 29 | 207 | 9 | PASS |

The validators cover repository structure, versions, rules, knowledge, skills,
agents, commands, workflows and hooks. SDK diagnostics, catalog/schema checks,
native role and skill discovery, workflow recovery and offline rework also ran.
The first candidate link check flagged a missing acceptance document. The document
was added before the matrix's structural checks. Final acceptance and findings
text were completed after the code tests. The final delivery receipt checks the
archive against the tested tree and records the additional packaging checks.

## P11B criteria

PASS refers to the bounded activity in each row. The separate scope table
states what remains unverified.

| ID | Local result | Evidence |
| --- | --- | --- |
| P11B-01 | PASS | Prior test cases, reports, evaluations and version fixture audit above |
| P11B-02 | PASS | Single product metadata origin, mirror checks, CLI, wheel, source distribution, manifest and installer |
| P11B-03 | PASS | Validated independent endpoints, editions, ordered roots and read-only flags |
| P11B-04 | PASS | Immutable snapshot IDs, staleness, refresh, export, tamper checks and isolation |
| P11B-05 | PASS | Manifest comparisons, candidate matching, installability and ordering |
| P11B-06 | PASS | Model and inheritance observations with static limits |
| P11B-07 | PASS | Field comparisons, preservation risks and backfill questions |
| P11B-08 | PASS | AST fingerprints, parameters, calls and overrides |
| P11B-09 | PASS | View, XML ID, inheritance, XPath and reference evidence |
| P11B-10 | PASS | Five access samples, older asset fixture against 20.0 and defensive checks |
| P11B-11 | PASS | Heuristic import, registry, template and asset scope documented |
| P11B-12 | PASS | Cycle-safe direct and reverse graphs, impact, waves and blockers |
| P11B-13 | PASS | Edition matrix and three fictional Enterprise transitions |
| P11B-14 | PASS | Missing private evidence explicitly unverified, including same-version comparison |
| P11B-15 | PASS | Two staged proposals and one combined proposal. No service eligibility asserted |
| P11B-16 | PASS | Eight synthetic modules and nine feature reviews |
| P11B-17 | PASS | One review candidate, no authorized retirements |
| P11B-18 | PASS | Static mappings and duplicate, archive and company-total counterexample |
| P11B-19 | PASS | Explained factors, independent confidence and conservative risk floors |
| P11B-20 | PASS | Three units, illustrative rates, optional operator rates and conditional ranges |
| P11B-21 | PASS | 14 stages, 21 sample packages, owner and approval requirements |
| P11B-22 | PASS | Management HTML, Markdown and JSON |
| P11B-23 | PASS | Technical HTML, JSON, 6,123 parsed CSV records and graph export |
| P11B-24 | PASS | Three local HTML files in offline Chrome 158. Desktop and 375 px mobile, search, filtering, evidence, pagination on technical reports, light/dark and print PDF. No remote requests or browser errors |
| P11B-25 | PASS | Six handoffs, existing roles and migration workflow planning, no AI execution |
| P11B-26 | PASS | CLI reference examples, project commands, projections and rejected writes |
| P11B-27 | PASS | 13 opt-in read-only tools invoked through SDK 1.30.0 stdio. Minimal profile excluded |
| P11B-28 | PASS | Four public pairs, 210 files and 17,969 indexed declarations |
| P11B-29 | PASS | Three fictional transition assessments with public targets |
| P11B-30 | PASS | Six-build automated matrix above |
| P11B-31 | PASS | Measured source subset, timings, allocation, storage and installed size |
| P11B-32 | PASS | Built and installed wheel, source archive and extracted portable bundle. SDK and sample replay exercised |
| P11B-33 | PASS | Prior real release updated and restored with retained project and user files |
| P11B-34 | PASS | Guide, technical contracts, decision brief, roadmap, project instructions and change history |
| P11B-35 | PASS | Six isolated offline wheel installs with 381 verified files each |

## Acceptance by scope

| Category | Result | Boundary |
| --- | --- | --- |
| A. Migration Intelligence Engine | PASS | Local static comparisons and planning |
| B. Real Community Source Comparison | PASS for samples · PARTIAL coverage | Exact reviewed files and revisions only |
| C. Enterprise Compatibility | PARTIAL | Synthetic review passed. Actual Enterprise verification is blocked by unavailable authorized implementation evidence |
| D. Custom Addon Assessment | PASS for fixtures | No customer installation or business parity claim |
| E. Management Reporting | PASS | Offline rendering and automated interaction checks on Chrome. Other browser engines untested |
| F. Runtime Migration | NOT RUN | No upgrades, Odoo registry tests, database access, data conversion or real UAT |
| G. Distribution Compatibility | PASS locally | Unsigned macOS arm64 builds on one host. Other operating systems and production distribution unverified |

**Phase 11C recommendation.** Ready for a separately authorized planning review.
Collect the actual installed module list, private and OCA revision evidence,
business acceptance cases, data retention decisions and recovery prerequisites
before any implementation or operational decision. Neither Phase 11C nor
Phase 12 has started. Production remains BLOCKED.
