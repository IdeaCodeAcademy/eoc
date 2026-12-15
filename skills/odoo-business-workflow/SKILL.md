---
name: odoo-business-workflow
description: "Trace an Odoo business workflow across records, state changes, and downstream inventory or accounting effects."
---

# Trace business state and downstream records

## Scope

Use to explain how documents move between Odoo applications or compare current and expected state paths. For a permission-only review, check the affected transition before broadening the trace.

## Inputs and source discovery

Require a starting record, use case, actor, preconditions, version and enabled modules when known. Refresh the source index if authorized, then use `source model` and `source impact` for the participating records and bridges.

## Procedure

1. List each relevant starting state, initiating actor, action and observable next state. Distinguish a UI action from the server state transition it invokes.
2. Trace creation or mutation of related documents and identify which addon or configuration enables each edge.
3. Record cancellation, partial fulfillment, retry, and alternate paths that matter to the requirement. Keep runtime context and module activation separate from static relationships.

## Example

For a synthetic sale of stocked items, trace confirmation to its installed stock bridge, delivery validation and the selected invoicing policy. Confirm invoice creation and posting as separate steps.

## Deliverable and verification

Deliver a transition table with initiating actions, relevant modules, business effects, revision pointers and unresolved edges. Verify the exact source and a disposable example when available.

## Stop and recover

If a bridge or rule is unavailable, keep that downstream edge conditional. Continue mapping independently verified upstream stages.

## References

- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-COM-004](../../rules/common/architecture.md).
- [EOC-KB-PUR-001](../../knowledge/functional/purchase/order-receipt-bill.md).
- [EOC-KB-SALES-001](../../knowledge/functional/sales/order-delivery-invoice.md).
- [EOC-KB-INV-001](../../knowledge/functional/inventory/internal-transfer.md).
- [EOC-KB-MRP-001](../../knowledge/functional/manufacturing/finished-goods.md).
