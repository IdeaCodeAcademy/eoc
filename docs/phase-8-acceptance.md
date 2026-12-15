# Phase 8 engineering acceptance

Scope is the model-independent memory and controlled learning engine on branch `20.0`. **Production release remains BLOCKED.** The release and rollback evidence admission contract is still missing. No design approval, release permission, production action, publication or subsequent phase is implied by these results.

## Audit before editing

The original 582 files matched the Phase 7 ZIP byte-for-byte. Its SHA-256 was `45d1b7947b7ed559b576081ed8e0210c41a6906a9f7a2484a106c3cccba63e37`. Reviewed the original instructions, specifications, prior phase reports, catalogs, discovery, context, workflow, local SQLite infrastructure, hooks, quality and controlled runner. Confirmed 71 rules, 31 knowledge documents, 48 skills, 18 agents, 20 commands, 14 workflows, 25 internal events, 15 hooks and 12 quality gates. The six installed builds each passed 293 existing tests, the repository and seven catalog validators, and 85 deterministic evaluations (15 + 20 + 24 + 26). Phase 6 output matched the original report byte-for-byte. Local role and skill discovery and offline recovery and rework checks also completed.

### Installation count reconciliation

The [final Phase 6.1 report](phase-6-1-final-runtime.md) and [Phase 7 runner](../evaluations/phase-7-runner-evidence.json) agree. Clean installation ran nine named addon methods within an aggregate of eleven. Upgrade had nine named and nine total. The nine install method names were compared directly and match exactly. The [redacted installation evidence](../evaluations/phase-6-1-final-runtime/cc82dac6af54/clean-install-tests.txt) identifies `WebSuite.test_unit_desktop` and `MobileWebSuite.test_unit_mobile` in the earlier aggregate. Phase 7 retains addon names and aggregate counts only. The addon digest is unchanged. The apparent discrepancy compares different counting scopes. No observed evidence supports lost addon coverage, a fixture change or removal of tests. These are historical observations. No new Odoo install or upgrade ran for Phase 8.

### Ruff advisories

Rechecked the prior isolated addon with `ruff check --isolated --no-cache --output-format concise`. The [six file-level advisories](phase-7-acceptance.md) expand to eight diagnostics. Four F401 findings concern addon registration imports in the package, models and tests. B018 concerns the literal manifest. Two I001 findings concern import ordering in the model initializer and test file. RUF012 concerns the mutable `_rec_names_search` list. Blind fixes could remove Odoo registration imports or alter the reviewed fixture. The accepted addon remains unchanged. These findings are advisory and separate from the release blocker. Earlier Apps-description warnings remain recorded.

## Acceptance by area

| Area | Result | Evidence and limits |
| --- | --- | --- |
| A. Offline memory engine | PASS | Local SQLite persistence, fallback, scoped retrieval, recovery, import and export exercised. |
| B. Learning and approval | PASS | Fresh evidence, opt-in observers, manual review, separate activation and negative trust tests. Only disposable copies used for lifecycle simulations. |
| C. Agent and workflow integration | PASS | All 18 roles exercised offline. Two real local workflow plans reached the manual design boundary. Static checks and bounded contexts completed. |
| D. Privacy and project isolation | PASS | Synthetic secrets, unauthorized scopes, database copies, changed permissions, corrupted backup and history, import and deletion tested. OS-account trust and incomplete detection of free-text personal data remain limitations. |
| E. Actual native agent evaluation | PARTIAL | One hosted QA invocation completed and identified the legacy access declaration. No paired native accuracy trial, full-role run or Docker runtime was performed. Exact child input was not independently observable. |

## Criteria

