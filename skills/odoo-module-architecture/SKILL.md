---
name: odoo-module-architecture
description: "Decide where Odoo addon responsibilities, shared business rules, and optional integration bridges belong."
---

# Design Odoo addon ownership and boundaries

## Scope

Use when work spans addons or surfaces. Start with the desired behavior, ownership of persistent records, module split, and supported deployment variants.

## Procedure

1. Map each criterion to the model owning its state and to affected consumers. Find the existing settings, transition logic, and authorization.
2. Draw directed dependencies. Keep invariants in the owner. Consider a bridge when optional addons cooperate, as in the public `purchase_stock` dependency boundary.
3. Compare an extension of the owning module with a new addon. Account for optional installation, permissions, data migration, and independent maintenance.
4. Verify access data against the target loader and manifest. At the pinned Odoo 20.0 Community revision, new addon CSV access uses `security/ir.access.csv` with `id,name,model_id,group_id/id,operation,domain`. Use the technical model name, a group XML ID for grants, and a blank group for restrictions. Trace company restrictions per CRUD operation. For legacy or other targets, verify the exact source before proposing a layout.

## Deliverable and verification

Return the ownership map, dependency direction, selected layout, and regression paths for supported combinations. Verify each important edge against source.

## Stop and recover

Give a conditional structure when source or ownership is missing. Resolve a dependency cycle before choosing a layout.

## References

- [EOC-COM-004](../../rules/common/architecture.md).
- [EOC-COM-005](../../rules/common/dependency-management.md).
- [EOC-ODO-003](../../rules/odoo/models.md).
- [EOC-V20-001](../../rules/versions/20.0/access-declarations.md).
- [Pinned 20.0 Purchase access declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
- [purchase_stock dependencies](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/__manifest__.py#L6-L16).
