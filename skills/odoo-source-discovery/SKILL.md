---
name: odoo-source-discovery
description: "Locate existing Odoo modules, models, methods, settings, and views across authorized source roots before implementation."
---

# Discover existing Odoo source

## Scope

Use for an existing-feature or identifier lookup. Start with the project, target version and edition, and the source the user can authorize.

## Procedure

1. Run `source detect` and `source status`. Record roots, precedence, and revisions. Refresh a stale index with `source scan` within the authorized roots.
2. Search version-matched knowledge, then search the index by exact addon, model, field, or method. Use lexical discovery for business terms and inspect relevant settings, views, security, or tests as needed.
3. Open the exact declaration and the conditions that influence it. Compare upstream with project overrides and record unresolved dynamic references.

## Deliverable and verification

Return path, symbol, revision, edition, and criterion for each candidate. For amount approval, trace `_approval_allowed` with its callers and settings. List source availability, installation, and observed runtime evidence independently.

## Stop and recover

Request the smallest authorized file or artifact if scope or revision is unclear. An empty result leaves the criterion unverified. For Enterprise without authorized source, report that evidence gap and any verified Community alternative with its edition scope.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-AI-004](../../rules/ai/hallucination-prevention.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
- [EOC-KB-ENT-001](../../knowledge/editions/enterprise/source-access.md).
- [PurchaseOrder._approval_allowed](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348).
- [Phase 3 source CLI](../../docs/source-cli.md).
