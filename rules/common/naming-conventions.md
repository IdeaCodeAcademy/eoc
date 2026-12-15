---
{
  "id": "EOC-COM-003",
  "title": "Use durable names for models, fields, and external IDs",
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
    "EOC-ODO-004",
    "EOC-FE-001"
  ],
  "extensions": [
    ".py",
    ".xml",
    ".csv"
  ]
}
---

# Use durable names for models, fields, and external IDs

## Purpose

Preserve references across installations and upgrades while making identifiers explain the business role.

## Applicability

Technical model names, fields, methods, XML IDs, actions, resource references, and migrations.

## Requirement

Name new identifiers in English and follow the project conventions. Reference data records through a verified stable external ID. Plan a migration or compatibility path before renaming an identifier used by installed data or downstream addons. Avoid hardcoded database record IDs.

## Rationale

Database sequences differ between installations. Stable names and migrated identifiers let existing views, data, and integrations continue to resolve references.

## Compliant example

Resolve the project-owned `example_purchase.approval_policy_standard` external ID after verifying its declaration and dependency.

## Non-compliant example

Treat record ID `42` as the standard approval policy in every database or rename the existing external ID without migrating references.

## Exceptions

A transient record ID taken from a validated operation can identify that one record. It remains runtime data and requires normal validity and authorization checks.

## Verification procedure

Search declarations and references to each affected technical name. Verify stable identifiers and owning modules. Test install and upgrade on different data sets when an existing identifier changes.

## Related rules

See `EOC-ODO-004`, `EOC-FE-001`.

## Source references

- [EOC project conventions](../../AGENTS.md).

## Version applicability

Applies to all supported series and both editions.
