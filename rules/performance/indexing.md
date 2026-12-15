---
{
  "id": "EOC-PERF-004",
  "title": "Add database indexes for demonstrated access patterns",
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
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py#L150-L177",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/table_objects.py",
      "symbol": "Index"
    },
    {
      "url": "https://www.postgresql.org/docs/current/using-explain.html"
    }
  ],
  "related": [
    "EOC-PERF-002",
    "EOC-MIG-001"
  ],
  "paths": [
    "**/models/**",
    "**/migrations/**",
    "**/upgrades/**"
  ],
  "extensions": [
    ".py",
    ".sql"
  ]
}
---

# Add database indexes for demonstrated access patterns

## Purpose

Use indexes that improve relevant searches while controlling storage, write, and upgrade cost.

## Applicability

New or changed indexes on stored fields and evidence-backed optimization proposals.

## Requirement

Compare the target query's filters, join keys, sort order, data distribution, and existing indexes. Add the smallest index that serves the workload and assess build cost and later write overhead.

## Rationale

The database must maintain every index during relevant changes. An index chosen without considering selectivity or column order can add cost without helping the intended query.

## Compliant example

Use a representative disposable data set to evaluate a composite index for the company and date access pattern used by a frequent report.

## Non-compliant example

Index every stored field to anticipate queries that may never exist.

## Exceptions

A uniqueness constraint may require an index for correctness regardless of a read-performance baseline. Review migration and existing duplicate data.

## Verification procedure

Inspect the target declarations and existing indexes. Compare the relevant query plans on an authorized representative database, and document index size and write or upgrade costs.

## Related rules

See `EOC-PERF-002`, `EOC-MIG-001`.

## Source references

[Odoo 20.0 ORM reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html). [Pinned Odoo 20.0 Community source for `Index`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py#L150-L177). [PostgreSQL query plan guide](https://www.postgresql.org/docs/current/using-explain.html).

## Version applicability

The Odoo examples refer to 20.0 `Index`. Verify PostgreSQL capabilities and operational constraints on the actual deployment.
