---
{
  "id": "EOC-AI-005",
  "title": "Keep context project-scoped and preserve local changes",
  "category": "ai",
  "severity": "high",
  "enforcement": "MUST",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "manual",
  "status": "active",
  "authority": "eoc",
  "evidence": "NOT_APPLICABLE",
  "layer": "safety",
  "global": true,
  "sources": [],
  "related": [
    "EOC-AI-006",
    "EOC-SEC-005"
  ]
}
---

# Keep context project-scoped and preserve local changes

## Purpose

Avoid cross-project disclosure and accidental overwrites.

## Applicability

Loading context, restoring handoffs, or editing existing repositories.

## Requirement

Read scoped instructions, a compact project and ticket record, and the affected files. Check existing changes before writing. Preserve unrelated work, redact restricted data, and scope each patch to the requested behavior.

## Rationale

A small focused patch is easier to review and avoids mixing one project's data with another.

## Compliant example

Identify existing modifications and apply a targeted extension while leaving the developer's other changes intact.

## Non-compliant example

Replace an entire modified file or feed customer records from a previous project into a new task.

## Exceptions

When changes overlap, inspect the conflicting intent and keep both where possible. Escalate only unresolved changes to behavior or authority.

## Verification procedure

Review repository status and the output diff. Confirm that the evidence and restored memory belong to the current project and ticket.

## Related rules

See `EOC-AI-006` and `EOC-SEC-005`.

## Source references

[Ticket memory contract](../../memory/README.md).

## Version applicability

All series and editions.
