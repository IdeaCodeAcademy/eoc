---
{
  "id": "EOC-ODO-001",
  "title": "Organize addon files around their loader and business concern",
  "category": "odoo",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__init__.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/__init__.py",
      "symbol": "models"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/__init__.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/models/__init__.py",
      "symbol": "purchase_order"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/__manifest__.py",
      "symbol": "data"
    }
  ],
  "related": [
    "EOC-ODO-002",
    "EOC-COM-004"
  ],
  "paths": [
    "**/__init__.py",
    "**/__manifest__.py"
  ]
}
---

# Organize addon files around their loader and business concern

## Purpose

Keep addon imports, framework-loaded data, and ownership easy to trace.

## Applicability

New addons and changes that move Python, data, views, tests, or assets inside an existing addon.

## Requirement

Put files in the owning addon using its established layout. Import Python modules through the package initializer chain. Declare loadable data and browser assets with the target manifest mechanisms. Keep tests and fixtures in the project's designated locations.

## Rationale

A file may exist in a checkout while its model registrations or data remain unloaded. Explicit entry points expose the loading graph.

## Compliant example

Add a purchase model extension under the existing addon's `models/` directory, register its Python import, and declare its dependent form view in the manifest.

## Non-compliant example

Place a model file and a data XML file in an addon directory and assume that the server discovers both files automatically.

## Exceptions

An addon with no Python models, controllers, or wizards can omit those packages. Follow a verified project layout when the same loading behavior is preserved.

## Verification procedure

Follow each new Python import from the addon initializer. Trace data and assets to the manifest. Check a clean install for missing imports and external IDs.

## Related rules

See `EOC-ODO-002`, `EOC-COM-004`.

## Source references

- [Purchase addon entry point importing `models`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__init__.py).
- [Purchase model package importing `purchase_order`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/__init__.py).
- [Odoo 20.0 `data`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
