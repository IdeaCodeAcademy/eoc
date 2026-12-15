---
name: odoo-code-review
description: "Review an Odoo diff against acceptance criteria, release constraints, and potential workflow regressions."
---

# Review an Odoo change against its contract

## Scope

Use for an actual diff and agreed scope. Use planning when there is no proposed change to inspect.

## Inputs and source discovery

Require the base and proposed revisions, relevant diff, acceptance criteria and test evidence. Inspect the target declarations, overrides, dependencies and affected source graph for the changes in scope.

## Procedure

1. Trace each changed behavior back to a criterion and check the unchanged contracts that rely on it. Inspect installation, upgrade, runtime ownership, business checks and company isolation where they intersect the diff.
2. Read related declarations and tests before calling an outcome a regression. Separate observed defects from potential risks and open questions.
3. Order findings by consequence. For each, include severity, relative file and symbol, evidence, reproducible conditions, business consequence, minimal correction and proposed regression test.

## Example

If an addon override changes how a confirmation result is returned, compare the target method and callers and test both the normal and rejected paths before describing the compatibility defect.

## Deliverable and verification

Return actionable findings and unreviewed scope. List what was checked and whether any test was proposed, generated, executed, blocked, or unexecuted, with outcomes only for observed runs.

## Stop and recover

If the base revision, target extension, or reproducer is missing, label the affected finding as potential and request the deciding evidence.

## References

- [EOC-GIT-003](../../rules/git/code-review.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-ODO-007](../../rules/odoo/inheritance.md).
- [EOC-SEC-002](../../rules/security/record-rules.md).
- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
