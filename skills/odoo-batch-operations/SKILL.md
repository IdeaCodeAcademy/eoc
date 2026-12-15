---
name: odoo-batch-operations
description: "Design recordset-friendly Odoo batch operations that reduce repeated work while preserving per-record outcomes."
---

# Preserve Odoo recordset behavior in batches

## Scope

Use when an operation loops over many records, repeats lookups, or needs bounded work. Keep business transaction ownership explicit.

## Inputs and source discovery

Identify the caller, target model, existing method and inheritance, and typical batch size. Read the exact ORM contract and determine whether work depends on company, user, computed fields or unique side effects.

## Procedure

1. Gather inputs and group only records that share the relevant scope and values. Preserve recordset prefetch and use supported bulk operations or grouped aggregates where compatible.
2. Separate expensive data collection from per-record in-memory mapping. Keep stable ordering where the caller relies on it.
3. Bound long-running work and preserve atomic behavior or the approved retry boundary. Check empty input, one record, mixed companies, failures and repeated delivery.
4. Measure representative query growth and verify the approved business result before replacing the existing behavior.

## Example

For a fictional vendor review, gather open-order counts by vendor in one grouped retrieval, then map counts to the original authorized vendor records.

## Deliverable and verification

Return batching strategy, group/transaction scope, equivalent side effects and tests. Record query or memory comparisons only when measured.

## Stop and recover

When company grouping or callers have incompatible transactional effects, split by verified scope or retain single-record behavior for the affected case.

## References

- [EOC-PERF-001](../../rules/performance/batch-operations.md).
- [EOC-PERF-003](../../rules/performance/caching.md).
- [EOC-PERF-005](../../rules/performance/memory-usage.md).
- [EOC-ODO-005](../../rules/odoo/orm.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-KB-CACHE-001](../../knowledge/core/cache/prefetch-batch.md).
- [EOC-KB-ORM-002](../../knowledge/core/orm/recordsets-crud.md).
