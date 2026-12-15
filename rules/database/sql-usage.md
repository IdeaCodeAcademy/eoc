---
{
  "id": "EOC-DB-002",
  "title": "Justify direct SQL and synchronize ORM state",
  "category": "database",
  "severity": "high",
  "enforcement": "SHOULD_NOT",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/sql.py#L40-L84",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/tools/sql.py",
      "symbol": "SQL"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L6278-L6304",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.modified"
    }
  ],
  "related": [
    "EOC-SEC-002",
    "EOC-PERF-003",
    "EOC-DB-001"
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

# Justify direct SQL and synchronize ORM state

## Purpose

Preserve authorization and ORM consistency when a task genuinely needs direct SQL.

## Applicability

Raw SQL in addons, reports, batch operations, and migrations.

## Requirement

Prefer ORM operations. If direct SQL is justified, bind input values and use safely composed identifiers. Explicitly preserve the relevant authorization and company scope. Flush fields used by the query and, after mutation, invalidate the affected ORM state and notify dependent recomputations as needed.

## Rationale

Direct SQL operates beneath the ORM and its access checks, delayed updates, and record cache.

## Compliant example

An authorized migration uses a parameterized, scoped update and verifies the affected identifiers and dependent fields before continuing.

## Non-compliant example

Replace a normal ORM write with direct SQL and treat its existing model permissions and cache behavior as inherited.

## Exceptions

A measured performance requirement or a reviewed migration may warrant SQL. Keep the scope, preconditions, and rollback explicit.

## Verification procedure

Review the ORM alternative, bound values, authorization assumptions, and affected records. Compare final values and dependent computations with the expected outcome in a disposable database.

## Related rules

See `EOC-SEC-002`, `EOC-PERF-003`, `EOC-DB-001`.

## Source references

[Odoo 20.0 ORM reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html). [Pinned Odoo 20.0 Community source for `SQL`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/sql.py#L40-L84). [Pinned Odoo 20.0 Community source for `BaseModel.modified`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L6278-L6304).

## Version applicability

The cited ORM state APIs and SQL wrapper are verified in Community Odoo 20.0. Check the target's applicable access and migration logic separately.
