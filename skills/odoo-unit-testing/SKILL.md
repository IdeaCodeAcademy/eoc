---
name: odoo-unit-testing
description: "Design focused Odoo unit tests at the smallest boundary that still verifies the business behavior."
---

# Design focused Odoo unit tests

## Scope

Use for one model contract or isolated helper. Route interactions among addons, routes and external systems to integration testing.

## Inputs and source discovery

Require the criterion, target source and declaration, and controlled fixture. Find neighboring tests, imports and tags in the actual addon. Verify which test base the target uses before following an example.

## Procedure

1. Select a pure test for isolated logic or an Odoo transaction-backed test when state and ORM behavior matter.
2. Create minimal synthetic records and set user, company, precision, and clock where behavior depends on them. Exercise success, failure and relevant boundaries.
3. Assert the business result and significant side effects, including unchanged state for a rejected operation.
4. Verify discovery through the supported module test imports and runner selection. Run only on an authorized disposable target.

## Example

For a fictional threshold function, verify the exact equal amount enters the approval branch. Add a model test when the approval transition depends on ORM state.

## Deliverable and verification

Return fixture assumptions, test IDs and expected assertions. Distinguish `PROPOSED`, `GENERATED`, `EXECUTED`, observed `PASS` or `FAIL`, `BLOCKED`, and `NOT RUN`.

## Stop and recover

If the model or runner contract is unverified, return a test design and the missing evidence. Keep unexecuted cases `NOT RUN`.

## References

- [EOC-TEST-001](../../rules/testing/unit-testing.md).
- [EOC-TEST-004](../../rules/testing/test-data.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
- [EOC-KB-ORM-002](../../knowledge/core/orm/recordsets-crud.md).
