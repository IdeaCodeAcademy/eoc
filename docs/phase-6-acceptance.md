# Phase 6 acceptance

Phase 6 adds 20 commands, 14 declarative workflows and a local executor with
project-isolated state. The baseline on branch `20.0` passed all 158 earlier
tests, 15 skill scenarios and 20 agent scenarios. The six prior acceptance
reports and all prior test files were compared byte-for-byte against the accepted
Phase 5 archive. Prior evaluation results also match the baseline outputs.

| ID | Result | Executed evidence |
| --- | --- | --- |
| P6-01 | PASS | Prior reports and test files preserved. Catalogs and earlier evaluation suites rechecked. |
| P6-02 | PASS | Command definitions, references and invocation actions validated. |
| P6-03 | PASS | Exactly 20 canonical commands. |
| P6-04 | PASS | Workflow registry resolves canonical and explicitly selected project definitions. |
| P6-05 | PASS | Exactly 14 built-in workflows. One synthetic extension also validates. |
| P6-06 | PASS | Schema and loader cover invalid definitions, unknown references and dependency cycles. |
| P6-07 | PASS | Dynamic intent routing, explicit workflow selection and Myanmar requirement routing exercised. |
| P6-08 | PASS | Configuration-only and custom-development paths tested with explicit selection reasons. |
| P6-09 | PASS | Workflow and stage transitions validated. The evaluation replay checked 24/24 histories. |
| P6-10 | PASS | Project-scoped SQLite logs, atomic rollback and competing claims covered. |
| P6-11 | PASS | Reopened a local ledger with an injected expired claim. The engine required explicit reconciliation before retry. |
| P6-12 | PASS | Repeated input and idempotency keys protected against duplicate execution. |
| P6-13 | PASS | Eight gated fixtures verified waiting, approval, rejection or rework outcomes. |
| P6-14 | PASS | Changed file fingerprints, stale binding and expired-decision tests covered. |
| P6-15 | PASS | Effective capability and policy evaluation blocked unauthorized operations before dispatch. |
| P6-16 | PASS | Allowlisted local operations reused earlier phase tooling. The Community run produced static discovery, gap and impact results. |
| P6-17 | PASS | Manual export, waiting state, identity-bound result import and resume exercised. Hosted ChatGPT execution was outside this check. |
| P6-18 | PASS | Dry-run results labeled `SIMULATED` and kept separate from deterministic or operator-provided evidence. |
| P6-19 | PASS | Codex adapter boundary, isolated preflight and supported CLI metadata verified. Native model invocation has its own result below. |
| P6-20 | PASS | Project, stage, revision and artifact integrity checks and Phase 5 handoff validation exercised. |
| P6-21 | PASS | Retryable failures, delayed retry and exhaustion tested without replaying a rejected operation. |
| P6-22 | PASS | Pause, resume and cancellation transitions verified through the local engine. |
| P6-23 | PASS | Portable stage results, content digests, provenance and integrity checks tested. |
| P6-24 | PASS | Chronological event, approval and attempt exports exercised, with historical artifacts retained. |
| P6-25 | PASS | Stage packages include role context, relevant predecessor references, approval requirements and the output contract. |
| P6-26 | PASS | Budget overflow blocks a stage. Benchmark includes both emitted and overflow contexts. |
| P6-27 | PASS | Pinned Community workflow stopped at `WAITING_APPROVAL`. QA and release drafts stay clearly separate from admitted stages. |
| P6-28 | PASS | Fixed A–X evaluation passed 24/24 with zero false completions across 15 expected non-completion cases. |
| P6-29 | PASS | Local initialization, planning, SQLite, approval, handoff, resume, stage context, audit and storage metrics recorded. |
| P6-30 | PASS | All 184 tests passed from the clean extraction on each Python version below. |
| P6-31 | PASS | Structural documentation validator, registry checks and representative command examples passed. |
| P6-32 | PASS | ZIP checksum and CRC verified. Extracted files match the workspace bytes and clean-copy validation passed. |

## Python matrix

| CPython | Automated tests | Catalog validation | Offline evaluations |
| --- | ---: | --- | --- |
| 3.11.15 | 184/184 | PASS | 15 skills, 20 agents, 24 workflows |
| 3.12.13 | 184/184 | PASS | 15 skills, 20 agents, 24 workflows |
| 3.13.16 | 184/184 | PASS | 15 skills, 20 agents, 24 workflows |
| 3.14.8 | 184/184 | PASS | 15 skills, 20 agents, 24 workflows |

The checks cover 71 rules, 31 knowledge documents, 48 canonical skills,
18 agents, 20 commands and 14 workflows. Phase 6 evaluation output records
whether an artifact exists. The actual run-specific artifact IDs and timestamps
are carried by separate audit exports.

## Execution evidence and limits

| Scope | Result | Evidence status |
| --- | --- | --- |
| Structural validation | PASS | Registry schema checks, 184 tests per Python version and clean ZIP extraction. |
| Deterministic local execution | PASS | Authorized pinned Community source operations completed at revision `3cd2912ec1fd23193316157c1fa0001226b5cda0`. |
| Synthetic execution | PASS | Isolated approval, rejection, stale scope, retry and interruption fixtures. |
| Manual adapter | PASS | Bound analyst and architect artifacts were imported. Import validates structure and provenance fields. |
| Live ChatGPT agent execution | NOT RUN | Instructions and import contracts were tested locally with supplied artifacts. |
| Native Codex invocation | BLOCKED | CLI `0.166.0` and ChatGPT sign-in were observed. Stage-level native invocation authorization was unavailable. No model turn was issued. |
| Hosted model execution | NOT RUN | No hosted request or provider response was used in validation. |
| Odoo runtime verification | NOT RUN | Controlled runtime tests, permissions and release approval remain pending. |
| Company B preservation and release | BLOCKED | Current behavior and comparative runtime evidence were unavailable. No Odoo configuration was applied. |

Local actor labels are unauthenticated and the SQLite log does not provide
independent tamper resistance. The executor writes artifacts and private local
state. Proposed Odoo source changes stay proposals in Phase 6. Context sizes
are UTF-8 byte-based estimates. The repository was kept local and work stopped
at Phase 6.

See the [workflow architecture](workflow-architecture.md), [adapter matrix](workflow-adapters.md),
[Community investigation](phase-6-community.md), [A–X evaluation](../evaluations/phase-6.md),
[recorded outcomes](../evaluations/phase-6-results.json), and [benchmark](../evaluations/phase-6-performance.md).
