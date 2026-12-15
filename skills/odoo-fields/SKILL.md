---
name: odoo-fields
description: "Choose or extend an Odoo field using verified field ownership, types, currency, relations, access, and storage requirements."
---

# Design an Odoo field

## Scope

Use for a new or changed field declaration or relation. Start with the desired value, owner, existing records, search needs, and company or currency semantics.

## Procedure

1. Use `source field` and `source model` to find equivalent fields and inherited declarations. Compare meaning, data ownership, and interpretation across consumers.
2. Choose the type, naming, relation, default, storage, and access explicitly. Verify target method or field options. For a monetary value, determine which verified currency field represents it.
3. Consider existing records, backfill, deletion behavior for links, and any rename or data migration. Preserve existing field behavior outside the requested criteria.

## Deliverable and verification

Return a reuse decision or field contract with target evidence and tests for real input shapes, access, and upgrade. Treat similar names such as order-currency and company-currency totals as distinct semantics.

## Stop and recover

If currency, ownership, or existing data constraints remain unknown, keep the field proposal conditional and identify the deciding source or business rule.

## References

- [EOC-ODO-004](../../rules/odoo/fields.md).
- [EOC-COM-003](../../rules/common/naming-conventions.md).
- [EOC-MIG-001](../../rules/migration/upgrade-safety.md).
- [EOC-KB-FIELD-002](../../knowledge/core/fields/relational.md).
- [EOC-KB-ORM-002](../../knowledge/core/orm/recordsets-crud.md).
- [PurchaseOrder.amount_total and amount_total_cc](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L141-L145).
