# Odoo agent architecture

An EOC agent is a portable role with a narrow decision procedure and record
contract. The router recommends a role offline. An operator can give one role
to one authorized host session or inspect a team plan with approved handoffs.
Phase 5 records plans and evidence and supplies no runtime dispatcher.

```mermaid
flowchart TD
    Task[Task and observed target] --> Router[Deterministic role router]
    Registry[Agent metadata and explicit project extensions] --> Router
    Cap[Host tools, role scope, user authorization and policy] --> Router
    Skills[Phase 4 skill metadata and task matching] --> Router
    Source[Phase 3 authorized source index] --> Router
    Router --> Role[Selected AGENT.md]
    Router --> Plan[Ordered manual team plan]
    Cap --> Packet[Single-role budgeted context]
    Role --> Packet
    Source --> Packet
    Skills --> Packet
    Rules[Phase 1 rules] --> Packet
    Knowledge[Phase 2 evidence] --> Packet
    Plan --> Handoff[Versioned handoff and status validation]
    Handoff --> Packet
    Packet --> Host[Manual ChatGPT or Codex session]
```

## Role metadata and instruction contract

`agents/registry.yaml` lists canonical sidecars. Each `agent.yaml` holds the
stable `id`, display name, semantic agent revision, team, role, description,
Odoo version and edition scope, triggers, negative triggers, aliases, task and
stage hints, and source or code affinities. Required and optional skill names
refer to registered procedures. Rule IDs, knowledge IDs, evidence prerequisites,
verification checks, input/output shapes, responsibility limits and permitted
handoff targets are validated and remain visible to the host. `AGENT.md` is the
human-readable EOC procedure protected by the sidecar SHA-256 fingerprint.
[Registry schema](../configurations/agents.schema.json)

Context profiles set the amount of supporting evidence carried. Optional model
preferences `economical`, `balanced` and `advanced` express author intent.
They map to no provider, model name, cost guarantee or runtime entitlement.

## Responsibilities and evidence

A developer can propose implementation and unit tests. The reviewer reports
severity, location, evidence, consequence, correction and suggested regression.
QA reports criterion coverage and distinguishes proposed tests from executed
checks. The release role evaluates risk, remaining evidence, backup or rollback
readiness and approval prerequisites before making a recommendation.

A review record may describe the same AI session, a separate session, a separate
model, a human, or a deterministic validator. It needs a review evidence
identifier. The same-session role switch is recorded as such. A deterministic
check is recorded separately from a model or human review. A team plan gives
review stages `NOT RUN` provenance until evidence exists.

## Handoff and host boundaries

Team proposals expose predecessor artifacts, role verification, stop conditions
and approval requirements. A handoff may advance the task only after observed
scope, evidence and authorization are reconciled by the operator. The
[handoff contract](agent-handoff.md) separates handoff claims from permission.
The [task-state graph](task-status.md) separates completion from deployment.
[Capabilities](agent-capabilities.md) defines the checks EOC actually enforces.
