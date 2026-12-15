---
{
  "id": "EOC-FE-002",
  "title": "Use the target Owl component and reactivity contracts",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.js",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/checkbox/checkbox.js",
      "symbol": "CheckBox"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.js",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/confirmation_dialog/confirmation_dialog.js",
      "symbol": "ConfirmationDialog"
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
    "EOC-FE-003",
    "EOC-FE-005",
    "EOC-FE-007"
  ],
  "paths": [
    "**/static/src/**"
  ],
  "extensions": [
    ".js",
    ".xml"
  ]
}
---

# Use the target Owl component and reactivity contracts

## Purpose

Keep interactive components predictable across mounts, rerenders, and teardown.

## Applicability

New or updated Owl components, hooks, and component templates in Odoo addons.

## Requirement

Verify the component API and hook behavior from the target web code. Use framework-owned component state and a defined props contract. Keep async and event resources inside the applicable lifecycle and preserve keyboard behavior.

## Rationale

Older Owl snippets can use incompatible state or props APIs. Unmanaged subscriptions can keep reacting after a component is removed.

## Compliant example

Follow the target component's `useProps` and signal patterns when applicable. Test state changes and dismissing the component while a request is still pending.

## Non-compliant example

Copy lifecycle and reactive state code from another Odoo series and rely on direct DOM mutations as application state.

## Exceptions

A compatibility bridge may support more than one verified series. Isolate version-specific behavior and run the same component scenarios on each declared target.

## Verification procedure

Check imports and hook usage against the installed target sources. Exercise initial render, property updates, keyboard interaction, and teardown while work is pending.

## Related rules

See `EOC-FE-003`, `EOC-FE-005`, `EOC-FE-007`.

## Source references

- [Odoo 20.0 `CheckBox`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.js).
- [Odoo 20.0 `ConfirmationDialog`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.js).
- [Odoo 20.0 `web.ConfirmationDialog`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
