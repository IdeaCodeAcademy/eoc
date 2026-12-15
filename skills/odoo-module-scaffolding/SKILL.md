---
name: odoo-module-scaffolding
description: "Prepare an Odoo addon skeleton with manifest, imports, access declarations, tests, and installation checks."
---

# Scaffold a justified Odoo addon

## Scope

Use once discovery justifies a separate addon. Start with the chosen plan, target source, authorized edit scope, and checked technical name.

## Procedure

1. Confirm why settings or the owning addon leave a gap. Check the proposed name against authorized addon roots and choose stable external identifiers.
2. Prepare the smallest package import chain and manifest. Declare owners of inherited models, loaded external IDs, and assets. Load prerequisite groups and data before menus and views.
3. Use the verified target security format. For a new CSV access file on the pinned Odoo 20.0 Community revision, load group definitions before `security/ir.access.csv`, whose columns are `id,name,model_id,group_id/id,operation,domain`. Use the model's technical name, a group XML ID for a grant, and an empty group for a restriction. Include restrictions for every company-sensitive operation. Verify other versions independently.
4. Include authorized and denied roles and cross-company records in tests. Document setup and plan clean install and upgrade checks on an authorized disposable target.

## Deliverable and verification

Return the module tree or scoped patch, dependency rationale, security coverage, and install and upgrade checks. Verify imports and references statically first.

## Stop and recover

Resolve name conflicts and unknown dependencies before adopting the scaffold. Record runtime checks as `NOT RUN` when a disposable target is unavailable.

## References

- [EOC-AI-002](../../rules/ai/standard-first.md).
- [EOC-ODO-001](../../rules/odoo/module-structure.md).
- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-V20-001](../../rules/versions/20.0/access-declarations.md).
- [EOC-COM-003](../../rules/common/naming-conventions.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
- [Purchase addon manifest](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L3-L42).
- [Pinned 20.0 Purchase access declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11).
