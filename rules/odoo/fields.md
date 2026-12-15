---
{
  "id": "EOC-ODO-004",
  "title": "Reuse existing fields and define new fields deliberately",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/fields.py",
      "symbol": "Field"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/fields_relational.py",
      "symbol": "Many2one"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "amount_total"
    }
  ],
  "related": [
    "EOC-COM-003",
    "EOC-ODO-008"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Reuse existing fields and define new fields deliberately

## Purpose

Keep field meaning consistent and avoid duplicate persisted values.

## Applicability

Adding a field or changing its type, relation, default, storage, access scope, or representation.

## Requirement

Search the effective target model and its inherited extensions for an existing equivalent. Document the source of truth and choose a field type that preserves its semantics. Verify relation, defaults, access, currency or company context, translation, and data migration as applicable.

## Rationale

A duplicate field can disagree with the source value and fragment search, reporting, and permissions.

## Compliant example

Use the existing monetary total and its currency for an approval comparison. Add a dedicated stored approval amount only if a historical snapshot is required.

## Non-compliant example

Add a float copy of the order total for approval and update it only when a form is saved.

## Exceptions

A documented immutable snapshot or a value with different business meaning can reuse part of the same data. Give it a distinct name and lifecycle.

## Verification procedure

Trace reads and writes for the existing field and proposed field. Review field definition and storage changes, then exercise defaults, precision, and prior records in the target environment.

## Related rules

See `EOC-COM-003`, `EOC-ODO-008`.

## Source references

- [Odoo 20.0 `Field`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields.py).
- [Odoo 20.0 `Many2one`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py).
- [Odoo 20.0 `amount_total`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
