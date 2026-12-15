---
name: odoo-query-optimization
description: "Improve a specific Odoo ORM or database query after measuring it with the relevant domain, permissions, and cardinality."
---

# Improve a measured query

## Scope

Use for an identified ORM lookup, aggregate, or SQL plan bottleneck. Use performance analysis first if the slow operation has not been isolated.

## Inputs and source discovery

Get the sanitized query shape, target implementation, applicable domain, active user/company, data scale and baseline. Trace the ORM caller and applied access declarations. Use authorized disposable profiling data.

## Procedure

1. Compare the query count and the cost of the expensive operation. Verify input selectivity, ordering, joins, output shape, and cache conditions.
2. Prefer ORM filtering, aggregate, fetch, or grouping changes before considering direct SQL. Preserve access and company semantics and comparable results.
3. Assess proposed indexes against existing indexes, write load and upgrade impact. Compare comparable plans and results using the same dataset.
4. Record elapsed and query measurements after the change; keep a result-parity check for denied records and alternate user/company scopes.

## Example

In a synthetic purchase dashboard, compare a grouped count against repeated lookups and verify the result remains scoped to the authorized companies.

## Deliverable and verification

Deliver before/after plans and measured results when executed, equivalent result checks, and a decision about any proposed index or query change.

## Stop and recover

If the generated domain, workload, or safe test target is unavailable, return a focused measurement plan. Keep throughput and latency improvements unverified.

## References

- [EOC-PERF-002](../../rules/performance/query-optimization.md).
- [EOC-PERF-003](../../rules/performance/caching.md).
- [EOC-PERF-004](../../rules/performance/indexing.md).
- [EOC-DB-002](../../rules/database/sql-usage.md).
- [EOC-SEC-002](../../rules/security/record-rules.md).
- [EOC-KB-CACHE-001](../../knowledge/core/cache/prefetch-batch.md).
- [EOC-KB-ORM-002](../../knowledge/core/orm/recordsets-crud.md).
