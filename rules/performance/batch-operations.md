---
{
  "id": "EOC-PERF-001",
  "title": "Batch repetitive ORM operations",
  "category": "performance",
  "severity": "high",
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
  "authority": "official_odoo",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/de/developer/reference/backend/performance.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L4090-L4115",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.create"
    }
  ],
  "related": [
    "EOC-PERF-002",
    "EOC-PERF-005"
  ],
  "paths": [
    "**/models/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Batch repetitive ORM operations

## Purpose

Reduce avoidable database round trips when one business action handles many records.

## Applicability

Bulk creation, recordset methods, computed fields that perform lookups, and batch jobs.

## Requirement

Gather identifiers and input values before accessing the ORM. Create records as a batch where supported, group writes by identical values, and use one aggregate for per-parent counts. Preserve individual outcomes and access constraints while batching.

## Rationale

A query per record adds latency as the collection grows. Maintaining the recordset also lets the ORM prefetch needed fields.

## Compliant example

Compute late-delivery counts with a single grouped query for the selected vendors, then match each result to its vendor in memory.

## Non-compliant example

Run a separate count query inside a loop over every vendor for the same report.

## Exceptions

A dependency may require individual calls or records may need distinct handling. Bound each batch, record why, and keep the unavoidable operation outside unrelated loops.

## Verification procedure

Trace queries per logical unit and compare the profile for small and larger representative batches. Verify results and authorization still match across empty, single, and multi-record input.

## Related rules

See `EOC-PERF-002`, `EOC-PERF-005`.

## Source references

[Odoo 20.0 performance reference](https://www.odoo.com/documentation/20.0/de/developer/reference/backend/performance.html). [Pinned Odoo 20.0 Community source for `BaseModel.create`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L4090-L4115).

## Version applicability

The batch recommendation and referenced ORM API are documented for Odoo 20.0. Check the exact target for API signatures and override behavior.
