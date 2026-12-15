---
{
  "id": "EOC-KB-PUR-002",
  "title": "Purchase approval based on amount",
  "category": "functional",
  "topic": "purchase",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "purchase"
  ],
  "models": [
    "purchase.order",
    "res.company",
    "res.config.settings"
  ],
  "fields": [
    "purchase.order.amount_total",
    "purchase.order.state",
    "purchase.order.currency_id",
    "purchase.order.date_order",
    "purchase.order.date_approve",
    "purchase.order.company_id",
    "res.company.po_double_validation",
    "res.company.po_double_validation_amount",
    "res.config.settings.po_order_approval",
    "res.config.settings.po_double_validation_amount"
  ],
  "methods": [
    "purchase.order.button_confirm",
    "purchase.order.button_approve",
    "purchase.order._approval_allowed",
    "purchase.order._check_approval_allowed",
    "purchase.order.create",
    "purchase.order.write"
  ],
  "related_rules": [
    "EOC-AI-002",
    "EOC-FUNC-001",
    "EOC-FUNC-002",
    "EOC-SEC-001",
    "EOC-SEC-002",
    "EOC-TEST-003"
  ],
  "related_knowledge": [
    "EOC-KB-PUR-001"
  ],
  "source_references": [
    {
      "id": "view",
      "source": "odoo-community",
      "path": "addons/purchase/views/res_config_settings_views.xml",
      "symbol": "po_order_approval",
      "lines": [
        11,
        25
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/res_config_settings_views.xml#L11-L25",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:b02a8f8c8e0b3b0dc8e05aa0c516646493a667504ff4c278b744979c9e6018fb"
    },
    {
      "id": "company",
      "source": "odoo-community",
      "path": "addons/purchase/models/res_company.py",
      "symbol": "ResCompany.po_double_validation / po_double_validation_amount",
      "lines": [
        33,
        40
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_company.py#L33-L40",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:3aa08d9117b2417931b0428b598010de4cd3e0b00fe19b275f51aac54de13803"
    },
    {
      "id": "settings",
      "source": "odoo-community",
      "path": "addons/purchase/models/res_config_settings.py",
      "symbol": "po_order_approval / po_double_validation_amount",
      "lines": [
        11,
        15
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L11-L15",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:a4b2407474e8f3e8d60cf242d1165d6735f78de505a0e5f69831ecab198e276d"
    },
    {
      "id": "settings-write",
      "source": "odoo-community",
      "path": "addons/purchase/models/res_config_settings.py",
      "symbol": "set_values",
      "lines": [
        38,
        45
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L38-L45",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:a4b2407474e8f3e8d60cf242d1165d6735f78de505a0e5f69831ecab198e276d"
    },
    {
      "id": "total",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder._amount_all",
      "lines": [
        31,
        47
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "transition",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.button_confirm / button_approve",
      "lines": [
        704,
        728
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L728",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "threshold",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder._approval_allowed / _check_approval_allowed",
      "lines": [
        1339,
        1352
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1352",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "guards",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.create / write",
      "lines": [
        454,
        473
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L454-L473",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "groups",
      "source": "odoo-community",
      "path": "addons/purchase/security/purchase_security.xml",
      "symbol": "group_purchase_user / group_purchase_manager",
      "lines": [
        10,
        21
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/purchase_security.xml#L10-L21",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:2cc54366c024d352d7b61e68ccd13d05e5bdb12cc192b5f78c5ce5afb3be09ef"
    },
    {
      "id": "access",
      "source": "odoo-community",
      "path": "addons/purchase/security/ir.access.csv",
      "symbol": "purchase_order_comp_rule",
      "lines": [
        2,
        6
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L2-L6",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4e2ec7ac5cd0326e20259e13726a5896e15ab4e3937aff2fd07cf012c6a4a12c"
    }
  ],
  "keywords": [
    "purchase approval",
    "purchase approval based on amount",
    "purchase order approval threshold",
    "double validation",
    "amount equality",
    "purchase manager",
    "minimum amount",
    "multi company"
  ],
  "aliases": [
    "purchase approval",
    "PO amount approval",
    "ဝယ်ယူမှု အတည်ပြုချက်",
    "ဝယ်ယူမှု ပမာဏအလိုက် အတည်ပြုခြင်း"
  ],
  "claims": [
    {
      "id": "configured-rule",
      "text": "Native Purchase stores one-step or two-step mode and a minimum amount on each company. The settings expose Purchase Order Approval and Minimum Amount.",
      "status": "VERIFIED",
      "sources": [
        "view",
        "company",
        "settings",
        "settings-write"
      ]
    },
    {
      "id": "inclusive-boundary",
      "text": "In two-step mode, an authorized ordinary buyer can directly confirm below the threshold. At equality or above, the strict less-than comparison fails and that buyer's normal confirmation puts the PO in to approve. A buyer means a user without the Purchase Manager group.",
      "status": "VERIFIED",
      "sources": [
        "threshold",
        "transition",
        "groups"
      ]
    },
    {
      "id": "manager-approval",
      "text": "The native approval predicate tests membership of purchase.group_purchase_manager. Successful approval advances the order to purchase and sets date_approve.",
      "status": "VERIFIED",
      "sources": [
        "threshold",
        "transition",
        "groups"
      ]
    },
    {
      "id": "taxed-total",
      "text": "The threshold comparison uses amount_total, computed from the tax-inclusive total in the order currency. It converts the company threshold into the order currency at date_order.",
      "status": "VERIFIED",
      "sources": [
        "total",
        "threshold"
      ]
    },
    {
      "id": "company-context",
      "text": "The threshold value comes from the PO company. The currency conversion starts from env.company.currency_id, and the PO record restriction uses the user's company_ids. The manager group membership predicate contains no PO-company assignment check.",
      "status": "VERIFIED",
      "sources": [
        "threshold",
        "access"
      ]
    },
    {
      "id": "server-entry",
      "text": "Direct ORM create and write paths that enter the purchase state also invoke the approval guard at their respective points.",
      "status": "VERIFIED",
      "sources": [
        "guards",
        "threshold"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The currency comparison depends on active-company context. Verify the case where the active company and PO company have different currencies.",
    "Additional per-company approver assignment, segregation of duties, or re-approval after a change requires matching business requirements and target evidence.",
    "Source inspection did not execute runtime or verify an installed project."
  ]
}
---

# Purchase approval based on amount

## Overview

Use the Community Purchase two-step setting for an inclusive purchase approval threshold. For an ordinary buyer, **below the minimum** can proceed directly and **at or above the minimum** waits for a Purchase Manager. The minimum is editable per company.

## Configuration and roles

In Purchase settings, use **Orders → Purchase Order Approval → Minimum Amount** for each company. `res.config.settings` exposes the company-backed settings. `purchase.group_purchase_user` is the buyer group and `purchase.group_purchase_manager` is the approval group. The company record restriction and approval group membership are distinct controls.

## Business flow

1. The buyer presses Confirm on an RFQ or an RFQ sent. `button_confirm()` calls `_approval_allowed()` after validating the order.
2. In two-step mode, `_approval_allowed()` permits a below-threshold amount or a manager. Otherwise the order moves to `to approve`. Successful `button_approve()` writes `purchase` and `date_approve`.
3. The ORM observes the approval guard when creating a PO already in `purchase` or writing an existing PO into that state. Verify the complete set of entry points on the project, including installed overrides and imports.

## Threshold and currency

The comparison reads `purchase.order.amount_total`, so taxes are included by standard computation. The minimum comes from the PO's company. Its conversion uses the active environment company's currency, the order's company and currency, and `date_order`. Validate a caller active in a different company with different currencies before relying on the converted comparison.

## Accounting and inventory impact

This purchase policy governs confirmation. If the stock bridge is installed, successful approval can begin the receipt flow described in `EOC-KB-PUR-001`. A vendor bill and its posting are distinct operations.

## Alternatives and extension points

Use one-step confirmation for a company when a manager threshold is unnecessary. Keep native configuration for a single qualifying rule. A dedicated per-company approval assignment, multiple approvers, an untaxed basis, or independent re-approval policy needs discovery against installed modules and authorized target source before considering an extension.

## Testing strategy

With a company and PO both in MMK and a synthetic minimum of 5,000,000 MMK, test 4,999,999, 5,000,000, and 5,000,001 as a buyer. Check expected states `purchase`, `to approve`, and `to approve`, then approve one waiting order with the manager. Test two companies with different thresholds, a user with distinct business roles per company, and order/active-company currency combinations. Include authorized alternate entry points in a disposable runtime.

## Edition and customization scope

The standard policy and its configuration are verified for the pinned Community source. Enterprise, OCA and custom approvals require independent source evidence. No project setting, installation, or runtime result was observed.

## Related engineering rules

`EOC-AI-002`, `EOC-FUNC-001`, `EOC-FUNC-002`, `EOC-SEC-001`, `EOC-SEC-002`, `EOC-TEST-003`.

## Source evidence

- **view** — [`po_order_approval`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/res_config_settings_views.xml#L11-L25)
- **company** — [`ResCompany.po_double_validation / po_double_validation_amount`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_company.py#L33-L40)
- **settings** — [`po_order_approval / po_double_validation_amount`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L11-L15)
- **settings-write** — [`set_values`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L38-L45)
- **total** — [`PurchaseOrder._amount_all`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47)
- **transition** — [`PurchaseOrder.button_confirm / button_approve`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L728)
- **threshold** — [`PurchaseOrder._approval_allowed / _check_approval_allowed`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1352)
- **guards** — [`PurchaseOrder.create / write`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L454-L473)
- **groups** — [`group_purchase_user / group_purchase_manager`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/purchase_security.xml#L10-L21)
- **access** — [`purchase_order_comp_rule`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L2-L6)
