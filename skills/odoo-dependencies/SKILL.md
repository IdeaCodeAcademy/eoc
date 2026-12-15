---
name: odoo-dependencies
description: "Trace addon dependencies, shadowing, external packages, and missing files before installing or upgrading modules."
---

# Trace Odoo addon dependencies and order

## Scope

Use for a missing dependency, duplicate technical name, or optional bridge. Start with the target, root addon, authorized paths, and failing declaration.

## Procedure

1. Use `source modules` to locate distinct copies and the winning path. Collect declared addon and external dependencies and auto-install conditions.
2. Use `source dependencies` at a bounded depth. Resolve disputed edges back to a manifest, import, or external ID. Distinguish cycles, incompatible versions, shadowing, and unavailable source.
3. Check the environment specification for Python or system packages. Establish loaded modules only from authorized runtime or a trusted deployment inventory.

## Deliverable and verification

Return an ordered dependency map and verification plan. For Purchase receipts, inspect the winning `purchase_stock` manifest before assessing its dependencies.

## Stop and recover

Stop traversal at the authorized boundary or a cycle. Keep unavailable modules or packages unresolved.

## References

- [EOC-COM-005](../../rules/common/dependency-management.md).
- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [purchase_stock dependency declaration](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/__manifest__.py#L6-L11).
