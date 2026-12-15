---
name: odoo-business-logic
description: "Map acceptance criteria to existing Odoo model entry points, transitions, authorization, transaction behavior, and regression tests."
---

# Enforce Odoo business behavior in the owning layer

## Scope

Use for a persistent rule or workflow transition. Gather requirement IDs, current and allowed target states, actors, and the approved operation scope.

## Procedure

1. Trace UI, import, API, and model callers to the owning transition and any persistence checks. Compare current evidence with criteria and reuse the established action when it already enforces them.
2. Place durable checks in the server-side owner. Validate current state, target, user and company consistently. Preserve multi-record behavior, return shape, and error reporting.
3. Define the result of retry or duplicate requests and preserve the framework transaction when a later write fails. Test approved, denied, boundary, batch, and partial-failure cases.

## Deliverable and verification

Return a criterion-to-entry-point map, smallest change, and regression cases. The standard PO confirmation route distinguishes approval and confirmed state. Inspect project overrides before changing the transition.

## Stop and recover

Unresolved rule priority, role permissions, or side effects need a business decision or source evidence. Keep dependent edits provisional.

## References

- [EOC-COM-004](../../rules/common/architecture.md).
- [EOC-ODO-009](../../rules/odoo/constraints.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-INT-003](../../rules/integration/idempotency.md).
- [EOC-KB-BE-001](../../knowledge/backend/models/model-workflow.md).
- [EOC-KB-TX-001](../../knowledge/core/transactions/boundaries.md).
- [PurchaseOrder.button_confirm and button_approve](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L727).
