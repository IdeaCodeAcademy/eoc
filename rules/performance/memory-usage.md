---
{
  "id": "EOC-PERF-005",
  "title": "Bound memory used by exports and long-running jobs",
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
      "url": "https://www.odoo.com/documentation/20.0/de/developer/reference/backend/performance.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L872-L901",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_cron.py",
      "symbol": "IrCron._commit_progress"
    }
  ],
  "related": [
    "EOC-PERF-001",
    "EOC-PERF-003"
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

# Bound memory used by exports and long-running jobs

## Purpose

Keep memory use proportional to bounded work instead of the total size of the database.

## Applicability

Exports, large relations, scheduled actions, and computations over potentially unbounded history.

## Requirement

Choose a stable processing order and bounded batches. Retrieve only the fields needed. Aggregate large relations in the database where appropriate and write output incrementally if the interface permits it.

## Rationale

Materializing all relational records or output rows can pressure the ORM cache, worker memory, and response buffers.

## Compliant example

Export invoice metadata in ordered batches with bounded output buffering and a documented rule for rows changed during export.

## Non-compliant example

Build one Python list containing all invoices, all lines, and all rendered export rows before sending output.

## Exceptions

A verified small dataset may be loaded as one recordset. Where an all-or-nothing operation requires more data, document the volume bound and transaction behavior.

## Verification procedure

Measure peak memory and elapsed time for realistic data. Check stable ordering, page boundaries, and behavior after a failed batch without assuming that batching grants permission to commit.

## Related rules

See `EOC-PERF-001`, `EOC-PERF-003`.

## Source references

[Odoo 20.0 performance reference](https://www.odoo.com/documentation/20.0/de/developer/reference/backend/performance.html). [Pinned Odoo 20.0 Community source for `IrCron._commit_progress`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L872-L901).

## Version applicability

Batching guidance is based on Odoo 20.0 performance documentation. Use scheduled-action progress APIs only where matching runtime behavior is verified.
