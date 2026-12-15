# Phase 6.1 deterministic rework and recovery

Run the evaluation from the repository root. The script uses temporary project directories, each with its own workflow ledger. The recorded run retains both unit test outputs, the correction diff, and the handoff verdict after those directories closed. [Evaluation script](../scripts/evaluate_phase_6_1_rework.py) · [Observed results](../evaluations/phase-6-1-rework-observed.json)

```sh
python scripts/evaluate_phase_6_1_rework.py > phase-6-1-rework-evidence.json
python -m unittest discover -s tests -p test_phase_6_1_rework.py
```

## Observed regression and correction

The fixture initially permits a retired asset to return to active. An isolated standard-library Python process executed two cases. The valid transitions passed and `test_retired_cannot_reactivate` failed with `AssertionError: ValueError not raised` and exit code 1.

The deterministic reviewer recorded a high-severity finding against `fixture-original/asset.py`, symbol `transition`. A retired item could be returned to active use. The finding cited the failed check and proposed removing `active` from the retired state's allowed targets. The test harness recorded `CHANGES_REQUESTED` through the approval API using the fixture operator label. The reworked review retained a pointer to the original failure and reached the approval gate again.

The harness then recorded a scoped fixture approval, and the workflow persisted a Code Reviewer to Backend Developer handoff. Validation matched the project, exact series and edition, and working-tree fingerprint. The developer package contained a reference to the review artifact, and the generator independently checked the referenced artifact's identity and SHA-256 before applying the one-line change to a separate copy.

QA ran both cases again against the copy with the same test SHA-256. Both passed and the command exited 0. The workflow ledger retained the original failed observations. The runner also verified that the original source hash was unchanged.

| Item | Observed |
| --- | --- |
| Validation provenance | Deterministic validation with a fixed local test command |
| Successful bounded rework | One admitted round, ending in `COMPLETED` |
| Exhaustion control | Two admitted rounds. A further request returned `BLOCKED / REWORK_EXHAUSTED` before the developer stage ran. |
| Evidence retained | Original command result and normalized runner output, finding, validated handoff, correction diff and unchanged-test rerun |
| Native agent and Odoo runtime for this fixture | `NOT RUN` |

## Recovery checks

| Case | Observed |
| --- | --- |
| Expired approval | With an injected future comparison time, the persisted gate returned to `WAITING_APPROVAL` and the developer had zero attempts. |
| Missing artifact before ordinary execution | `BLOCKED / INVALID_HANDOFF`. The dependent stage had zero attempts and the original record remained in the ledger. |
| Missing artifact before or after an approval decision | `BLOCKED / INVALID_HANDOFF`. Approval dispatch and downstream execution remained blocked. |
| Stale handoff | Phase 5 reported a conflicting observed revision. The workflow stage returned `BLOCKED / INVALID_HANDOFF`. |
| Invalid agent-shaped result | The offline manual import rejected the payload. The run stayed `WAITING_INPUT` with the original package. |
| Invalid native output fixtures | Offline contract validation rejected duplicate JSON fields, unsupported fields and an empty result. |
| Phase 6 A–X rerun | 24/24 passed, including capability denial, context overflow, approval rejection, interruption and recovery, duplicate resume, retry exhaustion and cancellation. False completion was 0/15. |

The missing-artifact check changes only the fixture ledger's prerequisite pointer. The approval path previously raised a validation exception before saving the block. It now records `INVALID_HANDOFF` durably before dispatch. The test clock and missing references are controlled inputs, and the workflow still uses its ordinary SQLite transitions and evidence checks.
