---
{
  "id": "EOC-FE-006",
  "title": "Scope styling and reuse target theme tokens",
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
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/scss/primary_variables.scss",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/scss/primary_variables.scss",
      "symbol": "$o-root-font-size"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.scss",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/static/src/core/checkbox/checkbox.scss",
      "symbol": ".o-checkbox"
    }
  ],
  "related": [
    "EOC-FE-005",
    "EOC-FE-007"
  ],
  "paths": [
    "**/static/src/**"
  ],
  "extensions": [
    ".scss",
    ".css"
  ]
}
---

# Scope styling and reuse target theme tokens

## Purpose

Keep component styling contained and compatible with the user's theme and locale.

## Applicability

Adding layout, color, typography, or responsive styling to Odoo frontend components.

## Requirement

Scope rules to the feature or component. Reuse verified theme variables and utilities when they express the intended style. Keep selectors shallow and use logical spacing when layout direction can vary.

## Rationale

Broad selectors affect unrelated views. Hardcoded brand values can reduce contrast or break theme overrides and localized layouts.

## Compliant example

Use a project-specific class for the approval widget, choose a target theme token for its status color, and pair the color with a visible label.

## Non-compliant example

Restyle all `.btn` controls globally to color one approval button or use a hardcoded left margin for bidirectional layouts.

## Exceptions

A dedicated theme module may intentionally change shared variables. Verify supported consumers and include the resulting visible changes in review scope.

## Verification procedure

Inspect selector scope and token availability. Build the relevant assets and check representative screens in narrow widths, alternate theme modes, and right-to-left layout where supported.

## Related rules

See `EOC-FE-005`, `EOC-FE-007`.

## Source references

- [Odoo 20.0 `$o-root-font-size`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/scss/primary_variables.scss).
- [Odoo 20.0 `.o-checkbox`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.scss).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
