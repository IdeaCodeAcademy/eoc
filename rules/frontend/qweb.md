---
{
  "id": "EOC-FE-004",
  "title": "Render QWeb content with safe escaping and field formatting",
  "category": "frontend",
  "severity": "critical",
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
  "layer": "safety",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_qweb.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_qweb.py",
      "symbol": "IrQweb._compile_directive_out"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml",
      "symbol": "web.ConfirmationDialog"
    }
  ],
  "related": [
    "EOC-FE-001",
    "EOC-FE-002",
    "EOC-ODO-016"
  ],
  "extensions": [
    ".xml"
  ]
}
---

# Render QWeb content with safe escaping and field formatting

## Purpose

Display view and report data while preserving text escaping, formatting, and translation.

## Applicability

Server-side QWeb reports and templates, and Owl XML with output directives.

## Requirement

Render plain data through the target renderer's escaping directive and use supported field formatting for server-rendered record values. Keep static user-visible text extractable. Pass rich markup only through an explicit, verified safe formatting or sanitization boundary.

## Rationale

Untrusted values can turn into active markup when an addon bypasses output escaping. Plain numeric and date formatting also loses currency and locale context.

## Compliant example

Render a plain partner label via `t-out`, keep it as text, and use the server QWeb field formatter for a monetary record field.

## Non-compliant example

Treat customer-provided text as trusted markup to preserve arbitrary tags in an invoice or confirmation.

## Exceptions

A requirement for rich content can use the target's verified sanitization and formatting mechanism. Review data origin and the render boundary.

## Verification procedure

Trace template values to their source. Render representative special characters and rich-content samples, and verify plain text stays escaped and formatted values follow the active locale.

## Related rules

See `EOC-FE-001`, `EOC-FE-002`, `EOC-ODO-016`.

## Source references

- [Odoo 20.0 `IrQweb._compile_directive_out`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_qweb.py).
- [Odoo 20.0 `web.ConfirmationDialog`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
