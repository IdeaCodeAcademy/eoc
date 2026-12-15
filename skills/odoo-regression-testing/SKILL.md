---
name: odoo-regression-testing
description: "Turn a reproduced Odoo failure into a test that detects the old behavior and verifies the correction."
---

# Capture an Odoo regression

## Scope

Use when a fix needs a test for an observed or reproducible failure. For new behavior, start with the criterion and choose a unit or integration case.

## Inputs and source discovery

Require the reported result, expected result, baseline revision, and redacted reproduction. Find the first relevant code path and an existing test at the right boundary in the affected addon.

## Procedure

1. Translate the exact failure into synthetic setup and one observable outcome. Cover the boundary that would have detected the problem.
2. Where authorized and available, run the same case on the baseline and fixed revision. Capture the original failure, then show the corrected state and preserved adjacent behavior.
3. Record test discovery and compare equivalent dataset, installed modules, user and company conditions between runs.

## Example

For a fictional company-specific approval regression, use one allowed and one disallowed company with identical order amounts. Verify the denied case leaves state unchanged.

## Deliverable and verification

Return the failing criterion, testcase, baseline and corrected evidence, and adjacent coverage. Distinguish proposed, generated, executed, observed `PASS`/`FAIL`, blocked and unexecuted checks.

## Stop and recover

If the baseline defect cannot be reproduced safely, preserve the observed failure evidence and record `NOT RUN` or `BLOCKED` for the baseline comparison. Keep the hypothesis separate.

## References

- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-TEST-004](../../rules/testing/test-data.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-KB-TEST-001](../../knowledge/testing/odoo-architecture.md).
