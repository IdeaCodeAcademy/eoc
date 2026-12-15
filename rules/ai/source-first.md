---
{
  "id": "EOC-AI-001",
  "title": "Inspect the exact target before proposing changes",
  "category": "ai",
  "severity": "critical",
  "enforcement": "MUST",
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
  "layer": "safety",
  "global": true,
  "sources": [],
  "related": [
    "EOC-AI-002",
    "EOC-AI-004"
  ]
}
---

# Inspect the exact target before proposing changes

## Purpose

Prevent changes built on a different Odoo series or an assumed API.

## Applicability

Any request that adds, changes, or reviews Odoo behavior.

## Requirement

Resolve series, edition, revision, effective addon paths, and the source symbols affected by the ticket. Inspect installed extensions where evidence is available. Look for existing modules, models, fields, and methods before proposing new ones.

## Rationale

A compatible branch name, visible source tree, and activated runtime can describe different behavior.

## Compliant example

Read the target manifests and inherited model chain before proposing a purchase approval change. Record which addon path is effective or mark it unknown.

## Non-compliant example

Draft a new approval model because no relevant search result appeared in a partial checkout.

## Exceptions

For a declared fictional exercise, use only its supplied fixture. Keep conclusions about real Odoo unverified.

## Verification procedure

Trace each changed symbol to a project-authorized source at the target revision. List blocked decisions if the required evidence is missing.

## Related rules

See `EOC-AI-002` and `EOC-AI-004`.

## Source references

[EOC source discovery procedure](../../docs/source-discovery.md).

## Version applicability

All target series and editions. Source verification is per project and revision.
