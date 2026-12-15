---
{
  "id": "EOC-ODO-003",
  "title": "Give each Odoo model a single clear business responsibility",
  "category": "odoo",
  "severity": "high",
  "enforcement": "SHOULD",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "source",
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
      "symbol": "Model"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase_stock/models/purchase_order.py",
      "symbol": "PurchaseOrder"
    }
  ],
  "related": [
    "EOC-COM-004",
    "EOC-ODO-007",
    "EOC-AI-002"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Give each Odoo model a single clear business responsibility

## Purpose

Preserve an authoritative model for each entity and avoid parallel state machines.

## Applicability

Introducing a model, changing its persisted responsibility, or extending an installed model.

## Requirement

Search target core and installed addons for the entity, related records, and workflow methods. Extend a model that already owns the behavior when its identity and storage remain suitable. Introduce a distinct model only for a distinct record lifecycle or persistence requirement.

## Rationale

Duplicated entities drift across permissions, workflows, and upgrades. Clear ownership makes integrations and reporting consistent.

## Compliant example

Add receipt-related purchase order behavior through an extension of the existing PO model while the receipt keeps its own record and lifecycle.

## Non-compliant example

Create a shadow purchase order with copied vendor, lines, and approval state because one transition requires an extra check.

## Exceptions

A separately managed approval request may warrant its own model when repeated decisions, retention, or delegated ownership require independent records. Keep its link to the source order explicit.

## Verification procedure

Identify the existing model and its call sites at the target revision. Compare ownership, keys, lifecycle, and access requirements before accepting a new model.

## Related rules

See `EOC-COM-004`, `EOC-ODO-007`, `EOC-AI-002`.

## Source references

- [Odoo 20.0 `Model`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py).
- [Odoo 20.0 `PurchaseOrder`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py).
- [Odoo 20.0 `PurchaseOrder`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
