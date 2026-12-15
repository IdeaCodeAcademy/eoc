---
{
  "id": "EOC-ODO-009",
  "title": "Enforce durable invariants through model or database constraints",
  "category": "odoo",
  "severity": "critical",
  "enforcement": "MUST",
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
  "layer": "safety",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "constrains"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/table_objects.py",
      "symbol": "Constraint"
    }
  ],
  "related": [
    "EOC-ODO-010",
    "EOC-ODO-013"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Enforce durable invariants through model or database constraints

## Purpose

Protect stored business data across interfaces, imports, automation, and concurrent writes.

## Applicability

Validating create or update operations, adding uniqueness or consistency rules, or tightening existing validation.

## Requirement

Select a database constraint for a schema-level invariant that must survive concurrent writes. Use the supported Python constraint or model hooks for business logic that requires ORM context. Include every field and input path that can affect validity. Account for `@api.constrains` being triggered only when its named fields participate in a create or write.

## Rationale

Form checks do not cover every caller. A Python search before insert cannot alone guarantee uniqueness under concurrency.

## Compliant example

Enforce a per-company unique business key in the database. Use model validation for an interdependent state transition and check records created with defaults.

## Non-compliant example

Rely on an onchange warning or a pre-create search to stop every duplicate, including concurrent inserts.

## Exceptions

Repair or explicitly handle existing invalid legacy rows before installing a stricter constraint. Define an ordered migration rather than forcing a broken update.

## Verification procedure

Inspect dispatch and constraint declarations. Test invalid create and write, omitted fields that use defaults, and concurrent writes when uniqueness is required.

## Related rules

See `EOC-ODO-010`, `EOC-ODO-013`.

## Source references

- [Odoo 20.0 `constrains`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).
- [Odoo 20.0 `Constraint`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
