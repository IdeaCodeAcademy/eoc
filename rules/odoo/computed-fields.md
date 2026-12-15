---
{
  "id": "EOC-ODO-008",
  "title": "Declare all dependencies of computed values",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "depends"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "depends_context"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder._amount_all"
    }
  ],
  "related": [
    "EOC-ODO-004",
    "EOC-ODO-006",
    "EOC-ODO-012"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Declare all dependencies of computed values

## Purpose

Keep derived values correct after changes to their inputs.

## Applicability

New or modified computed fields, especially stored amounts or values derived from related records.

## Requirement

Set the field for every record in the compute batch. Declare the direct and dotted dependencies that influence its value. For non-stored computations with context-dependent output, declare applicable context dependencies. Justify storage and check recomputation cost and access.

## Rationale

Incomplete dependencies leave stored values stale and can mix cached values across contexts.

## Compliant example

A line-based amount lists the input fields it reads, assigns zero for an empty record, and recomputes when a line's relevant values change.

## Non-compliant example

Use line quantities and prices in a stored compute while declaring only the order's name as a dependency.

## Exceptions

A deliberately fixed historical snapshot can be computed once by an explicit business action. Define its update policy and use a distinct field.

## Verification procedure

Change each declared and observed dependency individually, including relevant company context. Check fresh records, updates to existing records, and a batch containing records with different inputs.

## Related rules

See `EOC-ODO-004`, `EOC-ODO-006`, `EOC-ODO-012`.

## Source references

- [Odoo 20.0 `depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).
- [Odoo 20.0 `depends_context`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).
- [Odoo 20.0 `PurchaseOrder._amount_all`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
