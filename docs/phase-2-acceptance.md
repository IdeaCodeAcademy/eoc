# Phase 2 acceptance report

Phase 2 implements the offline knowledge engine and portable context builder.
The [Phase 0](phase-acceptance.md) and [Phase 1](phase-1-acceptance.md) acceptance
reports remain the records of those deliveries.

## Baseline before changes

The inspected workspace was the existing `20.0` checkout with the accepted
Phase 0 and Phase 1 working files. The existing repository validator and rule
validator passed. The rule summary contained 71 rules with 55 VERIFIED and
16 NOT_APPLICABLE. All 26 existing automated tests and `git diff --check`
passed. No baseline discrepancy was found.

## Scope and evidence

- [Knowledge coverage](knowledge-coverage.md) reports 31 entries, including
  30 VERIFIED Community documents and one UNVERIFIED Enterprise advisory.
- [Source revision evidence](knowledge-evidence.md) records the exact
  unchanged Phase 1 public Community baseline.
- [Reproducible scenarios](../evaluations/phase-2.md) record expected and
  observed deterministic retrieval and context outcomes.
- Odoo runtime, browser behavior, actual database install/upgrade, and
  hosted model evaluations are **NOT RUN**. The advisory does not constitute
  verified Enterprise implementation evidence.

## Acceptance matrix

| Criterion | Status | Evidence |
| --- | --- | --- |
| P2-01 · Phase 0 and Phase 1 preserved | PASS | Accepted reports, original test files and Phase 1 rule catalog compared byte-for-byte; baseline validators and original tests rerun. |
| P2-02 · Knowledge schema | PASS | JSON Schema published; positive and invalid front matter cases exercised with the offline runtime validator. |
| P2-03 · Knowledge registry | PASS | 31 entries and 59 coverage topics validated without errors. |
| P2-04 · Technical knowledge available | PASS | 22 technical entries backed by pinned Community source across core, backend, frontend, security, and testing. |
| P2-05 · Functional knowledge available | PASS | All eight priority workflows documented against public Community source. The coverage matrix identifies other planned and blocked topics. |
| P2-06 · Evidence tracking | PASS | 30 VERIFIED and one UNVERIFIED document; 68 verified claims and one unverified claim, independently classified from freshness. |
| P2-07 · Version and edition filtering | PASS | Compatible target, unsupported series, and unavailable Enterprise evidence cases exercised. |
| P2-08 · Cross-reference validation | PASS | Dangling targets and dependency cycles rejected; reciprocal related links accepted; CLI explorer exercised. |
| P2-09 · Offline search | PASS | Exact technical identifiers, English lexical queries, curated Myanmar alias, and ranking exercised without network from the engine. |
| P2-10 · FTS5 fallback | PASS | Forced fallback and FTS5 produced identical ranked output for the measured example; backend-parity tests passed. |
| P2-11 · Index rebuild | PASS | Fresh build, incremental insert/update, deletion, and rebuild exercised on disposable test indexes. |
| P2-12 · Stale evidence detection | PASS | Synthetic source override flagged revalidation and preserved the historical revision and verification. |
| P2-13 · Knowledge CLI | PASS | Nine actions and their JSON results exercised by CLI tests. |
| P2-14 · Context builder | PASS | The 8,000-unit example selected the amount approval knowledge, its sources, and applicable rules. Markdown, JSON and text exercised. |
| P2-15 · Budget enforcement | PASS | Measured final output is within budget on all three formats. Tiny budget returned exit 3, explicit OVERFLOW and no usable partial packet. |
| P2-16 · Mandatory rules preserved | PASS | Full bodies compared with the rule catalog; all applicable globals included; incompatible claim evidence screened. |
| P2-17 · ChatGPT/Codex adapters | PASS | Manual import, local CLI, source gaps, stale handling, and model-neutral prompt templates documented. Hosted execution NOT RUN. |
| P2-18 · Practical evaluation scenarios | PASS | All ten deterministic A–J scenarios exercised. AI-model evaluation NOT RUN. |
| P2-19 · Automated regression | PASS | All 56 tests passed on each of four supported Python versions available locally. |
| P2-20 · Documentation and ZIP integrity | PASS | Relative Markdown links checked. The 175-file archive passed integrity and byte comparison; a clean extraction passed all three validators, tests, search parity, and context reproduction. |

## Validation environments

| CPython on macOS arm64 | Repository, rule, and knowledge validators | Automated suite |
| --- | --- | --- |
| 3.11.15 | PASS | 56 passed |
| 3.12.13 | PASS | 56 passed |
| 3.13.16 | PASS | 56 passed |
| 3.14.8 | PASS | 56 passed |

The suite includes the 26 original tests. The archive uses the existing
distribution boundary: Git metadata, the two owner-local legacy notes,
generated indexes, and private project data are excluded.

## Actual local demonstrations

- `knowledge search "purchase approval" --version 20.0 --edition community --limit 1`
  returned `EOC-KB-PUR-002`, VERIFIED/CURRENT, score 708. The curated alias
  `ဝယ်ယူမှု အတည်ပြုချက်` returned the same first result.
- The Markdown example for `context build` selected `EOC-KB-PUR-002` and
  11 mandatory rules, with 6,298 estimated units against a budget of 8,000.
- Index and local search measurements appear in [the search guide](knowledge-search.md).

The delivered content and features are scoped to Phase 2. Actual Enterprise
implementation, project access and workflows, and broader content coverage
remain visible as gaps in [the topic matrix](knowledge-coverage.md).
