# Phase 7 acceptance

Scope is the Phase 7 EOC checkout and the previously accepted synthetic asset-register addon. The live target is Odoo Community 20.0 at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. The original addon content digest is `bca1d628f7fc4199849daceb1e15aae8d676479011862876dd24a73676536d1c`. All live execution used separate project and Docker resources.

| Category | Disposition | Evidence |
| --- | --- | --- |
| A. Offline hook engine | PASS | 25 event definitions, 15 hooks, local history, staged and non-Git scope, deterministic dispatch, deadlines and replay prevention |
| B. Quality gate engine | PARTIAL | 12 gates and three profile tiers work. Positive end-to-end release readiness needs a trusted release and rollback admission contract. |
| C. Controlled local runner | PASS | Restricted requests, local approval, matching snapshot verification, single execution, recorded outcomes and owned-resource cleanup |
| D. Native QA integration | PASS | Actual Codex QA proposal, runner request and independent native review, followed by technical quality evaluation and workflow completion |
| E. Odoo runtime | PASS | Two separate isolated Community runs, including runner execution bound to the native proposal. No fresh browser or Enterprise run. |

## Acceptance criteria

| ID | Status | Observed scope |
| --- | --- | --- |
| P7-01 | PASS | Baseline ZIP verified and 234 preexisting tests rerun across six Python builds. The archive comparison protects prior acceptance evidence. |
| P7-02 | PASS | Project-local registry, event dispatcher, planner inputs and independent hook history exercised. |
| P7-03 | PASS | Catalog validates all 15 manifests and operation and rule references. |
| P7-04 | PASS | Deterministic ordering, asynchronous timeout isolation, deduplication and recursion guard tested. |
| P7-05 | PASS | Conditions, changed-file filters, versions, modes, capabilities and extension selection tested. |
| P7-06 | PASS | Actual Git staged and worktree data, new/deleted/renamed files and non-Git snapshots exercised. |
| P7-07 | PASS | Changed-file selection, scoped dependency impact, no-change validation and cache invalidation tested. |
| P7-08 | PASS | Twelve canonical quality gates declare their actual scope. |
| P7-09 | PASS | Required failures and missing evidence block admission. Optional tool issues stay visible as advisory findings. |
| P7-10 | PASS | Exact Odoo 20.0 source pin and previous access declaration dialects independently tested. |
| P7-11 | PASS | Wrong legacy access filename and invalid current schema detected on isolated copies. |
| P7-12 | PASS | XML and CSV parsers exercised with positive and negative controls. |
| P7-13 | PASS | ORM declaration checks and a missing compute dependency advisory tested. Runtime semantics require runtime evidence. |
| P7-14 | PASS | Manifest parsing, dependency resolution scope, referenced paths and local graph changes checked. |
| P7-15 | PASS | Built-in parsers, Git, Ruff, EOC validators and native test adapters exercised. Optional unavailable tools have separate outcomes. |
| P7-16 | PASS | Project-local request/results CLI, authoritative ledger, fixed operation library and true runtime exercised. |
| P7-17 | PASS | Unknown payload fields and unsupported operations rejected. Hosted QA used its read-only role. |
| P7-18 | PASS | Request tenant isolation, dedicated Compose and fresh database, pinned source, no published ports and owned resource reconciliation checked. |
| P7-19 | PASS | Result schema, project/run/stage/source/module/digest/approval checks and native test counts exercised. |
| P7-20 | PASS | Duplicate execution prevented by claim and authorization state. Interrupted claim is terminal and recoverable for cleanup. |
| P7-21 | PASS | Verified read-only native QA proposal, linked local request, independently reviewed result and completed QA workflow. |
| P7-22 | PASS | Clean Community install, dependency loading and actual named Odoo tests. |
| P7-23 | PASS | Upgrade on a populated disposable database and digest comparison of the six persisted assets. |
| P7-24 | PASS | Direct ordinary-user company isolation and company-related operations checked. |
| P7-25 | PASS | Four independent-transaction scenarios observed in each accepted runtime run. |
| P7-26 | PASS | Explicit isolated project installation and removal, real commit with staged content and pre-push callback input. |
| P7-27 | PASS | Existing Git hooks and existing custom hooks configuration preserved. |
| P7-28 | PASS | FAST, STANDARD, STRICT and additive organization inheritance exercised. |
| P7-29 | PASS | Failed deterministic review reopens scoped implementation, preserves the initial report and approval binding, rejects a stale review, then admits revalidation. |
| P7-30 | PASS | Git and ChatGPT adapters delivered. Native Codex discovery and callback protocol exercised. Trusted automatic host firing unexecuted. |
| P7-31 | PASS | A–Z scenarios executed. Fixture evidence is separate from real Odoo and native observations. |
| P7-32 | PASS | Operator workstation median/p95 latency, cache reuse, startup, allocation peak and one observed runtime sample. |
| P7-33 | PASS | All 293 tests, 59 previous evaluations and 26 Phase 7 scenarios on each of six installed CPython builds. |
| P7-34 | PASS | Repository validator checked structure and links. All baseline registries and the new hook registry validated. |
| P7-35 | PASS | CRC, safe member paths, complete inventory and clean-extracted bytes verified. The Python matrix used a clean extraction. |

