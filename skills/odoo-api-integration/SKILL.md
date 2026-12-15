---
name: odoo-api-integration
description: "Design or review an Odoo external API contract with verified endpoints, scoped access, and explicit retry and transaction behavior."
---

# Define an Odoo external API contract

## Scope

Use for a client or service calling Odoo. Push deliveries from an event publisher fit the webhook procedure.

## Inputs and source discovery

Require target series and deployment, intended caller, request/response contract, company context and expected side effects. Inspect official versioned API documentation and the applicable endpoint or model declarations. Verify authorization and endpoint availability in the target before claiming support.

## Procedure

1. Choose the smallest supported contract and least-privilege role. Validate request fields and establish caller and company scope on the server.
2. Identify transaction boundaries. Design one operation for work that must succeed together, and define idempotency, timeouts, and reconciliation for uncertain results.
3. Plan sandbox tests for success, denied roles, validation errors, safe retries, and partial failure. Keep keys in the approved secret mechanism and redact diagnostics.

## Example

For a fictional supplier integration, define the approved purchase lookup and confirmation outcome and test the service role against both permitted and disallowed companies.

## Deliverable and verification

Return endpoints and verified contracts, identity scope, transaction/retry semantics, limits and sandbox checks. Record target availability and observed actions independently.

## Stop and recover

If the target API, authorization or sandbox is unavailable, return a provisional contract and requests for specific evidence. No live API actions are part of selection.

## References

- [EOC-INT-001](../../rules/integration/external-api.md).
- [EOC-INT-003](../../rules/integration/idempotency.md).
- [EOC-SEC-001](../../rules/security/access-rights.md).
- [EOC-SEC-006](../../rules/security/secrets-management.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-KB-BE-003](../../knowledge/backend/controllers/request-boundary.md).
- [EOC-KB-TX-001](../../knowledge/core/transactions/boundaries.md).
