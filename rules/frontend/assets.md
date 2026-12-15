---
{
  "id": "EOC-FE-005",
  "title": "Declare web assets in the narrowest appropriate bundle",
  "category": "frontend",
  "severity": "medium",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/__manifest__.py",
      "symbol": "web.assets_backend"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/__manifest__.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/__manifest__.py",
      "symbol": "assets"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_asset.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_asset.py",
      "symbol": "IrAsset._get_asset_paths"
    }
  ],
  "related": [
    "EOC-ODO-002",
    "EOC-FE-003",
    "EOC-FE-006"
  ],
  "paths": [
    "**/__manifest__.py",
    "**/static/src/**"
  ],
  "extensions": [
    ".js",
    ".xml",
    ".scss",
    ".css"
  ]
}
---

# Declare web assets in the narrowest appropriate bundle

## Purpose

Load web files for the screens that consume them, in dependency order.

## Applicability

New or moved JavaScript, XML templates, CSS, SCSS, and external library assets.

## Requirement

Verify the target's asset bundle names and processing rules. Select the bundle serving the affected client. Use deterministic paths and ordering, declare owning module dependencies, and justify any large or externally provided asset.

## Rationale

An asset in the wrong bundle may be absent, execute too early, or add cost to every screen.

## Compliant example

Load a purchase-only UI extension in the verified backend bundle and declare the prerequisite module for a file it imports.

## Non-compliant example

Put an internal purchase widget into a shared website bundle and rely on a development server to resolve an undeclared dependency.

## Exceptions

A shared resource can be in a wider bundle if several verified clients need it. Document the consumer list and check the cost and ordering.

## Verification procedure

Inspect the manifest and resolved bundle graph. Verify clean-build asset compilation and client behavior in development and bundled modes.

## Related rules

See `EOC-ODO-002`, `EOC-FE-003`, `EOC-FE-006`.

## Source references

- [Odoo 20.0 `web.assets_backend`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py).
- [Odoo 20.0 `assets`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/__manifest__.py).
- [Odoo 20.0 `IrAsset._get_asset_paths`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_asset.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
