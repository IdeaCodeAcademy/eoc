# Workflow state, recovery, and audit

A local project stores workflow state under `.eoc/workflows.sqlite3`. The
project identifier is derived from the resolved project root and matches the
source index identity. State files are private to the project. The loader
checks the database application identifier, schema version and project
identifier. It refuses symlinks, non-regular state files, files with multiple
hard links, and files that allow group or other access. Keep the database
and its SQLite sidecars outside distribution archives.

## State and transactions

The run snapshot pins the workflow version, plan, task inputs, observed
source and file fingerprints, and each stage's current state. The run state
summarizes the workflow. Stage states track individual executable or approval
steps. Neither represents the business completion states defined by the
Phase 5 task contract.

A write opens a SQLite `BEGIN IMMEDIATE` transaction. The executor checks
eligibility and writes the claim, attempt, and audit entries together. It runs
the adapter outside the transaction. Returning results must match the active
claim before one transaction commits the artifact, attempt outcome, transition,
and new snapshot. A failed write rolls back all of those changes. Dependent
stages wait for their required prerequisites to complete or follow an admitted
branch. Explicit operator amendments can reopen affected completed stages and
record the previous and new input hashes.

An idempotency key binds one request to one run. Repeating that request returns
the persisted run. Using the key with different task or scope data fails.
Without an explicit key, the workflow computes a request fingerprint. Use a
distinct key for an intentionally independent run of the same request.

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> READY
    PLANNED --> WAITING_APPROVAL
    READY --> RUNNING
    RUNNING --> WAITING_INPUT
    RUNNING --> BLOCKED: Claim expired or checks failed
    RUNNING --> RETRY_PENDING: Recognized bounded retry
    RUNNING --> FAILED
    RUNNING --> COMPLETED
    WAITING_INPUT --> COMPLETED: Valid manual result
    WAITING_APPROVAL --> APPROVED
    WAITING_APPROVAL --> REJECTED
    WAITING_APPROVAL --> CHANGES_REQUESTED
    CHANGES_REQUESTED --> READY: Explicit rework
    BLOCKED --> READY: Operator records reconciliation when required
    RETRY_PENDING --> RUNNING: Backoff and attempt checks
    READY --> CANCELLED: No active attempt
    PLANNED --> SKIPPED: Branch inactive
```

The diagram shows stage transitions used by common workflows. The executable
transition tables also handle run-level pause, resume, and invalidation.

## Approvals

An approval binds one project, run, stage, and action to the current task and
plan digests, source revision, relevant working-tree fingerprint, prerequisite
artifact hashes, and approval scope. Actor and timestamp are recorded in the
decision. The actor is a local label. The engine has no external identity
authentication and a decision cannot grant a capability unavailable from the
role, host, or policy.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: Operator grants scope
    PENDING --> REJECTED: Operator rejects
    PENDING --> CHANGES_REQUESTED: Operator requests rework
    APPROVED --> EXPIRED: Expiry reached
    APPROVED --> REVOKED: Operator revokes
    APPROVED --> SUPERSEDED: Operator supersedes
    APPROVED --> STALE: Bound inputs differ
    CHANGES_REQUESTED --> PENDING: Reworked artifact
    STALE --> PENDING: Fresh approval needed
    EXPIRED --> PENDING: Fresh approval needed
    REVOKED --> PENDING: Fresh approval needed
    SUPERSEDED --> PENDING: Fresh approval needed
```

Earlier approval attempts stay in history. A gate uses the latest decision
for its identity and compares the full binding against the current observations
before relying on it. When the necessary inputs differ, the workflow reopens the
affected gate and downstream stages. Prior artifacts stay available as
historical evidence.

## Recovery

Each running stage records a unique claim token and expiry. On resume, an
expired claim produces an interrupted attempt and a blocked stage. The engine
preserves uncertainty about what happened while the process was absent. An
operator reviews the actual outcome and records a reconciliation reason before
retrying an interrupted stage. The same attempt cannot accept a late result
once the claim no longer matches.

Retries respect the explicit retryable errors, attempt bounds, and backoff in the
pinned plan. Rejection stays terminal until an explicit operator amendment or
other admitted rework action. Cancellation requires inactive or reconciled
claims so a run cannot lose a pending outcome.

## Artifacts and history

An artifact records its schema version, local identifiers, stage, content digest,
source revision, generation method, timestamp, and evidence references. A hash
check detects altered stored content. A stage result or manual export identifies
its producing adapter and whether any actual execution occurred.

The chronological audit is ordered by committed sequence and records stage and
workflow transitions, actor labels, reasons, evidence references, and attempt
outcomes. The application appends history and keeps earlier artifacts rather
than replacing them. This local SQLite audit does not provide independent
tamper resistance. Portable output screens recognized credential, email and
machine-local path patterns. Review content before sharing it outside the project.

Use the [workflow CLI](workflow-adapters.md) and [Phase 6 performance report](../evaluations/phase-6-performance.md)
for examples and measured local overhead.

Run `python3 scripts/demonstrate_workflow_recovery.py` for a portable JSON
trace. It reopens a temporary SQLite ledger after injecting an expired read
claim, records explicit reconciliation, waits for a fixture approval and
resumes the synthetic run. The report includes all attempts, decisions and
stage artifacts for this example.
