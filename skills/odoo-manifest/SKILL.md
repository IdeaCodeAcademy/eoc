---
name: odoo-manifest
description: "Edit or review Odoo addon manifests, data and demo load order, and version, license, and installation metadata."
---

# Inspect or update an Odoo manifest

## Scope

Use to inspect or change `__manifest__.py`. Gather the file, target version, referenced paths, and effective addon order.

## Procedure

1. Read the dictionary statically. Distinguish declared values, verified framework defaults, and unresolved expressions.
2. Check dependencies against imports and data owners. Resolve each data and demo path. Load groups, records, and templates before dependent references. Keep production prerequisites out of demo data.
3. Review version, license, application, and installability values against project policy. For assets, verify the target bundle and path.

## Deliverable and verification

Return the amendment or findings, each dependency's reason, and install or upgrade checks. Verify that paths and cross-addon references resolve on a minimal supported module combination.

## Stop and recover

Return static findings and the precise missing artifact when dynamic values prevent establishing installability.

## References

- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-COM-005](../../rules/common/dependency-management.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [Purchase manifest data and bundles](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L3-L52).
