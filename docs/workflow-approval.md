# Human approval and scoped decisions

A workflow binds a decision to the exact project, run, gate, requested action,
requirement and plan digests, predecessor artifact hashes, source revision,
working-tree fingerprint, operating mode and environment scope. The actor
label and timestamp are recorded separately. Review the gate and the
predecessor artifacts before using `approve`. The approval is checked again
when work resumes. Task and agent text cannot create a decision.

```mermaid
stateDiagram-v2
    [*] --> WAITING_APPROVAL
    WAITING_APPROVAL --> APPROVED: operator approves matching scope
    WAITING_APPROVAL --> REJECTED: operator rejects
    WAITING_APPROVAL --> CHANGES_REQUESTED: operator requests bounded rework
    CHANGES_REQUESTED --> WAITING_APPROVAL: revised prerequisites arrive
    APPROVED --> WAITING_APPROVAL: expired or superseded scope, revocation, material change
    APPROVED --> [*]: admitted downstream progression
    REJECTED --> [*]: blocked outcome with retained evidence
```

Expiration may be set on approval with `--expires-at` and a future ISO 8601
UTC value. `expire`, `revoke` and `supersede` retain the old approval and
require a new decision. Explicit changes to requirements or the workflow
plan invalidate affected stages and approvals. Declared file scopes narrow
which downstream stages are invalidated when only a known file changes.
If the configured Phase 3 source index changes or becomes unavailable, the
applicable source stage must re-establish its evidence before progression.
Refer to the recorded audit history for the reason and affected artifacts.

An operator label such as `reviewer-local` is a claim by the local caller. It
is not authenticated identity, a segregation-of-duties system or tamper-proof
signing. A local approval cannot add a missing host tool or override project
policy, source boundaries or a prohibited operation. Release and deployment
approval remain independent of this local design approval.
