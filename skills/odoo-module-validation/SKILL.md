---
name: odoo-module-validation
description: "Validate an Odoo addon through structural checks, clean installation, and supported upgrades in a disposable environment."
---

# Validate install and update behavior

## Scope

Use to verify addon structure, clean installation, and an update from a supported prior state. Production deployment requires a separate operation and authorization.

## Inputs and source discovery

Require addon technical name, exact version and revision, ordered addon roots, and a disposable service/database when runtime validation is requested. Inspect `source modules`, `source dependencies`, imports, manifest data and diagnostics.

## Procedure

1. Verify dependency declarations, file load order, referenced IDs, security files and tests using the actual paths.
2. Plan separate runs for a clean install and an update of a representative sanitized prior state. Verify service, database, dependencies and module before executing any authorized command.
3. Verify test discovery, exit status, module state, data continuity and smoke scenarios. Scope backups and rollback for any real upgrade plan.

## Example

For a synthetic addon that adds a required reference, verify both the clean schema and an update with existing records that need a deliberate value.

## Deliverable and verification

Return a target matrix with structural, install, update, and smoke results. Distinguish proposed, generated, executed, observed `PASS`/`FAIL`, `BLOCKED`, and `NOT RUN`.

## Stop and recover

If the installed baseline, backups, authorization, or isolation cannot be verified, stop runtime work and report the structural evidence independently.

## References

- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-TEST-002](../../rules/testing/integration-testing.md).
- [EOC-MIG-001](../../rules/migration/upgrade-safety.md).
- [EOC-DB-001](../../rules/database/data-integrity.md).
- [EOC-TEST-004](../../rules/testing/test-data.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
