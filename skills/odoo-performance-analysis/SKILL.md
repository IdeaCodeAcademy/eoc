---
name: odoo-performance-analysis
description: "Diagnose measurable Odoo latency, query, batching, recomputation, or memory problems before recommending optimization."
---

# Measure and isolate an Odoo performance bottleneck

## Scope

Use for measurable latency, timeouts, query growth, increasing memory or excessive recomputation. For a correctness-only computed field change, begin with field design.

## Inputs and source discovery

Collect the exact slow operation, relevant users and companies, dataset size and expected behavior. Check the target source index, compute dependencies, ORM loop and override candidates. Obtain redacted timings, counts and memory from a controlled authorized run if available.

## Procedure

1. Establish an equivalent baseline with version, action, cardinality, caches and measurement method. Record elapsed distribution, query count and memory where applicable.
2. Find repeated access, prefetch fragmentation, recompute volume, stale queries, nonselective domains or large materialized result sets. Separate hypotheses from profiler observations.
3. Change one bottleneck condition per experiment. Recheck values, permission-sensitive results and side effects under the same workload.
4. Compare before and after using the same settings and dataset. Report measured changes only when results were observed.

## Example

For a slow stored total on purchase orders, inspect dependency fan-out and measure recompute and query counts across one order and a batch before choosing storage, grouping, or lookup changes.

## Deliverable and verification

Return workload, baseline, traced hotspot, hypotheses, proposed change, equivalence tests and actual comparable metrics if executed.

## Stop and recover

Without a controlled baseline, report static risks and a minimal instrumentation plan. Keep performance impact unmeasured.

## References

- [EOC-PERF-001](../../rules/performance/batch-operations.md).
- [EOC-PERF-002](../../rules/performance/query-optimization.md).
- [EOC-PERF-003](../../rules/performance/caching.md).
- [EOC-PERF-004](../../rules/performance/indexing.md).
- [EOC-PERF-005](../../rules/performance/memory-usage.md).
- [EOC-ODO-008](../../rules/odoo/computed-fields.md).
- [EOC-KB-CACHE-001](../../knowledge/core/cache/prefetch-batch.md).
- [EOC-KB-FIELD-001](../../knowledge/core/fields/computed-fields.md).
