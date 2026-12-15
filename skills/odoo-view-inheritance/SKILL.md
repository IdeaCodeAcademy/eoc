---
name: odoo-view-inheritance
description: "Fix an inherited Odoo view by verifying its parent external ID, XPath anchor, priority, and composed view behavior."
---

# Repair or extend an inherited Odoo view

## Scope

Use to adapt an existing view rather than define a separate one. Start with the intended location, verified parent external ID, target revision, and competing inherited views.

## Procedure

1. Use `source views` to trace the parent, inherited views, and owners. Resolve the parent XML ID and manifest dependency. Review sibling priorities and addon load order where several views modify the same element.
2. Choose a stable named field, button, or structural anchor in the intended scope. Verify the selector finds the expected number of matching nodes. Keep the patch limited to the requested point.
3. Check field and button references, role visibility, and server-side authorization. Verify the composed view and its behavior on the authorized target with the relevant sibling addons.

When multiple installed addons touch the same parent node, read the [composition trace](references/composition-trace.md) before changing priority or the selector.

## Deliverable and verification

Return the parent ID, observed anchor and priority interactions, minimal XML change, and render checks. A static `purchase_order_form` declaration identifies the parent structure at the pinned revision; final composition requires installed-view evidence.

## Stop and recover

When the actual parent or effective ordering is unavailable, report the tentative anchor and the precise XML record or composed view needed. Avoid approximating an external ID.

## References

- [EOC-FE-001](../../rules/frontend/xml-views.md).
- [EOC-ODO-007](../../rules/odoo/inheritance.md).
- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-KB-FE-001](../../knowledge/frontend/xml/views-actions-menus.md).
- [IrUiView.apply_inheritance_specs](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py#L960-L976).
- [purchase_order_form](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml#L107-L128).
