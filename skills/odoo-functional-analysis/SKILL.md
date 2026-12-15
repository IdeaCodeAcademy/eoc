---
name: odoo-functional-analysis
description: "Map an Odoo business requirement to existing workflows, configuration, actors, and evidence-backed acceptance criteria."
---

# Analyze Odoo functional fit

## Scope

Use before recommending a solution for a business workflow. A documentation-only request can use the accepted workflow without reopening design.

## Inputs and source discovery

Get the objective, roles, trigger, preconditions, current and desired workflow, and numbered acceptance criteria. Record target scope and source gaps. Run evidence discovery for the affected model, state transitions, settings, and role boundaries.

## Procedure

1. Map each actor's action to the observed current state and expected result. Make boundary conditions, rejected actions, and company or currency assumptions explicit.
2. Compare target Community standard behavior and configuration first. Review authorized Enterprise differences, available OCA options, local custom logic and alternate entry points before closing the matrix.
3. Attach references and a Phase 3 classification to each criterion. Treat source matches as candidates until branches and conditions support the requirement.
4. Summarize the smallest approach supported by evidence and hand unresolved comparisons to gap analysis. Ask for only the source or workflow decision that changes the result.

## Example

For amount-based purchase approval, compare the below, equal and above-threshold cases, then verify company currency, eligible manager access and installed receipt effects. Use the [worked cases](references/worked-cases.md) for another workflow.

## Deliverable and verification

Return a current-to-expected workflow map, criterion-level evidence and classification, proposed impact checks, and open decisions. Mark synthetic scenarios and unexecuted checks.

## Stop and recover

Keep coverage provisional when the target version, configuration or authorized source is missing. Continue criteria work and ask for the missing evidence before asserting fit.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-AI-002](../../rules/ai/standard-first.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-FUNC-002](../../rules/functional/multi-currency.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
