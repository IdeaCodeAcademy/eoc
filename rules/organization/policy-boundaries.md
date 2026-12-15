---
{
  "id": "EOC-ORG-001",
  "title": "Apply organization policy only within its approved scope",
  "category": "organization",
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
    "EOC-AI-007"
  ]
}
---

# Apply organization policy only within its approved scope

## Purpose

Allow organization customization without hiding conflicting policies or weakening controls.

## Applicability

Organizations and projects that add local rules or request exceptions.

## Requirement

Require an explicit policy owner, scope, rationale, and a record of affected rule IDs. Keep organization policies distinct from upstream requirements. Changes to applicable mandatory safety rules require policy maintenance with the responsible owner and cannot be waived through a selector exception.

## Rationale

A rule recorded for one project or environment can be unsafe if copied into another.

## Compliant example

Apply an approved review requirement to Company A's project and record its scope and policy owner.

## Non-compliant example

Infer a global waiver from a ticket comment or local convention.

## Exceptions

A registered scoped exception may settle a non-protected conflict under the documented policy.

## Verification procedure

Review the registered policy, named scope and owner, conflict report, and applicable protected rules.

## Related rules

See `EOC-AI-007`.

## Source references

[Organization customization guide](../../docs/rule-customization.md).

## Version applicability

All series and editions. This entry documents EOC's customization contract.
