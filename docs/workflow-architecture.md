# Local workflow architecture

Phase 6 connects the command and workflow definitions to an in-process local
executor and a project-bound SQLite ledger. Each request advances eligible
stages until it needs an operator, evidence, capability or retry. Reopening
the selected project reads the same run. There is no scheduler service.

```mermaid
flowchart LR
  User[Operator] --> CLI[Commands and workflows CLI]
  CLI --> Plan[Validated workflow definition and immutable run plan]
  Agents[Phase 5 agent router and declarations] --> Plan
  Plan --> Execute[Stage admission and bounded executor]
  SQLite[Project-local SQLite run, attempts, approvals, artifacts and audit] <--> Execute
  Execute --> Gate[Human approval and capability gates]
  Gate --> Local[Allowlisted deterministic adapter]
  Gate --> Manual[Manual package and validated result import]
  Gate --> Dry[Synthetic fixture executor]
  Gate --> Native[Codex capability boundary]
  Rules[Rules, knowledge, skills, authorized source and previous handoff] --> Context[Stage context budget]
  Context --> Manual
  Local --> SQLite
  Manual --> SQLite
  Dry --> SQLite
```

## Operating modes

| Mode | Behavior |
| --- | --- |
| `plan` | Produce a declarative plan. `workflows plan` does not open the database. A `run --mode plan` records a plan for later inspection without granting execution. |
| `dry-run` | Use a portable task explicitly marked `synthetic: true`. Stage results are `SIMULATED`. Human gates still pause the run. |
| `manual` | Run admitted static local operations and generate a portable package for agent stages. A validated manual import is required to advance that stage. |
| `supervised` | Default. Run registered operations after prerequisites and effective permissions are checked. Pause at approval and human-result boundaries. |
| `automatic` | Advance admitted local and artifact-generation stages within the same bounds. Missing permissions and required approvals stop progression. |

An explicit adapter request is honored only where its capability and mode
are supported. Native execution uses a separate admission boundary. Real
modes never adopt synthetic results. Operator-supplied task text and agent
outputs do not grant tools or approvals.

## Stage types and execution boundaries

Local stages dispatch identifiers from a closed registry. A workflow cannot
supply shell commands or executable expressions. Source reads use authorized
Phase 3 project configuration and a current scoped index. Agent stages
select one Phase 5 role and assemble an evidence-scoped package. Approval
stages bind the action, task, plan, relevant hashes, revision, scope and expiry
before allowing dependent work. Config-only decisions can omit developer
stages while keeping an agreed approval checkpoint and QA plan. Static
source evidence alone does not decide business fit.

Stage results are scoped artifacts. Each artifact carries project, workflow
run and stage identity, generation method, timestamp and a SHA-256 of its
portable content. The ledger stores the inputs and every attempt. Previous
evidence is checked before dispatch and Phase 5 handoff validation is applied
where allowed by the declared roles. Phase 6 has no registered operation for
applying proposed source patches, committing or pushing, modifying a
production database, releasing or transmitting external messages.

See [command syntax](workflow-cli.md), [workflow authoring](workflow-authoring.md),
[approval lifecycle](workflow-approval.md), and [adapter and context guide](workflow-adapters.md).
