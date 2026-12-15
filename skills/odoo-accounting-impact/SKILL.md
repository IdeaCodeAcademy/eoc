---
name: odoo-accounting-impact
description: "Trace Odoo accounting consequences of workflow changes and prepare reconciliation and posting checks against verified configuration."
---

# Trace accounting and reconciliation impact

## Scope

Use for changes to workflows that may create, post, reverse, or reconcile accounting records. Focus on technical behavior of the configured Odoo project.

## Inputs and source discovery

Collect the business action, company, currency, accounting policy and installed bridges when available. Inspect public or authorized accounting declarations, posting entry points, and target settings. Use synthetic amounts and counterparties.

## Procedure

1. Separate draft invoices or bills, posting, payment and reconciliation. Identify which trigger can affect each record and which module provides that effect.
2. Verify the configured company, currency and relevant accounting bridge before predicting balances or entries. Record rate date, rounding, reversing operations and partial amounts where the criteria depend on them.
3. Draft controlled checks comparing source transaction, expected journal records and remaining open amounts. Use an authorized disposable database for any execution.

## Example

In a fictional vendor purchase case, identify which approval or receipt action may create inventory effects and when a draft bill is created. Verify posting independently before claiming ledger impact.

## Deliverable and verification

Return an event-to-record map, accounting assumptions, static references, expected reconciliation observations and limitations. Label all outcomes by actual evidence.

## Stop and recover

If the valuation policy, chart, localization or bridge differs from the available evidence, leave that accounting effect conditional. Request sanitized configuration or a safe observed test result.

## References

- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-FUNC-002](../../rules/functional/multi-currency.md).
- [EOC-FUNC-004](../../rules/functional/localization.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-KB-ACC-001](../../knowledge/functional/accounting/payment-reconciliation.md).
- [EOC-KB-PUR-001](../../knowledge/functional/purchase/order-receipt-bill.md).