## Evidence

- [Hook catalog, events, authoring and architecture](phase-7-hooks.md)
- [Quality gates, results and profiles](phase-7-quality.md)
- [Runner architecture, request/result schemas and Docker isolation](phase-7-runner.md)
- [Workflow admission, troubleshooting and bounded rework](phase-7-workflow.md)
- [Git, Codex and ChatGPT integration](phase-7-platforms.md)
- [Deterministic A–Z results](../evaluations/phase-7-results.json)
- [Benchmark observations](../evaluations/phase-7-benchmark.json)
- [Redacted runner observations](../evaluations/phase-7-runner-evidence.json)

## Native QA and Community runtime

The verified native Codex child proposed `verify_data_persistence` with STRICT coverage. The operator created a fresh request tied to that proposal and separately authorized the exact addon hash. The local runner verified 51,140 source blobs, ran all nine recorded steps, and removed its container, network and two volumes. An independent read-only Codex child reviewed the resulting digest without shell access. The first review was held when an operator-side discovery report appeared during the workspace snapshot interval. A separate review on stable inputs was then admitted. The QA workflow reached `COMPLETED`.

| Check | Result |
| --- | --- |
| Clean install | Nine named addon test methods, 11 framework tests, zero failures and errors |
| Same-version upgrade | Nine named addon methods, nine framework tests, zero failures and errors |
| Multi-company | Ordinary-user direct ORM coverage, selected-company behavior, foreign record denial and protected stored defaults |
| Concurrency | Four independently observed transaction races, including lifecycle and reference uniqueness |
| Data persistence | Six synthetic assets retained their pre-upgrade values and relationships |
| Technical verification | STRICT WARNING with 27 passing findings, six advisory Ruff findings, two optional tools not run and two checks outside scope, with zero blockers |
| Browser and Enterprise | NOT RUN in Phase 7. Earlier Phase 6.1 browser evidence remains available. |

The scoped QA discovery index covered 202 files in the Community base addon. The runtime source verification separately checked the full pinned executable source tree. See [native QA evidence](../evaluations/phase-7-native-qa-evidence.json) and the [native STRICT quality report](../evaluations/phase-7-native-quality-report.json).

## False positives and negative controls

The original accepted addon was checked without unsupported mandatory findings. In cloned copies, the legacy ACL filename, incorrect CSV schema, invalid XML and missing local XML identifier produced required failures. A missing dependency outside verified availability, unresolved compute dependency and missing multi-company restriction produced bounded static warnings. A deterministic source fixture with verified missing dependency produced a failure. The A–Z evaluation observed zero false positives in its three positive controls and zero false negatives in its 11 negative controls. These counts apply to those fixtures.

The live addon suite rejected invalid lifecycle transitions and duplicate references. The runner's offline negatives rejected failed or empty test results and missing or unequal populated upgrade snapshots. Provenance negatives rejected stale approval and changed module bytes. Modified addon code and destructive persistence mutations were not executed through Docker. See [quality regressions](../tests/test_phase_7_quality.py) and [runner regressions](../tests/test_phase_7_runner.py).

## Delivery verification and limits

- [Python matrix](../evaluations/phase-7-compatibility.json) records Python 3.11.15, 3.12.13, 3.13.16, 3.14.6, 3.14.8 and 3.14.10. Baseline retained 71 rules, 31 knowledge records, 48 skills, 18 agents, 20 commands, 14 workflows and 234 tests. The 24 prior Phase 6 scenario outputs were byte-identical.
- [Platform discovery](../evaluations/phase-7-platform-evidence.json) records native hook discovery, exact trust status and the callback protocol test. Automatic firing after native trust remains unexecuted.
- [Example FAIL report](../evaluations/phase-7-example-report.json) and its [SARIF export](../evaluations/phase-7-example-report.sarif) show a blocking syntax error in a synthetic addon.
- Runtime operations are verified at the documented Community revision. The advanced database and concurrency oracles target the exact reviewed addon. Other addons need separately reviewed runtime assertions. The optional linters are local tools. Missing tools are reported with their actual state.
- Full positive release readiness requires an admitted release approval and rollback contract. The offline gate preserves BLOCKED when this evidence is absent. Technical QA can complete independently.
- Release SHA-256, full tree, the created and modified file inventory, and extraction verification accompany the ZIP. Runtime state, private source, Enterprise code, credentials, databases and caches are omitted.
