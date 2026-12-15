---
name: odoo-multi-company
description: "Investigate Odoo multi-company visibility and consistency across active company, allowed companies, record owner, and relations."
---

# Verify Odoo multi-company isolation

## Scope

Use when visibility, settings, or linked-record behavior changes across companies. Gather the active company, allowed companies, record owner, user role, and requested operation.

## Procedure

1. Use `source security` and relevant field and method lookups to trace company filters, company consistency checks, and values read in the environment. Record shared or company-owned models where the distinction affects behavior.
2. Compare actor and record companies for each read, write, operation, and relation path. Identify whether active context, record company, or authorized company set controls each value. Review any elevation without weakening tenant boundaries.
3. Exercise synthetic company A-only, B-only, and multi-company users with different active companies and assigned roles. Include access denial, mixed-company relations, and currency combinations where relevant.

## Deliverable and verification

Return an isolation matrix with observed declarations and separate runtime results. For PO approval, verify the source's use of record-company threshold and active-environment currency using a mismatch fixture.

## Stop and recover

Unknown allowed companies, actual record ownership, or project overrides prevent a definitive access conclusion. Request only the missing configuration with redacted identifiers and continue static checks.

## References

- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-FUNC-002](../../rules/functional/multi-currency.md).
- [EOC-ODO-011](../../rules/odoo/environment.md).
- [EOC-SEC-002](../../rules/security/record-rules.md).
- [EOC-KB-SEC-002](../../knowledge/security/multi-company/company-visibility.md).
- [EOC-KB-PUR-002](../../knowledge/functional/purchase/amount-approval.md).
- [Purchase order company restriction](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L2-L7).
- [PurchaseOrder._approval_allowed](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348).
