---
name: odoo-user-documentation
description: "Write role-specific Odoo user instructions with verified navigation, expected outcomes, and safe recovery guidance."
---

# Write role-specific Odoo user instructions

## Scope

Use for user-facing steps, operating checklists, and workflow help. Internal API contracts and implementation diagrams belong in technical documentation.

## Inputs and source discovery

Get the audience, edition, applicable settings, screen or menu evidence, roles and intended outcome. Use authorized redacted UI observations or clearly labeled source-derived steps for the exact target.

## Procedure

1. Begin with the user's goal and prerequisites. Use the displayed labels and give one observable action per step.
2. Describe expected status and the next responsible role. Include common permission, approval, or configuration errors with a safe recovery path.
3. Use fictional names and amounts. Check translations, company context, navigation and accessibility for the intended role wherever evidence is available.

## Example

For a fictional buyer guide, explain what happens after selecting Confirm Order and how a user distinguishes approval waiting from a confirmed PO. Name the next action for a manager only after verifying the workflow.

## Deliverable and verification

Deliver a short task guide with entry point, actions, expected status and recovery. Mark which steps were observed on the target and which remain source-derived.

## Stop and recover

If role-specific menus or labels are unavailable, offer a scoped draft with clearly provisional navigation and request one redacted observation.

## References

- [EOC-DOC-001](../../rules/documentation/implementation-evidence.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-FUNC-004](../../rules/functional/localization.md).
- [EOC-SEC-005](../../rules/security/data-privacy.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
- [EOC-KB-FE-001](../../knowledge/frontend/xml/views-actions-menus.md).
