---
name: odoo-debugging
description: "Investigate an Odoo defect from a reproducible symptom through source tracing, minimal correction, and verification."
---

# Debug a reproducible Odoo defect

## Scope

Use for an unexpected but observable behavior with a known expected result. Use traceback analysis first when exception text is the main available evidence.

## Inputs and source discovery

Get the smallest sanitized scenario, expectation, observed result, target revision and environment, plus what changed. Run `source status` and identify the relevant model, setting, override, and dependencies.

## Procedure

1. Reproduce the symptom on an authorized disposable fixture, or label the reproduction unavailable. Narrow the first point where state differs from expectation.
2. Compare source, overrides, configuration, dependency changes and relevant commits when available. Form hypotheses with a predicted observation and discard those the evidence contradicts.
3. Propose a minimal correction for the verified cause and a testcase that would detect the original failure. Ask for separate authorization if correcting or executing outside the requested scope.

## Example

For an order unexpectedly waiting for approval, compare the owning company's threshold, relevant amount and actor against the verified confirmation branch.

## Deliverable and verification

Return symptom, first divergence, source pointers, observed and untested hypotheses, correction scope and regression checklist. Record execution status explicitly.

## Stop and recover

If the only reproducible case uses production data or absent access, request a synthetic reproduction or redacted trace and leave the cause provisional.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-COM-006](../../rules/common/error-handling.md).
- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
