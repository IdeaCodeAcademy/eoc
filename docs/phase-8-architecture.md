# Phase 8 memory architecture

EOC retains reviewed experience in a local SQLite store. A lesson describes a previous observation. It cannot confer authority, decide a requirement or satisfy a current quality check. Every provider uses the same bounded data contract. Learning consists of capture, review, retrieval and a new verification when the evidence changes. The engine makes no network calls or changes to model weights.

## Data flow

```mermaid
flowchart LR
  O[Operator drafts] --> V[Validate and screen]
  W[Workflow, hook, gate and runner ledgers] --> C[Opt-in collector]
  C --> V
  I[Sanitized exchange] --> V
  V --> D[Project SQLite candidates]
  D --> H[Human review and activation]
  H --> R[Revisions and lexical indexes]
  P[Host grants and project policy] --> A[Scope and target checks]
  R --> A
  S[Phase 3 index and catalog fingerprints] --> F[Freshness and conflicts]
  A --> F
  F --> Q[Deterministic ranking]
  Q --> B[Optional bounded memory]
  M[Mandatory rules, source, skills, role and handoff] --> B
  B --> T[ChatGPT, Codex or other host]
  W --> K[Checkpoint]
  K --> X[Recheck before resume]
```

[Collection](phase-8-learning.md) consumes committed evidence. [Session continuity](phase-8-checkpoints.md) keeps a run reference and a concise snapshot. A checkpoint is never automatically inserted as reusable guidance. [Retrieval](phase-8-retrieval.md) verifies the references again on each operation. A missing optional store cannot supply evidence. For constrained builds the base packet must fit independently.

## Schema and registry

The [JSON Schema](../configurations/memory.schema.json) root describes an input and `#/$defs/record` describes a saved row. [The Python registry](../eoc/memory_schema.py) defines the 15 types and validates meaning, field limits, input shape and potentially sensitive values without a dependency on a schema package. The store additionally verifies identifiers, ownership and evidence. The on-disk SQLite schema version is independent of the submission version.

| Type | Required detail beyond common fields | How to use it |
| --- | --- | --- |
| `organization_memory` | rationale | Sanitized shared guidance promoted by an authorized operator |
| `project_memory` | rationale | One project's conventions |
| `agent_memory` | agents, rationale | Guidance bound to one owning role |
| `architecture_decision` | decision_id, business_context, technical_context, alternatives, resolution, rationale, tradeoffs, consequences | Recheck business constraints before proposing a competing design |
| `engineering_lesson` | problem, resolution | Reproducible observation with limited applicability |
| `error_pattern` | error_category, exception_type, root_cause | Compare a normalized signature and the affected code |
| `verified_solution` | problem, resolution, regression_test | Reproduce an earlier correction under the current target |
| `review_finding` | problem | Focus review on a recurring omission |
| `regression_case` | problem, resolution, regression_test | Identify a check worth repeating |
| `performance_finding` | problem, resolution | Compare linked workload measurements |
| `migration_lesson` | problem, resolution | Review compatibility during an upgrade |
| `developer_preference` | rationale | Confirmed preference subordinate to current policy |
| `business_rule` | business_context, rationale | Recheck a scoped requirement with its owner |
| `session_checkpoint` | next_action | Reviewed session-scoped note, separate from the workflow journal |
| `rejected_approach` | problem, rationale | Reconsider assumptions before repeating a rejected design |

All submissions have a type, title, summary, explicit Odoo series and editions, and 1–24 evidence references. Scope defaults to project. Optional links include modules, models, fields, methods, rules, knowledge, workflows, gates, skills, agents, file paths, stages, aliases and task types. Text is Unicode-normalized, single-line and bounded. Error messages are consumed only to produce a digest. Prefer a short sanitized exception description, targeted identifiers and a regression reference. Volatile database labels, timestamps, paths and record numbers are normalized before hashing. Two different failures can normalize to the same key. Check the historical cause and method against live evidence.

