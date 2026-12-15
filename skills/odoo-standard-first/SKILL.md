---
name: odoo-standard-first
description: "Evaluate standard Odoo functionality and configuration before proposing a new addon or customization."
---

# Check standard Odoo functionality before building

## Scope

Use when a module proposal may overlap with standard Odoo. Start with criteria, roles, edition, version, and authorized deployment evidence.

## Procedure

1. Search settings and standard workflows by business terms and exact symbols. Check custom addons for equivalents. Verify edition, licensing, and compatibility before considering Enterprise or OCA candidates.
2. Compare each candidate with threshold boundaries, roles, company policy, and alternate entry points. Read the source condition deciding the behavior.
3. Classify each criterion as `STANDARD`, `CONFIGURATION`, `EXTENSION`, `OCA`, `CUSTOM`, `DUPLICATE`, or `UNVERIFIED`. Prefer verified settings or reuse. Extend only the evidenced gap.

## Deliverable and verification

Return a criterion-level map and minimal approach. In the pinned purchase flow, the strict below-threshold check means equality enters the approval condition for an ordinary buyer. Verify any extra company-role or amount-basis requirement separately.

## Stop and recover

Leave criteria unresolved when source or policy is missing. Defer new-addon recommendations until standard and existing options have been checked.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-AI-002](../../rules/ai/standard-first.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
- [EOC-KB-HR-001](../../knowledge/functional/human-resources/leave-approval.md).
- [PurchaseOrder._approval_allowed](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348).
