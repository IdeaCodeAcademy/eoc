---
name: odoo-assets
description: "Review Odoo asset bundles, component inclusion, manifest directives, and dependency ordering for JavaScript, XML, and styles."
---

# Declare and validate Odoo web assets

## Scope

Use for asset declarations and missing-load diagnostics. Gather the asset path, target client context, expected owning bundle, and effective module order.

## Procedure

1. Inspect relevant manifest or `ir.asset` declarations and owner dependencies. Verify the files, patterns, directive targets, and paths in the target. Treat Phase 3 component-to-bundle edges as potential.
2. Select the narrowest bundle serving the client and place files after their dependencies using target-verifiable directives. Check whether a separate debug or test bundle owns the file instead.
3. Compare runtime behavior in development and production-style bundles without deploying changes. Verify the semantic effect of includes, removals, or replacement in the built bundle.

## Deliverable and verification

Return the minimal declaration or a diagnostic explaining which asset is missing or ordered incorrectly. Record browser and build evidence separately.

## Stop and recover

When an inherited bundle, external asset, or directive target is unavailable, report missing coverage and specify what must be verified before changing ordering.

## References

- [EOC-FE-005](../../rules/frontend/assets.md).
- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-COM-005](../../rules/common/dependency-management.md).
- [EOC-KB-FE-003](../../knowledge/frontend/services/services-registries-assets.md).
- [Purchase backend asset declaration](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L38-L54).
- [IrAsset._get_asset_paths](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_asset.py#L119-L139).
