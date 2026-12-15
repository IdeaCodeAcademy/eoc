---
{
  "id": "EOC-COM-001",
  "title": "Keep changes traceable and proportionate",
  "category": "common",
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
  "layer": "general",
  "global": false,
  "sources": [],
  "related": [
    "EOC-COM-004",
    "EOC-AI-002"
  ]
}
---

# Keep changes traceable and proportionate

## Purpose

Make a change small enough to review and trace back to the behavior that the user requested.

## Applicability

Features, defects, migrations, configuration changes, and cleanup that touches existing project files.

## Requirement

Map each intended behavior change to an acceptance criterion. Inspect the current diff before editing and preserve unrelated work. Reuse an existing supported solution where the evidence covers the criteria. Give behavior changes and independent refactors separate review scopes.

## Rationale

A smaller, traceable patch limits regression risk and helps the reviewer compare the requirement with the observed effects.

## Compliant example

For a purchase approval defect, reproduce the failing boundary, adjust the verified comparison, and verify nearby amounts and roles. Keep unrelated pending work in the workspace.

## Non-compliant example

Rewrite the purchasing flow and reformat unrelated addons while adjusting a single approval threshold.

## Exceptions

A required migration or shared invariant can span multiple components. Explain the dependency between affected changes and plan a rollback.

## Verification procedure

Compare the diff with the acceptance criteria and the baseline changes. Review additional files for a direct behavioral, test, or compatibility dependency.

## Related rules

See `EOC-COM-004`, `EOC-AI-002`.

## Source references

- [EOC contribution scope](../../CONTRIBUTING.md).
- [EOC discovery procedure](../../docs/source-discovery.md).

## Version applicability

Applies to all supported series and both editions.
