---
{
  "id": "EOC-ODO-007",
  "title": "Extend verified Odoo behavior through supported inheritance",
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
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase_stock/models/purchase_order.py",
      "symbol": "PurchaseOrder"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_ui_view.py",
      "symbol": "IrUiView.apply_inheritance_specs"
    }
  ],
  "related": [
    "EOC-COM-004",
    "EOC-ODO-003",
    "EOC-AI-002"
  ],
  "extensions": [
    ".py",
    ".xml"
  ]
}
---

# Extend verified Odoo behavior through supported inheritance

## Purpose

Preserve upstream and sibling behavior while applying a small product-specific change.

## Applicability

Extending model methods, fields, views, and data declared by another addon.

## Requirement

Trace the installed inheritance chain and use the smallest supported extension point. Preserve the parent behavior and return contract through `super()` where the override extends it. Declare the owning addon as a dependency. Keep upstream sources intact in project customizations.

## Rationale

Copied methods and core file edits diverge from upstream and can omit work done by other addons.

## Compliant example

Extend a verified purchase hook from a project addon, invoke the inherited behavior, and alter only the condition the requirement changes.

## Non-compliant example

Copy the complete upstream PO confirmation method into a project addon and silently drop behavior added by another installed override.

## Exceptions

A justified upstream patch or intentional replacement can be appropriate when supported extension points cannot meet the requirement. Record the impact, owning branch, and compatibility checks.

## Verification procedure

Inspect the parent and affected sibling overrides under the target registry. Confirm which parts of the original behavior survive and exercise the combined module stack.

## Related rules

See `EOC-COM-004`, `EOC-ODO-003`, `EOC-AI-002`.

## Source references

- [Odoo 20.0 `PurchaseOrder`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py).
- [Odoo 20.0 `IrUiView.apply_inheritance_specs`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
