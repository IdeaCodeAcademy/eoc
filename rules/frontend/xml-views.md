---
{
  "id": "EOC-FE-001",
  "title": "Inherit views through stable, specific targets",
  "category": "frontend",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_ui_view.py",
      "symbol": "IrUiView.apply_inheritance_specs"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/views/purchase_views.xml",
      "symbol": "purchase_order_form"
    }
  ],
  "related": [
    "EOC-COM-003",
    "EOC-ODO-007",
    "EOC-ODO-016"
  ],
  "paths": [
    "**/views/**"
  ],
  "extensions": [
    ".xml"
  ]
}
---

# Inherit views through stable, specific targets

## Purpose

Keep view customizations maintainable across installed addons and upgrades.

## Applicability

Adding fields, actions, buttons, or layout changes to inherited server views.

## Requirement

Resolve the existing view's external ID and declare its owning addon. Keep inheritance changes small. Target a stable name, field, or semantic anchor with enough context to identify the intended node in the composed view. Enforce permissions in the model or controller.

## Rationale

Positional selectors can drift when another addon changes the view. View decorations and visibility control presentation.

## Compliant example

Resolve `purchase.purchase_order_form` on the target, anchor next to the intended named field within its section, and keep confirmation authorization in the model.

## Non-compliant example

Replace the entire PO form or target the third input in its second group because that is its current position.

## Exceptions

A coordinated view replacement can be justified for an explicitly redesigned screen. Verify all actions, key restrictions, and dependency ordering for the supported addon combinations.

## Verification procedure

Inspect the target and resulting inherited view with all relevant modules installed. Check positive node matches, restricted visibility, backend authorization, and upgrade loading.

## Related rules

See `EOC-COM-003`, `EOC-ODO-007`, `EOC-ODO-016`.

## Source references

- [Odoo 20.0 `IrUiView.apply_inheritance_specs`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py).
- [Odoo 20.0 `purchase_order_form`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
