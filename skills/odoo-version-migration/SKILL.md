---
name: odoo-version-migration
description: "Plan an Odoo addon port by comparing source and target series, APIs, data, UI, and security contracts."
---

# Plan a source-to-target addon migration

## Scope

Use to move an addon between Odoo versions or editions. Use upgrade analysis for the deployment, data rehearsal and recovery decision.

## Inputs and source discovery

Require both exact revisions and editions, addon and dependency inventories, supported data baseline and acceptance criteria. Check source and target independently. Verify the actual manifest, models, API callers, views, security and assets rather than assuming an older example still applies.

## Procedure

1. Make a change inventory by API, dependencies, stored data, integration, views, access and tests. Record the target replacement and affected callers for each incompatible interface.
2. Separate changes needed for a clean install from updates needed for existing databases. Check stable identifiers, stored values, versioned migration scripts and downstream modules.
3. Propose an ordered minimal port and acceptance cases for installation and upgrade. Rehearse only on an authorized disposable database and compare prior data and workflow outcomes.

## Example

For a port to Odoo 20.0, inspect the actual target access declarations and manifest rather than transplanting a previous series' file layout.

## Deliverable and verification

Return a port matrix with source/target evidence, blocked items, migration and rollback considerations, and observed or planned checks. Keep deprecation claims scoped to series and revision.

## Stop and recover

If either revision, a licensed dependency, or upgrade data baseline is unavailable, keep that part conditional and complete independent analysis.

## References

- [EOC-MIG-001](../../rules/migration/upgrade-safety.md).
- [EOC-MIG-002](../../rules/migration/backward-compatibility.md).
- [EOC-MIG-003](../../rules/migration/deprecated-apis.md).
- [EOC-V20-001](../../rules/versions/20.0/access-declarations.md).
- [EOC-DB-001](../../rules/database/data-integrity.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-SEC-001](../../knowledge/security/access-rights/access-domains.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
