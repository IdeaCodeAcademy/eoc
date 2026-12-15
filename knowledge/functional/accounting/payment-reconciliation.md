---
{
  "id": "EOC-KB-ACC-001",
  "title": "Customer payment and reconciliation",
  "category": "functional",
  "topic": "accounting",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "account"
  ],
  "models": [
    "account.move",
    "account.move.line",
    "account.payment",
    "account.payment.register",
    "account.bank.statement.line",
    "account.journal",
    "account.partial.reconcile"
  ],
  "fields": [
    "account.move.state",
    "account.move.payment_state",
    "account.move.amount_residual",
    "account.payment.state",
    "account.payment.move_id",
    "account.payment.outstanding_account_id",
    "account.payment.is_matched",
    "account.journal.suspense_account_id",
    "account.bank.statement.line.is_reconciled",
    "account.move.line.amount_residual"
  ],
  "methods": [
    "account.move.action_post",
    "account.move.action_register_payment",
    "account.payment.register.action_create_payments",
    "account.payment.register._reconcile_payments",
    "account.payment.action_post",
    "account.move.line.reconcile",
    "account.move._compute_payment_state"
  ],
  "related_rules": [
    "EOC-ODO-013",
    "EOC-FUNC-001",
    "EOC-FUNC-002",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-SALES-001"
  ],
  "source_references": [
    {
      "id": "register",
      "source": "odoo-community",
      "path": "addons/account/models/account_move.py",
      "symbol": "AccountMove.action_register_payment",
      "lines": [
        6839,
        6849
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L6839-L6849",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:909259ceb9f94871cbdf92a609f08d08794b7d4ddb7727d60f6922f97c48c205"
    },
    {
      "id": "process",
      "source": "odoo-community",
      "path": "addons/account/wizard/account_payment_register.py",
      "symbol": "AccountPaymentRegister._create_payments / action_create_payments",
      "lines": [
        1375,
        1393
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/wizard/account_payment_register.py#L1375-L1393",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:08ebf2d9aaab413a50a2dc1a4049b4458d48037de376f70fa8ab20ed3f01c8ee"
    },
    {
      "id": "wizard-reconcile",
      "source": "odoo-community",
      "path": "addons/account/wizard/account_payment_register.py",
      "symbol": "AccountPaymentRegister._reconcile_payments",
      "lines": [
        1266,
        1295
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/wizard/account_payment_register.py#L1266-L1295",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:08ebf2d9aaab413a50a2dc1a4049b4458d48037de376f70fa8ab20ed3f01c8ee"
    },
    {
      "id": "reconcile",
      "source": "odoo-community",
      "path": "addons/account/models/account_move_line.py",
      "symbol": "AccountMoveLine.reconcile",
      "lines": [
        3524,
        3530
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move_line.py#L3524-L3530",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c425abcaeaf6af15ed4d02cd6c28e0a42f1626f728db1b8d2bb94199720b7cb5"
    },
    {
      "id": "outstanding",
      "source": "odoo-community",
      "path": "addons/account/models/account_payment.py",
      "symbol": "AccountPayment._compute_outstanding_account_id",
      "lines": [
        686,
        689
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_payment.py#L686-L689",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:bd02db7bd833430b0e1573abdd6885ce6c6d1cbad1030188686891544ac0c5a3"
    },
    {
      "id": "payment-entry",
      "source": "odoo-community",
      "path": "addons/account/models/account_payment.py",
      "symbol": "AccountPayment._generate_journal_entry",
      "lines": [
        1145,
        1155
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_payment.py#L1145-L1155",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:bd02db7bd833430b0e1573abdd6885ce6c6d1cbad1030188686891544ac0c5a3"
    },
    {
      "id": "payment-state",
      "source": "odoo-community",
      "path": "addons/account/models/account_payment.py",
      "symbol": "AccountPayment.action_post / action_validate",
      "lines": [
        1202,
        1227
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_payment.py#L1202-L1227",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:bd02db7bd833430b0e1573abdd6885ce6c6d1cbad1030188686891544ac0c5a3"
    },
    {
      "id": "state",
      "source": "odoo-community",
      "path": "addons/account/models/account_move.py",
      "symbol": "AccountMove._compute_payment_state",
      "lines": [
        1277,
        1368
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L1277-L1368",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:909259ceb9f94871cbdf92a609f08d08794b7d4ddb7727d60f6922f97c48c205"
    },
    {
      "id": "hook",
      "source": "odoo-community",
      "path": "addons/account/models/account_move.py",
      "symbol": "AccountMove._get_invoice_in_payment_state",
      "lines": [
        8314,
        8319
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L8314-L8319",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:909259ceb9f94871cbdf92a609f08d08794b7d4ddb7727d60f6922f97c48c205"
    },
    {
      "id": "statement",
      "source": "odoo-community",
      "path": "addons/account/models/account_bank_statement_line.py",
      "symbol": "AccountBankStatementLine._prepare_move_line_default_vals",
      "lines": [
        682,
        729
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_bank_statement_line.py#L682-L729",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:03c0cd995cbb76d1e1e2d7e4f924d08fe1559913a7ed3aed2c8ced740ec929d1"
    },
    {
      "id": "roles",
      "source": "odoo-community",
      "path": "addons/account/security/ir.access.csv",
      "symbol": "access_account_payment / account_payment_comp_rule",
      "lines": [
        88,
        95
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/security/ir.access.csv#L88-L95",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:80872a4117bdd32fb76cc9c7dd92b114640296b01ece717a8d4b9a86365d7a3b"
    }
  ],
  "keywords": [
    "customer payment",
    "reconcile",
    "reconciliation",
    "invoice residual",
    "outstanding receipts",
    "bank statement",
    "receivable",
    "register payment"
  ],
  "aliases": [
    "match customer payment",
    "ဖောက်သည် ငွေပေးချေမှု တိုက်ဆိုင်စစ်ဆေးခြင်း"
  ],
  "claims": [
    {
      "id": "entry",
      "text": "The ordinary Register Payment action accepts posted journal entries, rejects miscellaneous or blocked entries in its delegated path, and uses the payment register wizard.",
      "status": "VERIFIED",
      "sources": [
        "register",
        "process"
      ]
    },
    {
      "id": "register-reconciliation",
      "text": "The wizard initializes and posts a payment, then reconciles eligible unreconciled posted move lines filtered by account. The standard move line entry point delegates to a reconciliation plan.",
      "status": "VERIFIED",
      "sources": [
        "process",
        "wizard-reconcile",
        "reconcile"
      ]
    },
    {
      "id": "journal-config",
      "text": "The payment method determines the outstanding account. The core payment journal entry generation selects payments that have that account and no linked move. Bank statement transaction preparation uses a suspense account by default for the initial counterpart.",
      "status": "VERIFIED",
      "sources": [
        "outstanding",
        "payment-entry",
        "statement"
      ]
    },
    {
      "id": "invoice-status",
      "text": "Invoice payment status depends on residual and reconciliation. The public core _get_invoice_in_payment_state hook returns paid, so in_payment cannot be assumed in a Community target.",
      "status": "VERIFIED",
      "sources": [
        "state",
        "hook"
      ]
    },
    {
      "id": "payment-status",
      "text": "The payment object has its own transition logic. Public action_post sets eligible payments to paid and action_validate can move eligible payments to reconciled.",
      "status": "VERIFIED",
      "sources": [
        "payment-state"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Public Community accounting source supports the traced models. Specific bank-matching UI, synchronization, localized posting, and any Enterprise hook behavior need separate evidence.",
    "Examples were not posted or reconciled in a runtime."
  ]
}
---

# Customer payment and reconciliation

## Overview

Register money received from a customer, account for the invoice balance, and trace the resulting match to payment and banking records. Work with the public `account` addon and the company chart and journals.

## Configuration and roles

An authorized billing user can operate the payment register according to the access declarations. Give banking actions only to the appropriate accounting roles. Verify company, receivable account, inbound payment method, outstanding receipt account, bank journal, and suspense account before predicting ledger effects.

## Business flow

1. Post the customer invoice and open **Register Payment**. `account.move.action_register_payment()` requires a posted entry on this ordinary path.
2. The register wizard creates and posts the payment and tries to reconcile eligible receivable lines on the relevant account. `account.move.line.reconcile()` is the public source entry point for matching journal items.
3. For a bank flow, bring in the bank transaction and match the outstanding or bank counterpart as supported by the installed configuration. Compare the invoice residual, `payment_state`, payment record `state` and `is_matched`, and the relevant statement line. They represent distinct aspects of settlement.
4. Inspect the actual target's invoice state hook. The pinned public invoicing implementation yields `paid` in that hook. Installed overrides may expose a different status before bank matching.

## Accounting and inventory impact

Payment reconciliation reduces eligible open receivable amounts and links counterpart journal items. Payment and bank statement entry creation depend on the configured outstanding and suspense accounts. Currency differences, write-offs, rounding, and reversals can affect journal entries. There is no stock transfer in this workflow.

## Extension points and edge cases

Before altering matching, trace journal configuration, the register wizard, move-line reconciliation, and the actual payment-state override. Avoid manually setting invoice payment flags. Inspect partial payments, overpayments, multi-currency residuals, and whether payments without an outstanding account produce linked journal items in that configuration.

## Testing strategy

Post a synthetic customer invoice of 100 units of company currency. Register 40 and verify open residual and related lines. Settle the remainder and exercise a configured statement matching path. Compare residual, invoice status, payment status, account postings, and permissions under an unauthorized actor. Run foreign-currency or write-off cases separately when required.

## Edition and customization scope

The claim scope is Community source. Bank synchronization and reconciliation screens vary with the effective addons. Enterprise, OCA, or custom enhancements, installed localization and configuration, and runtime results remain unverified.

## Related engineering rules

`EOC-ODO-013`, `EOC-FUNC-001`, `EOC-FUNC-002`, `EOC-TEST-002`.

## Source evidence

- **register** — [`AccountMove.action_register_payment`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L6839-L6849)
- **process** — [`AccountPaymentRegister._create_payments / action_create_payments`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/wizard/account_payment_register.py#L1375-L1393)
- **wizard-reconcile** — [`AccountPaymentRegister._reconcile_payments`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/wizard/account_payment_register.py#L1266-L1295)
- **reconcile** — [`AccountMoveLine.reconcile`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move_line.py#L3524-L3530)
- **outstanding** — [`AccountPayment._compute_outstanding_account_id`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_payment.py#L686-L689)
- **payment-entry** — [`AccountPayment._generate_journal_entry`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_payment.py#L1145-L1155)
- **payment-state** — [`AccountPayment.action_post / action_validate`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_payment.py#L1202-L1227)
- **state** — [`AccountMove._compute_payment_state`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L1277-L1368)
- **hook** — [`AccountMove._get_invoice_in_payment_state`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L8314-L8319)
- **statement** — [`AccountBankStatementLine._prepare_move_line_default_vals`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_bank_statement_line.py#L682-L729)
- **roles** — [`access_account_payment / account_payment_comp_rule`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/security/ir.access.csv#L88-L95)
