# Phase 6.1 validation

## Offline execution and distribution

| Interpreter | Standard-library suite |
| --- | ---: |
| CPython 3.11.15 | 204/204 |
| CPython 3.12.13 | 204/204 |
| CPython 3.13.16 | 204/204 |
| CPython 3.14.6 | 204/204 |
| CPython 3.14.8 | 204/204 |
| CPython 3.14.10 | 204/204 |

The structural validator, 71 rules, 31 knowledge documents, 48 skills, 18 agents, 20 commands and 14 workflows passed. The 184-test baseline passed before edits. The 410-file Phase 6 archive remains the distribution baseline. The prior acceptance reports, existing test files, and Phase 6 A–X results match the accepted bytes.

Phase 6 A–X reran 24/24 with zero false completions in the 15 scenarios expected to remain incomplete. The deterministic rework script ran separately. The Codex role configuration discovery probe found all 18 canonical roles and made no model request. Final archive verification uses a clean extracted checkout and a separate clean addon extraction, compares both against their workspace bytes, verifies CRC and SHA-256, and runs the offline suite from the extracted repository. The separate addon matches the fixture hashes in the observed Odoo evidence. [A–X results](../evaluations/phase-6-results.json) · [Deterministic rework](phase-6-1-rework.md)

## Native measurements

| Role | Child elapsed (s) | Host-reported input tokens | Host-reported output tokens | Coordinator exit |
| --- | ---: | ---: | ---: | ---: |
| Business Analyst | 61.700 | 421,365 | 2,563 | 0 |
| Source Researcher | 16.182 | 37,563 | 859 | 124 |
| Architect | 19.222 | 38,451 | 1,039 | 0 |
| Backend Developer | 13.085 | 29,512 | 667 | 0 |
| Code Reviewer | 21.101 | 34,732 | 1,079 | 0 |
| QA Engineer | 16.661 | 29,604 | 875 | 0 |

Child duration and usage are reported by the host. Cached usage and coordinator-wide usage are available in the machine-readable evidence. The three stand-alone role probes shared a coordinator, so its exit code and duration describe the group. The native source child had completed before its coordinator timed out. The hosted call counts and EOC context units do not measure billing.

The persisted workflow took 393.319 seconds from creation to the approval request. That interval includes manual reconciliation and excludes the earlier Analyst probe. It reached design approval with 117,091 bytes of serialized ledger artifact content and a 225,280-byte SQLite database. The ledger created zero approval records. Completion time for the full approved development chain is unmeasured. The Phase 6 engine benchmark and detailed context-generation allocation, sizes and timings are reported separately. [Native execution evidence](../evaluations/phase-6-1-native.json) · [Workflow audit](../evaluations/phase-6-1-workflow-audit.json) · [Context and engine comparison](phase-6-1-context.md)

## Runtime execution

Eleven Odoo fixture methods passed on fresh installation and again on upgrade, at the exact verified Community source pin. Docker runtime was separate from offline tests and native model sessions. [Exact revision and commands](phase-6-1-module.md) · [Observed runtime results](../examples/phase-6-1-asset-register/runtime-evidence.json)
