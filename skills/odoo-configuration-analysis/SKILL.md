---
name: odoo-configuration-analysis
description: "Determine whether an existing Odoo setting can satisfy a feature and document the scope, prerequisites, and rollback."
---

# Assess an existing setting before customization

## Scope

Use when a setting may satisfy a requirement or produce different outcomes across companies. A configuration analysis produces a plan within the current authorization.

## Inputs and source discovery

Require target series, edition, applicable company, actors and expected outcome. Find the target view, configuration model and backing field. Read the business method that consumes the setting and inspect installed behavior only through authorized evidence.

## Procedure

1. Trace the setting from the UI field to its durable owner. Identify prerequisites, access needed for configuration, units and company scope.
2. Compare default, enabled and disabled behavior against boundary criteria and alternate entry points.
3. Draft setting changes and rollback with the expected impact on pending and new documents. Include a test observation for each condition that remains configuration dependent.

## Example

For the standard Purchase approval setting, inspect the company's mode and minimum amount and verify which company and currency the confirmation method uses before proposing a change.

## Deliverable and verification

Return setting and backing field references, eligibility and approval prerequisites, criteria satisfied, unresolved differences, and proposed verification. Mark the actual configuration unknown unless observed.

## Stop and recover

If the target view, backing value, or company ownership is unknown, request that evidence and keep the plan conditional. Apply changes only under separate authorization.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-AI-002](../../rules/ai/standard-first.md).
- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-FUNC-002](../../rules/functional/multi-currency.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
- [EOC-KB-SEC-002](../../knowledge/security/multi-company/company-visibility.md).
