---
name: odoo-webhook-integration
description: "Design or review an Odoo webhook for authenticated deliveries, scoped updates, replay handling, and safe retry behavior."
---

# Make webhook delivery effects controlled and repeatable

## Scope

Use to design or review a webhook publisher or receiver. Keep any live endpoint calls or configuration changes subject to separate authorization.

## Inputs and source discovery

Require the sender's verified delivery contract, authorized route, event schema, company scope, and intended business operation. Use sanitized sample deliveries and inspect existing controller, integration and error handling source.

## Procedure

1. Require a verified sender authentication scheme and restrict accepted event types and target records. Validate payloads before business changes.
2. Review delivery identity, freshness, replay handling and retry effects. Ensure repeated deliveries can produce one business outcome and document recovery for uncertain results.
3. Propose controlled tests for allowed and rejected messages, repeat delivery, processing failures and scoped records. Keep signatures, secrets and sensitive data out of logs.

## Example

In a fictional receiving integration, a repeated delivery from the same supplier event should leave one authorized receipt effect and report a safe tracked outcome.

## Deliverable and verification

Return the trust boundary, event schema assumptions, idempotency rules, observable state changes, and proposed or observed sandbox tests.

## Stop and recover

If sender authentication or event identity cannot be verified, keep mutation blocked. Continue analysis of the payload contract and list the missing provider evidence.

## References

- [EOC-INT-002](../../rules/integration/webhooks.md).
- [EOC-INT-003](../../rules/integration/idempotency.md).
- [EOC-SEC-004](../../rules/security/input-validation.md).
- [EOC-SEC-005](../../rules/security/data-privacy.md).
- [EOC-SEC-006](../../rules/security/secrets-management.md).
- [EOC-KB-BE-003](../../knowledge/backend/controllers/request-boundary.md).
- [EOC-KB-TX-001](../../knowledge/core/transactions/boundaries.md).