| ID | Result | Verification |
| --- | --- | --- |
| P8-01 | PASS | Baseline checks, protected historical evidence and regression suite |
| P8-02 | PASS | [Architecture and data flow](phase-8-architecture.md) |
| P8-03 | PASS | [Schema](../configurations/memory.schema.json), runtime contract and negative fixtures |
| P8-04 | PASS | Required fields checked for all 15 registered types |
| P8-05 | PASS | Persistence, migration, rollback, concurrency, integrity and index recovery |
| P8-06 | PASS | [Lifecycle replay](../evaluations/phase-8-lifecycle.json) and invalid transitions |
| P8-07 | PASS | [Collector](phase-8-learning.md) and opt-in behavior |
| P8-08 | PASS | Review required before approval. Activation separately checks evidence. |
| P8-09 | PASS | Scenario H, rejected copied store, task, session, repository and role tests |
| P8-10 | PASS | Scenario W, separate authorization and rewritten organization candidate |
| P8-11 | PASS | Scenario E and edition and source revision controls |
| P8-12 | PASS | Scenario C, normalized errors and direct signature matches |
| P8-13 | PASS | Scenario D, solution and regression reference |
| P8-14 | PASS | Scenario B, decision ID, alternatives and scope |
| P8-15 | PASS | Scenarios I and S, repeated evidence and repeated bundle |
| P8-16 | PASS | Scenario G, competing scopes and updated requirement tests |
| P8-17 | PASS | Scenario F, changed method, rule, knowledge and deadline tests |
| P8-18 | PASS | Scenario O, fresh observations require a new review |
| P8-19 | PASS | [18-role map and live context tests](phase-8-retrieval.md) |
| P8-20 | PASS | Skill evidence, ranking and module architecture procedure |
| P8-21 | PASS | Workflow opt-in, staged handoff and approval isolation |
| P8-22 | PASS | Hook observer, duplicate handling and post-commit boundary |
| P8-23 | PASS | Gate failures, successful correction and synthetic controlled QA evidence |
| P8-24 | PASS | [Purchase context replay](../evaluations/phase-8-purchase-context.json) at 7,983, 7,984, 8,000 and 16,000 units |
| P8-25 | PASS | Synthetic privacy checks and inert untrusted context rendering |
| P8-26 | PASS | [JSON and Markdown transfer](phase-8-operations.md), preview and provenance |
| P8-27 | PASS | Scenario Q, deletion confirmation, history removal and backup refusal |
| P8-28 | PASS | [Checkpoint example](phase-8-checkpoints.md), changed files and blocked resume |
| P8-29 | PASS | [Six historical candidates](../examples/phase-8-incidents/README.md) and six related first results |
| P8-30 | PASS | [Module design comparison](phase-8-demonstration.md) and static gate controls |
| P8-31 | PASS | [26 scenario results](phase-8-evaluation.md) and twelve labeled retrieval probes |
| P8-32 | PASS | [Six benchmark runs](phase-8-performance.md) and separate Phase 7 baseline |
| P8-33 | PASS | 355 automated tests including 293 previous tests and 62 new ones, across all six installed CPython builds |
| P8-34 | PASS | Scaffold validator, links for all nine Phase 8 guides, example validation and reproducible transfer replay |
| P8-35 | PASS | Clean extraction, CRC, member bytes, protected baseline and six-build regression matrix |

## Python compatibility and distribution

Each row is one clean-extraction run. The [compatibility report](../evaluations/phase-8-compatibility.json) includes the before-edit baseline, validator exit codes and offline discovery. The separate delivery receipt identifies the final ZIP by its digest and repeats the clean checks after this report is included. Totals count distinct checks per build. Scenarios can reuse test methods.

| CPython | Tests | Evaluations P4 / P5 / P6 / P7 / P8 | Validators | Result |
| --- | --- | --- | --- | --- |
| 3.11.15 | 355/355 | 15 / 20 / 24 / 26 / 26 | 8/8 | PASS |
| 3.12.13 | 355/355 | 15 / 20 / 24 / 26 / 26 | 8/8 | PASS |
| 3.13.16 | 355/355 | 15 / 20 / 24 / 26 / 26 | 8/8 | PASS |
| 3.14.6 | 355/355 | 15 / 20 / 24 / 26 / 26 | 8/8 | PASS |
| 3.14.8 | 355/355 | 15 / 20 / 24 / 26 / 26 | 8/8 | PASS |
| 3.14.10 | 355/355 | 15 / 20 / 24 / 26 / 26 | 8/8 | PASS |

The archive preserves all 144 historical files under tests, evaluations and phase-specific reports. It excludes local prompts, private runtime directories, backups, caches, credentials and source checkouts. The previously published redacted Phase 6.1 test evidence remains in place. The new demonstrations contain sanitized facts and example inputs only. Ruff checks passed for new Python files. This is not a repository-wide lint clearance.

## Reproduction and limits

Run from a clean extracted repository. The offline commands below use only Python's standard library.

```sh
python3 -B scripts/validate_repository.py
python3 -B -m unittest discover -s tests -q
python3 -B scripts/evaluate_phase_8.py
python3 -B scripts/demonstrate_memory_lifecycle.py
```

The Phase 8 scenarios use named regression tests, so these totals overlap. The separate retrieval probes measure labeled matches, not AI accuracy. The [recorded QA observation](../evaluations/phase-8-native-qa.json) is a single hosted evaluation outside the offline suite. Native skill discovery omitted 203 skills, yet the selected QA role completed. No comparative model-quality claim is justified. The sparse Community source index had 34 diagnostics. Enterprise source, customer records, organizational authentication infrastructure and live deployment are outside the verified scope. Same-account writers remain trusted. See [operations and retention](phase-8-operations.md) for scope, privacy and deletion boundaries.
