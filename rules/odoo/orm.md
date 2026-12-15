---
{
  "id": "EOC-ODO-005",
  "title": "Preserve recordset semantics in ORM operations",
  "category": "odoo",
  "severity": "high",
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
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.ensure_one"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.search_fetch"
    }
  ],
  "related": [
    "EOC-ODO-006",
    "EOC-ODO-011"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Preserve recordset semantics in ORM operations

## Purpose

Allow model methods to behave correctly when invoked on zero, one, or many records.

## Applicability

Recordset methods, searches, writes, action overrides, and business workflows on Odoo models.

## Requirement

Handle the recordset shapes supported by the caller. Use an explicit singleton check only for a documented singleton contract. Apply common writes or lookups to the relevant recordset and verify the data access path when performance matters.

## Rationale

Pagination, import, automation, and bulk actions can call the same method with different recordset sizes.

## Compliant example

A bulk action applies the same validated value to the eligible recordset and leaves singleton logic in a helper called for each eligible item.

## Non-compliant example

Read a scalar field directly from a multirecord `self` in a bulk action or call `ensure_one()` to dismiss a supported batch.

## Exceptions

Use a singleton contract where the endpoint produces a single resource, such as an action for one document, and keep batch behavior explicit at the caller.

## Verification procedure

Trace call sites and exercise empty, singleton, and multirecord inputs where supported. Inspect database query behavior with representative batches when the criterion includes performance.

## Related rules

See `EOC-ODO-006`, `EOC-ODO-011`.

## Source references

- [Odoo 20.0 `BaseModel.ensure_one`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py).
- [Odoo 20.0 `BaseModel.search_fetch`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
