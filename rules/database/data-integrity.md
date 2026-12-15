---
{
  "id": "EOC-DB-001",
  "title": "Enforce durable business invariants at the appropriate layer",
  "category": "database",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py#L88-L112",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/table_objects.py",
      "symbol": "Constraint"
    },
    {
      "url": "https://www.postgresql.org/docs/current/ddl-constraints.html"
    }
  ],
  "related": [
    "EOC-DB-003",
    "EOC-MIG-001"
  ],
  "paths": [
    "**/models/**",
    "**/migrations/**"
  ],
  "extensions": [
    ".py",
    ".sql"
  ]
}
---

# Enforce durable business invariants at the appropriate layer

## Purpose

Keep stored Odoo data valid across create, update, import, and concurrent execution.

## Applicability

Required fields, uniqueness, relationships, cross-field invariants, and migration of existing rows.

## Requirement

Express an invariant as a database constraint when the database can enforce it reliably, and use target-verified model validation for business conditions requiring ORM context. Review existing data and all supported mutation paths. Keep UI onchange logic focused on feedback and defaults.

## Rationale

A constraint that runs only during interaction with a form cannot protect every writer. Database constraints can arbitrate concurrent writes where separate prechecks cannot.

## Compliant example

Define uniqueness for a nonempty vendor external reference within its required company scope and verify the migration can handle existing duplicates deliberately.

## Non-compliant example

Check a reference only when the user changes it in a form.

## Exceptions

A complex workflow invariant may need a coordinated transaction or explicit domain service. Document where it is enforced and how every supported writer reaches it.

## Verification procedure

Test invalid create and update operations as well as valid boundaries. For an upgrade, inspect existing rows and test the constraint against a representative disposable copy.

## Related rules

See `EOC-DB-003`, `EOC-MIG-001`.

## Source references

[Odoo 20.0 ORM reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html). [Pinned Odoo 20.0 Community source for `Constraint`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py#L88-L112). [PostgreSQL constraint reference](https://www.postgresql.org/docs/current/ddl-constraints.html).

## Version applicability

The cited constraint declaration applies to Odoo 20.0. Check older series and licensed overrides before porting it.
