---
{
  "id": "EOC-AI-002",
  "title": "Prefer existing functionality and settings",
  "category": "ai",
  "severity": "high",
  "enforcement": "SHOULD",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "source",
  "status": "active",
  "authority": "eoc",
  "evidence": "NOT_APPLICABLE",
  "layer": "general",
  "global": false,
  "sources": [],
  "related": [
    "EOC-AI-001",
    "EOC-ODO-007"
  ]
}
---

# Prefer existing functionality and settings

## Purpose

Reduce extra code and avoid parallel implementations of the same business rule.

## Applicability

A feature request, migration, or replacement that might overlap existing behavior.

## Requirement

Compare standard settings first, then reuse verified business logic from installed or compatible addons. Prefer a supported extension point over a core edit. Create a model or field only after documenting the gap and checking for existing equivalents.

## Rationale

Reuse keeps approvals, permissions, invoices, and upgrades aligned with the original flow.

## Compliant example

Compare native purchase approval against amount equality and company scope. Extend only the uncovered authorization requirement.

## Non-compliant example

Add a second approval state machine before inspecting target configuration and inherited methods.

## Exceptions

A distinct regulatory or operational model can justify separate data and behavior. Record the requirement, dependencies, and migration consequences.

## Verification procedure

Map each criterion to configuration, existing behavior, a supported extension, or an explicit evidence gap.

## Related rules

See `EOC-AI-001` and `EOC-ODO-007`.

## Source references

[EOC discovery classifications](../../docs/source-discovery.md).

## Version applicability

All series and editions. A configuration decision still needs target evidence.
