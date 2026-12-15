---
name: odoo-upgrade-analysis
description: "Assess Odoo upgrade readiness through data continuity, dependency changes, a disposable rehearsal, and recovery planning."
---

# Assess and rehearse an Odoo upgrade

## Scope

Use to decide whether existing Odoo data and relationships can survive an intended update. Source porting and upgrade readiness are separate decisions.

## Inputs and source discovery

Require prior and target revisions, installed modules when known, schema/data invariants, sanitized or controlled test baseline, and ownership of backup and rollback. Inspect manifest versions, dependency order, migration scripts and models referencing changed data.

## Procedure

1. Map critical records, XML IDs, relationships and workflows that must survive. Define observable pre/post checks and decide what missing or invalid data should do.
2. Separate a clean install from an update rehearsal. Verify the actual disposable target, recoverable backup and versioned upgrade phase before any authorized execution.
3. Compare row counts, data invariants, access and key workflows. Record failures, irreversibility, rollback evidence and remaining business approvals.

## Example

For a fictional field normalization, rehearse with missing and duplicate prior values, verify constraints after update and check references from a dependent addon.

## Deliverable and verification

Return a readiness table with checks, commands actually executed, observed results, residual risk and recovery decision. Preserve `NOT RUN` for rehearsal that did not occur.

## Stop and recover

If approved test isolation, prior data, restore evidence, or human authorization is missing, keep the production outcome unresolved and continue source-only analysis.

## References

- [EOC-MIG-001](../../rules/migration/upgrade-safety.md).
- [EOC-MIG-002](../../rules/migration/backward-compatibility.md).
- [EOC-DB-001](../../rules/database/data-integrity.md).
- [EOC-TEST-004](../../rules/testing/test-data.md).
- [EOC-AI-007](../../rules/ai/human-approval.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-TX-001](../../knowledge/core/transactions/boundaries.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
