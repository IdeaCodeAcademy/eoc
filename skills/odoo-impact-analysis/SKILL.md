---
name: odoo-impact-analysis
description: "Identify direct and potential downstream effects of an Odoo model, method, view, or addon change before editing."
---

# Trace Odoo change impact

## Scope

Use before altering a known field, method, view, dependency, or state transition. Start with the exact identifier, revision, and criteria.

## Procedure

1. Use `source impact` and bounded forward or reverse graph queries to inspect dependents, overrides, views, access declarations, and tests.
2. Open edges that can change results and label them observed, potential, or unresolved. Verify installation only from an authorized runtime or trusted inventory.
3. Group effects by actor and workflow. Propose regression checks for direct results, plausible conflicts, and indirect inventory or accounting effects.

## Deliverable and verification

Return direct and indirect rows with source pointers, unresolved calls, and tests. For PO approval, inspect the public `purchase_stock` override before scoping the effect to Purchase.

## Stop and recover

If an edge depends on dynamic dispatch, addon activation, or composed views, request the deciding evidence and keep the edge potential.

## References

- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-ODO-007](../../rules/odoo/inheritance.md).
- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
- [EOC-KB-PUR-001](../../knowledge/functional/purchase/order-receipt-bill.md).
- [PurchaseOrder.button_approve](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215).
