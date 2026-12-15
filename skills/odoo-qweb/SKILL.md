---
name: odoo-qweb
description: "Prepare or review Odoo QWeb templates and reports with verified inheritance, safe output, translations, and formatting."
---

# Render an Odoo QWeb template or report

## Scope

Use for server QWeb documents, reports, or QWeb template inheritance. Determine whether the actual renderer is server QWeb or Owl before using a directive.

## Procedure

1. Find the template and report action, owning addon, inherited slots or XPath targets, and context provider. Verify model, external ID, and available record fields in the target.
2. Use supported output and field formatting for text, money, dates, and translated labels. Trace any rich content to a verified safe rendering boundary. Keep caller-supplied text out of markup constructors.
3. Check report access, empty and multiple records, localization, and page layout. Treat source structure as separate evidence from rendered HTML or PDF.

## Deliverable and verification

Return the template or report amendment, exact identifiers, formatting choices, and render checklist. Verify representative names with special characters and amounts under distinct locale settings.

## Stop and recover

Unknown rendering context or trusted markup handling blocks the corresponding output change. Request the target report action or value provider.

## References

- [EOC-FE-004](../../rules/frontend/qweb.md).
- [EOC-FE-001](../../rules/frontend/xml-views.md).
- [EOC-FUNC-004](../../rules/functional/localization.md).
- [EOC-KB-BE-005](../../knowledge/backend/reports/qweb-reporting.md).
- [EOC-KB-FE-001](../../knowledge/frontend/xml/views-actions-menus.md).
- [IrQweb._compile_directive_out](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_qweb.py#L2459-L2477).
