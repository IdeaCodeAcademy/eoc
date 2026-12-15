---
name: odoo-gap-analysis
description: "Convert Odoo acceptance criteria and matching source into evidence-backed gap classifications and a smallest viable proposal."
---

# Classify criterion-level feature gaps

## Scope

Use once criteria are observable and discovery returned source candidates. During requirements drafting, keep classifications provisional.

## Inputs and source discovery

Require a project target, numbered criteria, authorized evidence and source status. Open the declarations and installed/configuration evidence that matter. Use `gap --input requirement.yaml` with the [Phase 3 requirement format](../../docs/source-analysis.md).

## Procedure

1. For each criterion, check the exact path from actor and trigger to result and compare edge cases. Treat source hits as retrieval until their conditions fit the criterion.
2. Assign `STANDARD`, `CONFIGURATION`, `EXTENSION`, `OCA`, `CUSTOM`, `DUPLICATE`, or `UNVERIFIED` using explicit evidence and source scope.
3. Record fit confidence, remaining differences, configuration or dependency prerequisites, and required runtime checks.
4. Order proposals by justified reuse, verified settings, suitable existing extensions, and the smallest custom scope if the coverage supports it.

## Example

A fictional company threshold can be supported by a standard setting while the added requirement for approvers unique to each company remains unverified pending the exact security scope.

## Deliverable and verification

Return one record per criterion with classification, reasons, evidence, recommendation, and next verification. Keep an absence of evidence distinguishable from a demonstrated gap.

## Stop and recover

For stale, incomplete, incompatible or unlicensed sources, keep the affected criteria `UNVERIFIED`. Ask for the relevant setting, file, or authorized test observation.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-AI-002](../../rules/ai/standard-first.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
- [EOC-KB-ENT-001](../../knowledge/editions/enterprise/source-access.md).
