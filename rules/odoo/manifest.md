---
{
  "id": "EOC-ODO-002",
  "title": "Declare addon dependencies and data load order",
  "category": "odoo",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/module.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/modules/module.py",
      "symbol": "get_manifest"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/loading.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/modules/loading.py",
      "symbol": "load_data"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/__manifest__.py",
      "symbol": "depends"
    }
  ],
  "related": [
    "EOC-COM-005",
    "EOC-ODO-001",
    "EOC-FE-005"
  ],
  "paths": [
    "**/__manifest__.py"
  ]
}
---

# Declare addon dependencies and data load order

## Purpose

Make dependencies and initialization reproducible on clean and upgraded databases.

## Applicability

Changes to an addon's manifest or to features involving another addon's fields, views, groups, or assets.

## Requirement

Declare the addons required by the Python and data references. Order declared data so each referenced record is available when loaded. Follow the project's version and license policy, and document external dependencies supplied by the installation environment.

## Rationale

Developer databases can hide missing dependencies because they already contain records created by other addons.

## Compliant example

Declare the addon that owns the inherited view. Load the project group declaration before assigning that group to the module action.

## Non-compliant example

Load the action before its project-owned group and rely on an unrelated module's presence for an inherited view.

## Exceptions

Place genuinely optional combinations in a bridge addon. Verify the standalone addon and the integration separately.

## Verification procedure

Resolve each affected XML ID and asset reference to its owning addon. Compare with declared dependencies and data order. Verify clean installation and applicable upgrade.

## Related rules

See `EOC-COM-005`, `EOC-ODO-001`, `EOC-FE-005`.

## Source references

- [Odoo 20.0 `get_manifest`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/module.py).
- [Odoo 20.0 `load_data`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/loading.py).
- [Odoo 20.0 Purchase dependencies and ordered data files](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
