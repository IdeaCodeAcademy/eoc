# Phase 6.1 native coordinator timeout recovery

## Observed Source Researcher timeout

The live Phase 6.1 run `run-3a10c1eb409d41e19c734aee6813c78e` kept the stage result from native child `01a277b0-0c89-7d31-bd38-76d5a43fe28f`. The local Codex index links it directly to coordinator `01a277ae-02c8-7630-85a7-e747a257bb04`. The scoped child rollout identifies the workspace, role, agent path `/root/asset_research`, and turn `01a277b0-0caa-75c0-8d63-9a5ba31bb120`. It records 37,563 input tokens and 859 output tokens for a completed hosted child turn.

| Observation | Retained evidence |
| --- | --- |
| Coordinator start | `2026-12-15T03:10:22.273646Z` |
| Child completion | `2026-12-15T03:12:52.201Z` |
| Coordinator timeout | Exit `124` after `160.027` seconds, approximately `2026-12-15T03:13:02.301Z` |
| Raw child result SHA-256 | `83cf9b8be1a4e14201e6b7be08e1d20cb389eddacabe91d360163a65b34cd1f9` |
| Parsed evidence file SHA-256 | `c1cb15aadd80e6f77df4ea93c56f8479fc05c48ae73bc0cd58d5d3150b922e99` |
| Original manual package input hash | `a7d879c0f11da5b1ba3313a0a211ea7994c6f81acaff40232ad68f8baf9de48d` |
| Ledger artifact | `art-ee2483662f26420da6b3416841504c2b`, SHA-256 `379e5d0d190d0be0ffe6f52353b2dcac6b2f387bcec2a041d8eb525a7510bf89` |

The read-only replay recomputed the raw and parsed digests and matched the child's parsed output to the saved handoff, evidence file, and ledger artifact. The child had finished about ten seconds before the parent timed out. The parent emitted no completed-turn event, so the exact cause of its outstanding wait remains unverified. An independent probe wrote `side-run.json` while the original request was open. The original operator checked the role definitions, task and workflow files and then admitted the child output manually. The new protocol preserves that decision and the archived evidence. It would keep an unreconciled workspace change blocked. [Original native report](../evaluations/phase-6-1-native.json) · [Original workflow audit](../evaluations/phase-6-1-workflow-audit.json)

## Recovery rules

1. Reserve one invocation for the exact pending manual package. The ledger records the project, run, stage, package ID and hash, input hash, role, direct agent path, and SHA-256 of the exact CLI stdin. The stdin itself includes the operation identity. An identical reservation and a conflicting second prompt both suppress another dispatch for that package.
2. Save the coordinator identity, CLI exit, end time and workspace integrity result against that reservation. A coordinator timeout records exit `124`; it does not record a child failure.
3. On reconciliation, look up that coordinator's direct children in the local Codex state index. Verify each rollout belongs to the dedicated workspace and that one direct child with the expected role and path owns one matching, completed hosted turn. Unavailable index rows, mismatched sessions, malformed output, missing tokens, multiple children, and multiple terminal events cannot grant admission.
4. Check the pending package and any stage-scoped evidence again. Commit the normal workflow result and a receipt in a single SQLite transaction. The receipt links the raw child text digest, the canonical parsed output digest, and the admitted ledger artifact digest. Every reconciliation decision remains auditable. Repeated reconciliation of an admitted attempt returns its existing artifact without appending a duplicate result.
5. Leave a running child unresolved. A later poll can admit its completion while the same input and package are current. A replaced package or changed fingerprint rejects the response as stale. No recovery action starts a child, advances a workflow after admission, or grants approval.

The protocol trusts the recorded local operator launch and the scoped Codex index and rollouts. Coordinator success alone cannot establish a completed child, and missing or incomplete host records leave the stage waiting for input. This does not provide independent cryptographic authentication of a host controlled by the operator.

## Local recovery command

Opt in to reservations on a future disposable hosted trial by adding `--enable-timeout-recovery` to the native evaluation command. The run metadata records `native_attempt_id`. Recover a recorded attempt using the same private workspace, run and stage. This path does not call Codex or consume hosted execution.

```bash
python3 scripts/evaluate_phase_6_1_native.py --workspace "$WORKSPACE" \
  --recover-attempt "$RUN_ID" research "$ATTEMPT_ID"
```

The original run predates reservations and remains on its historical manual admission path. Offline regression fixtures cover a completed child, a still-running child, missing proof, duplicate output and concurrent recovery, late completion, stale input and files, mismatched workflow identity, an unverified workspace change, scoped index lookup, and an opt-in runner timeout. They exercise the real local SQLite transaction and use a fake subprocess and host events. [Native trial setup](phase-6-1-native.md) · [Regression tests](../tests/test_native_recovery.py)
