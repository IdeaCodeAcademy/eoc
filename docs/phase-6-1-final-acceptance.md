# EOC Phase 6.1 final acceptance

The existing native workflow is `run-3a10c1eb409d41e19c734aee6813c78e`. The operator's approval covers corrected design v2, SHA-256 `f4d32ae5e69849c044b6c34ef52aa0b52abeae0ad99f4560fb3114869a16dc93`, and isolated development and testing of `eoc_demo_asset_register`. Odoo runtime evidence must use Community commit `3cd2912ec1fd23193316157c1fa0001226b5cda0`. [Design binding](phase-6-1-remediation-approval.md)

| Acceptance area | Status | Evidence |
| --- | --- | --- |
| A. Offline Engineering | PASS | All 234 tests and Phase 4–6 evaluations passed on six supported Python builds from a clean repository ZIP extraction. |
| B. Native Agent Execution | PARTIAL | Native authoring, independent review and QA evidence verification executed. The operator-approved local runner performed Docker operations after the direct hosted QA attempt could not reach the daemon. [Native execution evidence](phase-6-1-native-completion.md) |
| C. Odoo Runtime | PASS | The exact native V3 passed clean install, business/security checks, concurrent operations, and populated same-version upgrade on the pinned Community runtime. [Runtime evidence](phase-6-1-final-runtime.md) |
| D. End-to-End Workflow | PARTIAL | The existing manual-mode ledger is `COMPLETED` with validated handoffs, exact approval, reviewed native files, real runtime evidence and native QA verification. Direct hosted Docker execution remains unverified. Complete workflow audit (private operator archive, `phase-6-1-final-workflow.json`) |

The initial QA context request failed locally because the existing `testing` task was absent from the rule selector. Recovery maps that task to the existing `review` context profile and binds the failed artifact before reopening QA. This separate local recovery preceded any hosted QA invocation. It did not consume the bounded implementation rework attempt. [Native timeline](phase-6-1-native-completion.md)

The V3 runtime ran against module SHA-256 `bca1d628f7fc4199849daceb1e15aae8d676479011862876dd24a73676536d1c`. An independent cross-check matched all eleven published command log digests, all native per-file hashes, and the before/after runtime snapshots. The observed V1 lock failure and V2 action-test failure remain part of the retained evidence. [Published runtime report](../evaluations/phase-6-1-final-runtime/runtime-report.json)

## Criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| P6.1-F01 · Corrected design identity | PASS | The ledger validated design artifact `art-748b870271b44dd0b0fa7c63872528f7` at the requested SHA-256 and project identity. |
| P6.1-F02 · Human approval | PASS | `approval-56ab1c8c3e164767b57a2c31ba48db4a` records the operator approval and binds the requested SHA-256, source revision, and approval-stage identity. |
| P6.1-F03 · Existing workflow resumed | PASS | The approved run resumed to its development stage and retained the earlier completed stages. |
| P6.1-F04 · Native implementation | PASS | Native Developer sessions authored the addon, corrected the pinned Odoo lock method, and corrected the action test without expanding the approved design. |
| P6.1-F05 · Native addon files | PASS | Independently verified all 11 V3 files and sorted content SHA-256 `bca1d628f7fc4199849daceb1e15aae8d676479011862876dd24a73676536d1c`. [Native implementation provenance](phase-6-1-native-completion.md) |
| P6.1-F06 · Native handoffs | PASS | The workflow retained 13 hash-verified handoff records across the original work, bounded rework and QA evidence flow. |
| P6.1-F07 · Independent review | PASS | Distinct native sessions reviewed all three revisions. The V3 reviewer child `01a277d9-0de5-73a1-9962-44b0385d74b5` returned `REVIEW_ACCEPTABLE` for the exact V3 files and diff. |
| P6.1-F08 · Native QA | PARTIAL | Native child `01a277d3-de05-7f90-8086-da074df0d454` attempted the launcher and reported the sandbox socket blocker. Native verifier `01a277dc-c44d-7242-a5a9-76a33d10ec77` returned `QA_PASS` after inspecting the exact real operator-run report. |
| P6.1-F09 · Clean installation | PASS | V3 installed into a newly verified empty disposable database. The run started nine addon tests and two core tests with zero failures and zero errors. |
| P6.1-F10 · Business lifecycle | PASS | Ordinary users exercised create, activation and retirement, guarded state transitions, reference uniqueness and monetary constraints through backend ORM. |
| P6.1-F11 · Security permissions | PASS | The independent oracle recorded 15 expected ordinary-user denials, including both stored company defaults, and verified permitted create, read and update plus denied delete. |
| P6.1-F12 · Multi-company isolation | PASS | Separate selected-company contexts isolated reads, writes, creation and categories. Cross-company reference reuse succeeded. Saved asset company reassignment was denied. |
| P6.1-F13 · Concurrent operations | PASS | All four scenarios executed on separate PostgreSQL backends and transaction IDs. Duplicate reference and disjoint-update contention exhibited a blocker; the state contenders returned before the held transaction committed. |
| P6.1-F14 · Upgrade | PASS | Same-version update exited 0 and all nine native addon regression methods ran with zero failures and zero errors. |
| P6.1-F15 · Existing data persistence | PASS | Before and after snapshots matched across all 11 asset records and four categories. The six representative assets cover all states, two companies, categories and currencies. Responsible-user links matched across the full dataset, which used two distinct responsible users. Existing access checks and XML IDs also matched. |
| P6.1-F16 · Review findings resolved | PASS | Two native corrections resolved the unavailable lock API and technical action-test error. V3 independent review accepted the exact bytes. The runtime oracle also covered both stored defaults without creating forbidden records. |
| P6.1-F17 · Workflow audit | PASS | Independently checked 304 events, 28 attempt records, 67 artifact hashes and the sole exact approval. The original 77-event, eight-attempt and eleven-artifact prefix matches the remediation snapshot. |
| P6.1-F18 · Existing regressions | PASS | Six installed CPython builds each passed the 229 retained tests and five new rework, recovery and runtime-binding tests, seven repository and catalog validators, and Phase 4, 5 and 6 evaluations at 15/15, 20/20 and 24/24 respectively. |
| P6.1-F19 · Final ZIP validation | PASS | Both archive inventories, CRC and clean-extraction bytes verified. The extracted addon matches the reviewed runtime file inventory. The delivery validation records both ZIP SHA-256 values. |
| P6.1-F20 · Phase 7 readiness | PASS | Readiness evaluated. The supervised Phase 6.1 path passed its runtime and audit checks. Verify a bounded native Docker transport before relying on unattended native QA in Phase 7. |

## Supplemental browser check

A separate headless Chrome check reached the exact V3 addon by an isolated loopback relay. A grouped user saw the asset menu, could search by name and reference, and could open records in all three states. The visible buttons were Activate in Draft, Retire in Active, and none in Retired. An unassigned internal user could load the menu bootstrap while the asset menu stayed hidden. Synthetic authentication used JSON-RPC. The login screen itself remains untested. The operator closed the relay and the project-scoped Docker cleanup verified zero remaining containers, networks and volumes. [Browser report](../evaluations/phase-6-1-final-runtime/browser/report.json) · [Cleanup report](../evaluations/phase-6-1-final-runtime/cleanup.json)

## Remaining risks

Docker directly administered the isolated Community database through the operator-approved runner. The direct hosted QA transport reached a sandbox limit. The final native QA session independently checked the real runtime report through the manual evidence handoff. Odoo emitted Docutils fallback formatting warnings for the addon README while both module commands exited zero. The results cover the pinned synthetic environment. [Runtime observations](phase-6-1-final-runtime.md)

## Python verification

CPython 3.11.15, 3.12.13, 3.13.16, 3.14.6, 3.14.8 and 3.14.10 each ran all 234 tests. Each build also passed the repository and catalog checks and the Phase 4, 5 and 6 evaluations. The Phase 6 A–X evaluation reproduced the historical 24/24 outcome byte-for-byte. Local Codex skills, role discovery and offline recovery checks also passed.
