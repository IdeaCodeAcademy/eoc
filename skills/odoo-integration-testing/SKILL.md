---
name: odoo-integration-testing
description: "Verify Odoo workflows at actual module, HTTP, job, or application boundaries using controlled test doubles where appropriate."
---

# Test the Odoo workflow boundary

## Scope

Use when module composition, routes, scheduled jobs, client behavior or integrations can change the outcome. Plain helper assertions fit unit testing.

## Inputs and source discovery

Require criteria, target revision and modules, exercised entry point, synthetic identities, and identified test service/database when execution is desired. Trace the boundary through `source impact`, relevant tests and installed dependency evidence.

## Procedure

1. The case should reach the real boundary with a scoped synthetic user and company. Identify trusted test doubles for mail, webhooks or external services.
2. Assert response and persisted side effects, including significant downstream records and approved permissions. Add a relevant denied, retry or failure case when the boundary controls that behavior.
3. Verify installed modules, test selection, and actual executed assertions in a disposable environment before forming a runtime conclusion.

## Example

For synthetic purchase confirmation, include the installed stock bridge if receipts are a criterion. Verify both the order state and the intended picking outcome.

## Deliverable and verification

Return the boundary, dependency and fixture assumptions, expected and observed behavior, and case state. Distinguish proposed, generated, executed, observed `PASS`/`FAIL`, blocked and unexecuted checks.

## Stop and recover

If the installed bridge, real interface or approved test target is unavailable, test only independent local parts within scope. Describe the untested end-to-end condition.

## References

- [EOC-TEST-002](../../rules/testing/integration-testing.md).
- [EOC-TEST-004](../../rules/testing/test-data.md).
- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
- [EOC-KB-BE-003](../../knowledge/backend/controllers/request-boundary.md).