Local metadata includes a generated ID, path-derived project hash, repository identity, subject, origin, source pin when supplied, observed fingerprints, content hash, occurrence count, UTC creation and update times, verification date, review and expiry dates, confidence basis and operator decision. A superseded entry names its replacement. A decision binds the reviewer, time, reason and content digest. Supplying these trust fields on input fails.

## State and evidence

```mermaid
stateDiagram-v2
  [*] --> CANDIDATE
  CANDIDATE --> PENDING_REVIEW: review
  PENDING_REVIEW --> APPROVED: human approval
  APPROVED --> ACTIVE: activate after checks
  CANDIDATE --> REJECTED
  PENDING_REVIEW --> REJECTED
  APPROVED --> REJECTED
  ACTIVE --> STALE: evidence drift
  APPROVED --> STALE: drift or restore
  ACTIVE --> CONFLICTED: competing resolution or policy
  APPROVED --> CONFLICTED
  CONFLICTED --> REJECTED
  CONFLICTED --> APPROVED: chosen replacement
  CONFLICTED --> SUPERSEDED
  ACTIVE --> SUPERSEDED
  STALE --> SUPERSEDED
  APPROVED --> SUPERSEDED
  STALE --> PENDING_REVIEW: changed evidence
  CONFLICTED --> PENDING_REVIEW: changed evidence
  ACTIVE --> PENDING_REVIEW: changed evidence
  APPROVED --> PENDING_REVIEW: changed evidence
  SUPERSEDED --> ARCHIVED
  REJECTED --> ARCHIVED
  ARCHIVED --> [*]
```

Any non-archived record can be archived. A confirmed deletion is a separate operation. The transition table in [the store](../eoc/memory_store.py) is authoritative. Approval attests to an operator's review of the referenced facts. Verification is an independent field. Freshness is computed at read time, and can be `CURRENT`, `STALE` or `UNKNOWN`. Only an active, verified, content-bound approval with current proof and no applicable conflict is usable. Review deadlines and expiration take effect even without running a maintenance command.

[Evidence resolution](../eoc/memory_evidence.py) accepts these references.

| Origin | Reference and coverage |
| --- | --- |
| `catalog` | Portable path inside this EOC checkout. Registry links separately bind the referenced rule, knowledge, agent, skill, gate or workflow. |
| `project` | Visible authorized path inside the project. The store hashes the file without copying its contents. |
| `source` | Configured source name followed by a relative file. A supplied discovery configuration also binds indexed module and method matches by source, path, fingerprint and available signature. |
| `ledger` | A local workflow, quality, hook, runner or checkpoint reference rechecked through its owner. |

Metadata tags alone do not prove that an API exists. Supply a reference to the current source or a scanned project and inspect the discovered declarations. Missing authority or unavailable evidence excludes a record. A changed file can invalidate multiple symbols in that file. Unrelated, independently referenced files remain eligible. A new target pin requires a separate candidate. Rule or knowledge changes are detected through the referenced artifact, without interpreting arbitrary natural language as a formal policy.

## Persistence and duplicate handling

[SQLite storage](../eoc/memory_database.py) uses a project binding, a single-writer transaction, read snapshots, full synchronization and private files. Initialization migrates version 1 data into version 2 lexical indexes. FTS5 and the token table index the same normalized terms. A build without FTS5 creates a fallback index. The same scorer runs for both. A store has one canonical payload per ID, an ordered revision journal, an audit trail and derived indexes. The application validates row checksums, scope bindings, topics, search terms and history. Hashes detect corruption but cannot authenticate a writer with the same operating system permissions.

A normalized identity retains scope, applicability, source identifiers and lesson content. Reference material is tracked separately. A repeat with distinct provenance increments priority, preserves the earlier decision and records an occurrence digest. Replaying identical evidence leaves the count unchanged. A shared decision ID, topic, error signature or normalized title locates related cases. Similar records remain separate. Conflicting resolutions for overlapping versions and editions are excluded. Across visible scopes, that exclusion applies only to the reader seeing both records. A private decision cannot change a public record's stored state. See [the operator guide](phase-8-operations.md) for resolution, privacy and retention.
