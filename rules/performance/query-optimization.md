---
{
  "id": "EOC-PERF-002",
  "title": "Measure ORM query changes on representative workloads",
  "category": "performance",
  "severity": "medium",
  "enforcement": "SHOULD",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "runtime",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/de/developer/reference/backend/performance.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1452-L1477",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.search_fetch"
    }
  ],
  "related": [
    "EOC-PERF-001",
    "EOC-PERF-004"
  ],
  "paths": [
    "**/models/**",
    "**/report/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Measure ORM query changes on representative workloads

## Purpose

Optimize the database work that drives latency without changing selection or access behavior.

## Applicability

Slow model methods, dashboards, reports, and searches affected by domains or record restrictions.

## Requirement

Measure query count and elapsed work under a representative user and data shape. Push supported predicates into the domain, fetch the fields the operation actually consumes, and compare plans or timings before adopting a different lookup.

## Rationale

A smaller query count can still be slower if a combined query introduces expensive joins or sorts. User and company domains can materially change the plan.

## Compliant example

Profile the same open-order dashboard under a buyer role before and after narrowing the domain, using the same filters, data, and cache conditions.

## Non-compliant example

Declare that a dashboard is faster solely because several statements were combined.

## Exceptions

For trivial lookups, a focused review can justify a change without benchmarking. Keep performance claims unmeasured until there is runtime evidence.

## Verification procedure

On an authorized disposable database, compare equivalent results, query count, and repeatable latency. Record the dataset scale and profiler settings.

## Related rules

See `EOC-PERF-001`, `EOC-PERF-004`.

## Source references

[Odoo 20.0 performance reference](https://www.odoo.com/documentation/20.0/de/developer/reference/backend/performance.html). [Pinned Odoo 20.0 Community source for `BaseModel.search_fetch`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1452-L1477).

## Version applicability

This rule uses the Odoo 20.0 profiler and ORM reference. Verify tooling and effective domains on the target build.
