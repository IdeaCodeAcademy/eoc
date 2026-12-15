---
name: odoo-requirement-analysis
description: "Turn an Odoo business request into actor-specific, testable acceptance criteria and identify unresolved business rules."
---

# Analyze an Odoo requirement

## Scope

Use when desired behavior needs definition. Collect actors, company scope, initiating event, current workflow, and desired outcome.

## Procedure

1. Distinguish stakeholder requirements from assertions about current Odoo behavior. Record supplied examples and assumptions.
2. Write numbered Given/When/Then criteria for normal, boundary, and denied cases. Include company or alternate entry points where they can change a result.
3. Identify decisions that alter observable behavior. For a purchase threshold, check amount basis, equality, currency, and eligible approver. Give discovery exact criterion IDs and search terms.

## Deliverable and verification

Provide an observable behavior brief. A threshold needs cases below, at, and above it. Surface self-approval and re-approval decisions when they affect the requested flow.

## Stop and recover

Give conditional outcomes and request the exact business decision needed. Preserve criteria whose behavior is already clear.

## References

- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-COM-001](../../rules/common/engineering-principles.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
