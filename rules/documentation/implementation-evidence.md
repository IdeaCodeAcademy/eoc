---
{
  "id": "EOC-DOC-001",
  "title": "Keep maintainer documentation tied to observed behavior",
  "category": "documentation",
  "severity": "medium",
  "enforcement": "SHOULD",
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
  "layer": "general",
  "global": false,
  "sources": [],
  "related": [
    "EOC-AI-003"
  ]
}
---

# Keep maintainer documentation tied to observed behavior

## Purpose

Make configuration, rollout, and verification usable after the original implementation context is lost.

## Applicability

User, operator, and maintainer documentation for a behavior change.

## Requirement

Document prerequisites, edition or version scope, affected roles and records, and how to verify behavior. Record upgrade or rollback consequences and label unresolved runtime claims.

## Rationale

A generic setup guide may otherwise cause the wrong company, database, or version to be operated on.

## Compliant example

Describe the company setting and test scope for an approval change, including cases not yet run.

## Non-compliant example

Describe an untested migration as safe for every existing database.

## Exceptions

A short documentation-only fix needs only the detail relevant to its scope.

## Verification procedure

Compare the guide with the verified sources and claimed test results, then follow its steps in the appropriate test environment when available.

## Related rules

See `EOC-AI-003`.

## Source references

[EOC source discovery procedure](../../docs/source-discovery.md).

## Version applicability

All series and editions.
