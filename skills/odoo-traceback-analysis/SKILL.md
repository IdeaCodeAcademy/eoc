---
name: odoo-traceback-analysis
description: "Read a sanitized Odoo traceback, isolate its first actionable error, and match it to the exact loaded source or dependency."
---

# Locate the actionable Odoo exception

## Scope

Use for a sanitized traceback or chained exception. If the symptom has no trace, use debugging to gather the first reproducible observation.

## Inputs and source discovery

Require the failing operation, exact version, edition and loaded revisions when known, and a redacted traceback including exception chain. Convert local paths to source-relative references in the report.

## Procedure

1. Separate wrapper and transport errors from the original exception. Identify the first actionable application frame relevant to the failure.
2. Resolve its addon, model or view against the current index and exact declaration. Compare observed line ranges, load order, overrides, and dependency changes; treat mismatched revisions as stale evidence.
3. State one or more hypotheses with the deciding input or test. Propose the smallest safe reproduction, correction and regression check after reviewing the target source.

## Example

If a synthetic installation trace wraps a missing external ID, inspect the first unresolved ID, manifest file order and module dependency before changing the affected view.

## Deliverable and verification

Deliver a redacted frame-to-source mapping, actionable error, potential causes, missing evidence, and reproduction plan. Mark diagnosis and runtime observations separately.

## Stop and recover

If the trace is incomplete, redaction removed the deciding exception, or the loaded revision is unknown, request only the relevant redacted frames or revision. Do not infer a specific line from a different revision.

## References

- [EOC-COM-006](../../rules/common/error-handling.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-AI-004](../../rules/ai/hallucination-prevention.md).
- [EOC-SEC-005](../../rules/security/data-privacy.md).
- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
