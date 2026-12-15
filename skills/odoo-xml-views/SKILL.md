---
name: odoo-xml-views
description: "Define Odoo XML forms, lists, searches, configuration views, and actions using verified fields, IDs, and role behavior."
---

# Design an Odoo XML view

## Scope

Use for a new view or action. For a focused repair to an inherited XPath, select the view-inheritance skill.

## Procedure

1. Verify the target model, actual fields, supported view type, and existing action and menu declarations before drafting XML.
2. Choose a stable external ID, explicit view ownership, and correct manifest order. Reuse readable styles and native controls, and keep labels translatable.
3. Review role visibility and the server-side action independently. Exercise the supported display widths, keyboard order, field validation, and link or action targets on a disposable test system when available.

## Deliverable and verification

Return the smallest view and action design or amendment with model, IDs, and access checks. The static declaration establishes file structure. Verify actual rendering separately.

## Stop and recover

An absent field, action, or exact target syntax blocks its inclusion. Request the declaration or remove the unsupported reference from the proposal.

## References

- [EOC-FE-001](../../rules/frontend/xml-views.md).
- [EOC-FE-007](../../rules/frontend/accessibility.md).
- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-KB-FE-001](../../knowledge/frontend/xml/views-actions-menus.md).
- [purchase_order_form](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml#L107-L128).
