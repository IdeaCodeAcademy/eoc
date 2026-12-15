---
{
  "id": "EOC-FE-003",
  "title": "Extend JavaScript through verified addon extension points",
  "category": "frontend",
  "severity": "medium",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/registry.js",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/registry.js",
      "symbol": "Registry"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/utils/patch.js",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/utils/patch.js",
      "symbol": "patch"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/l10n/translation.js",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/l10n/translation.js",
      "symbol": "_t"
    }
  ],
  "related": [
    "EOC-ODO-007",
    "EOC-FE-002",
    "EOC-FE-005"
  ],
  "paths": [
    "**/static/src/**"
  ],
  "extensions": [
    ".js"
  ]
}
---

# Extend JavaScript through verified addon extension points

## Purpose

Keep client behavior discoverable and compatible with other addons.

## Applicability

Web client actions, services, field widgets, translation strings, and extensions to existing JavaScript.

## Requirement

Follow the target's module conventions and reuse a verified registry or service extension point. Keep user-facing strings translatable through the active translation API, using literals for extraction. Avoid global mutations and prototype patching where a supported extension can express the behavior.

## Rationale

Global mutations broaden the affected surface. Verified extension points give the host and downstream addons a predictable contract.

## Compliant example

Register a project-specific field widget with the appropriate verified registry category and use localizable text in its action feedback.

## Non-compliant example

Overwrite a shared component prototype for every screen to add a display option used only on one project view.

## Exceptions

Use a narrow, documented patch when target source offers no supported extension. Verify how other installed patches compose and identify what will break on upgrade.

## Verification procedure

Check the registry key and registration order, translations, and other installed extensions. Verify the user action, its error path, and unaffected screens.

## Related rules

See `EOC-ODO-007`, `EOC-FE-002`, `EOC-FE-005`.

## Source references

- [Odoo 20.0 `Registry`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/registry.js).
- [Odoo 20.0 `patch`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/utils/patch.js).
- [Odoo 20.0 `_t`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/l10n/translation.js).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
