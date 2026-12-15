---
name: odoo-deprecated-api
description: "Verify whether an Odoo API is supported, deprecated, or removed on the actual target and identify a tested replacement."
---

# Verify Odoo API lifecycle and replacement

## Scope

Use when a warning, release boundary or missing symbol may require replacing an interface. A lookup by name alone does not establish deprecation.

## Inputs and source discovery

Require the questionable interface, calling sites and exact source/target revisions. Read relevant versioned documentation and pinned declarations for old and candidate interfaces. Check signature, behavior, authentication and transaction assumptions relevant to those callers.

## Procedure

1. Classify the interface as supported, deprecated, removed or unresolved for each target. Record source and documentation evidence independently.
2. Compare the supported replacement against affected clients and adapters, including errors, scope and data shape. Decide whether phased compatibility is needed.
3. Define acceptance cases that test old callers as appropriate and exercise the replacement under a controlled known target.

## Example

For a fictional external Odoo integration, distinguish migration of a legacy service from the rules for other controller routes using the old-looking transport name. Follow the target's documented migration note.

## Deliverable and verification

Return the versioned lifecycle, references, impacted callers, replacement and compatibility check. Dates or cloud rollout notes require their own verification.

## Stop and recover

When target availability or licensing is unverified, provide a conditional replacement and a check, with no compatibility or release claim.

## References

- [EOC-MIG-003](../../rules/migration/deprecated-apis.md).
- [EOC-MIG-002](../../rules/migration/backward-compatibility.md).
- [EOC-AI-004](../../rules/ai/hallucination-prevention.md).
- [EOC-KB-ORM-002](../../knowledge/core/orm/recordsets-crud.md).
- [EOC-KB-BE-003](../../knowledge/backend/controllers/request-boundary.md).
