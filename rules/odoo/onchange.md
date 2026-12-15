---
{
  "id": "EOC-ODO-010",
  "title": "Keep onchange behavior limited to form assistance",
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
      "symbol": "onchange"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.onchange_partner_id"
    }
  ],
  "related": [
    "EOC-ODO-009",
    "EOC-ODO-005"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Keep onchange behavior limited to form assistance

## Purpose

Maintain the same persisted invariants for form, import, and API callers.

## Applicability

Form-driven defaults, previews, warnings, and dependent user-input suggestions.

## Requirement

Use `@api.onchange` to update the form's pseudo-record or return supported UI information. Keep required validation and business transitions in the durable model or database layer. Avoid CRUD operations on the onchange pseudo-record.

## Rationale

Other write paths can skip onchange, and an in-progress form record may have no database row.

## Compliant example

Suggest a delivery value in the form after the company changes. Enforce allowed values through the model during create or write.

## Non-compliant example

Put the only check that a PO line belongs to the correct company in an onchange handler.

## Exceptions

A UI-only suggestion can remain in onchange when its absence leaves the persistent data and business invariants valid.

## Verification procedure

Compare form behavior with source model creation and import/API paths. Exercise a valid suggestion and a server-side attempt to store the invalid combination.

## Related rules

See `EOC-ODO-009`, `EOC-ODO-005`.

## Source references

- [Odoo 20.0 `onchange`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).
- [Odoo 20.0 `PurchaseOrder.onchange_partner_id`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
