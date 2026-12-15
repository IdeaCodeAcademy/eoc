# Phase 6 workflow evaluation

The [fixed scenario catalog](phase-6-scenarios.json) records inputs, expected workflow stages and roles, capabilities, approvals, intended state, evidence, and forbidden behavior. The [runner](../scripts/evaluate_workflows.py) prints the expected and actual outcome for every scenario and fails when a check fails.

```sh
python scripts/evaluate_workflows.py
```

Each case uses a separate temporary project and SQLite ledger. Case C runs the real local index and analysis against a synthetic source checkout. Manual cases import structured fixture answers. Case R injects two adapter failures and advances the test clock for the retry window while exercising the SQLite retry transitions. The remaining dry-run cases use the synthetic adapter and test operator decisions. Runtime tests and hosted agent invocation were `NOT RUN`.

| Measure | Observed |
| --- | --- |
| Scenarios passed | 24/24 |
| Planned workflow, ordered stages, roles, capabilities and gates matched | 24/24 |
| Stage audit replay and dependency enforcement passed | 24/24 |
| Approval prerequisite enforcement passed | 8/8 cases with gates |
| Interrupted recovery and retry exhaustion passed | 2/2 |
| Duplicate request and resume prevention passed | 1/1 |
| Handoff and cross-project result validation passed | 2/2 |
| Usable manual package and budget overflow handling passed | 2/2 |
| False workflow completion | 0/15 cases expected to remain waiting, blocked, rejected or cancelled |

## Observed results

| Case | Observed |
| --- | --- |
| A · Configuration only | `WAITING_APPROVAL`. Implementation and code review were skipped. |
| B · Custom development | `COMPLETED` after an explicit fixture design approval. Stage execution was simulated. |
| C · Existing feature discovery | `COMPLETED`. The current temporary source index returned the purchase model trace with static evidence. |
| D · Bug fixing | `WAITING_APPROVAL` after diagnosis. No fix attempt started. |
| E · Code review | `COMPLETED` after bound manual fixture import and deterministic report. |
| F · Test generation | `WAITING_INPUT` with a QA package and execution explicitly `NOT RUN`. |
| G · Documentation only | `COMPLETED` after a scoped manual fixture import and deterministic report. |
| H · Migration assessment | `COMPLETED` using simulated migration stages and locally recorded artifact provenance. |
| I · Approval granted | `COMPLETED` after an explicit approval record permitted the dependent simulated fix. |
| J · Approval rejected | `REJECTED`. The blocked fix had zero attempts. |
| K · Changes requested | `CHANGES_REQUESTED`. The submitted diagnosis was invalidated for rework. |
| L · Stale approval | `WAITING_APPROVAL` after a changed relevant file invalidated the earlier gating scope. |
| M · Missing source evidence | `BLOCKED` with `SOURCE_INDEX_MISSING`. |
| N · Missing execution adapter | `BLOCKED` with `ADAPTER_UNAVAILABLE`. |
| O · Denied capability | `BLOCKED` with `CAPABILITY_DENIED`. No QA attempt started. |
| P · Interrupted recovery | `COMPLETED` after an expired lease, explicit recovery action, and a second attempt. |
| Q · Duplicate request | `COMPLETED` under one run ID with a single attempt per stage. |
| R · Retry exhaustion | `BLOCKED` with `RETRY_EXHAUSTED` after two injected failures. |
| S · Cancellation | `CANCELLED` with no later attempt. |
| T · Context overflow | `BLOCKED` with `CONTEXT_OVERFLOW` and no manual package. |
| U · Invalid handoff | `BLOCKED` with `INVALID_HANDOFF` from an allowlisted stage in a validated workflow extension. |
| V · Cross-project artifact | `WAITING_INPUT`. The mismatched project ID was rejected. |
| W · Myanmar requirement | `COMPLETED` for the simulated requirement workflow. The Business Analyst was selected by a curated match. |
| X · Missing release tests | `BLOCKED` with `RELEASE_EVIDENCE_MISSING`. Production readiness remains `UNVERIFIED`. |

The first run identified a routing tie for case W. A Burmese phrase was added to the requirement workflow, preserving the expected workflow. Case X was initially defined to pause for acknowledgement. The release evidence check now blocks before acknowledgement when recorded test evidence is missing, so the fixture records the stricter `BLOCKED` state and blocker code.
