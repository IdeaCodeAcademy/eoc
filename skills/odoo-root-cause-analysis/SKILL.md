---
name: odoo-root-cause-analysis
description: "Establish the cause of an Odoo failure by testing competing explanations against observed source and runtime evidence."
---

# Establish the root cause of an Odoo failure

## Scope

Use when initial triage found several plausible explanations or a recurring incident. A single sanitized exception with no reproduction starts with traceback analysis.

## Inputs and source discovery

Collect the first divergence, affected project revision, changes, normal result, timing and redacted evidence. Trace source, overrides, transactions and deployment or configuration changes within the authorized scope.

## Procedure

1. Construct a short timeline and identify the first change compatible with the observed failure. Separate the symptom and propagation from the event that makes it reproducible.
2. List plausible causes, their predicted observations and the smallest tests that distinguish them. Choose a safe control case and vary one deciding condition at a time.
3. Verify the causal chain where possible. Record disproven alternatives, remaining limits, minimal correction and the regression that detects the causal behavior.

## Example

When a synthetic scheduled action repeatedly selects the same orders, compare batching progress, rollback behavior and its search condition before choosing a correction.

## Deliverable and verification

Deliver a fact-and-hypothesis timeline with evidence, test results, verified cause or remaining alternatives, and prevention or regression checks.

## Stop and recover

If there is no evidence that distinguishes competing causes, report the strongest unresolved hypotheses and the exact observation needed next.

## References

- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-COM-006](../../rules/common/error-handling.md).
- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
- [EOC-KB-TX-001](../../knowledge/core/transactions/boundaries.md).
