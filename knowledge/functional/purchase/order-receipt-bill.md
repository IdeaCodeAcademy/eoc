---
{
  "id": "EOC-KB-PUR-001",
  "title": "Purchase order to receipt and vendor bill",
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
    "purchase",
    "purchase_stock",
    "stock",
    "account"
  ],
  "models": [
    "purchase.order",
    "purchase.order.line",
    "stock.picking",
    "stock.move",
    "account.move"
  ],
  "fields": [
    "purchase.order.state",
    "purchase.order.picking_ids",
    "purchase.order.invoice_status",
    "purchase.order.line.qty_received",
    "purchase.order.line.qty_invoiced",
    "purchase.order.line.qty_to_invoice",
    "product.template.purchase_method"
  ],
  "methods": [
    "purchase.order.button_confirm",
    "purchase.order.button_approve",
    "purchase.order._create_picking",
    "purchase.order.action_create_invoice",
    "purchase.order.line._compute_qty_invoiced",
    "stock.picking.button_validate",
    "account.move.action_post"
  ],
  "related_rules": [
    "EOC-ODO-007",
    "EOC-FUNC-001",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-INV-001",
    "EOC-KB-PUR-002",
    "EOC-KB-ACC-001"
  ],
  "source_references": [
    {
      "id": "buy",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.button_confirm / button_approve",
      "lines": [
        704,
        727
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L727",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "bridge",
      "source": "odoo-community",
      "path": "addons/purchase_stock/__manifest__.py",
      "symbol": "depends",
      "lines": [
        7,
        12
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/__manifest__.py#L7-L12",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c5a2b06aeca2a5d98a857c0fbb3165d7f4391414976b6d533d3cd7c0fb60dac0"
    },
    {
      "id": "approve-hook",
      "source": "odoo-community",
      "path": "addons/purchase_stock/models/purchase_order.py",
      "symbol": "PurchaseOrder.button_approve",
      "lines": [
        211,
        215
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:218ddcc74fa12211d10ff1ad9f28982f9e6c35c19ea5169ea88b84d925323aad"
    },
    {
      "id": "receipt",
      "source": "odoo-community",
      "path": "addons/purchase_stock/models/purchase_order.py",
      "symbol": "PurchaseOrder._create_picking",
      "lines": [
        392,
        414
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L392-L414",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:218ddcc74fa12211d10ff1ad9f28982f9e6c35c19ea5169ea88b84d925323aad"
    },
    {
      "id": "compute-receipt",
      "source": "odoo-community",
      "path": "addons/purchase_stock/models/purchase_order_line.py",
      "symbol": "PurchaseOrderLine._prepare_qty_received",
      "lines": [
        61,
        85
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order_line.py#L61-L85",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:e6b7d08213175106d12a708d68b0d3b0e59bb2924c12ad74837f7d3fb759522a"
    },
    {
      "id": "bill-policy",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order_line.py",
      "symbol": "PurchaseOrderLine._compute_qty_invoiced",
      "lines": [
        210,
        223
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order_line.py#L210-L223",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:89d08c2e9bc7c317f162fb0c565f4978a61c891f1f6e404c0ada6daa4652b043"
    },
    {
      "id": "bill-quantity",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order_line.py",
      "symbol": "PurchaseOrderLine._prepare_account_move_line",
      "lines": [
        791,
        807
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order_line.py#L791-L807",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:89d08c2e9bc7c317f162fb0c565f4978a61c891f1f6e404c0ada6daa4652b043"
    },
    {
      "id": "bill-create",
      "source": "odoo-community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.action_create_invoice",
      "lines": [
        826,
        877
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L826-L877",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "posting",
      "source": "odoo-community",
      "path": "addons/account/models/account_move.py",
      "symbol": "AccountMove.action_post",
      "lines": [
        6938,
        6957
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L6938-L6957",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:909259ceb9f94871cbdf92a609f08d08794b7d4ddb7727d60f6922f97c48c205"
    }
  ],
  "keywords": [
    "receipt",
    "vendor bill",
    "bill control",
    "procurement",
    "received quantities",
    "purchase order"
  ],
  "aliases": [
    "purchase receiving and vendor billing",
    "ဝယ်ယူမှု ကုန်လက်ခံနှင့် ဘေလ်"
  ],
  "claims": [
    {
      "id": "confirmed-po",
      "text": "Confirmation checks approval and either continues to approval or places the PO in to approve. Approval writes state purchase.",
      "status": "VERIFIED",
      "sources": [
        "buy"
      ]
    },
    {
      "id": "receipt-path",
      "text": "The purchase_stock approval extension creates stock moves for eligible goods on confirmed orders. Completed eligible stock moves contribute to stock-derived received quantity.",
      "status": "VERIFIED",
      "sources": [
        "approve-hook",
        "receipt",
        "compute-receipt"
      ]
    },
    {
      "id": "bill-policy",
      "text": "For a confirmed PO the bill-control policy selects ordered or received quantities, less quantities already billed. Vendor bill lines carry the resulting quantity and purchase line link.",
      "status": "VERIFIED",
      "sources": [
        "bill-policy",
        "bill-quantity",
        "bill-create"
      ]
    },
    {
      "id": "posting-step",
      "text": "The PO action creates vendor-bill account moves. Posting their journal effects uses the Accounting action.",
      "status": "VERIFIED",
      "sources": [
        "bill-create",
        "posting"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The automatic path for stock-managed goods depends on the installed purchase_stock bridge and stock configuration.",
    "Accounts, tax, valuation, user groups, and returns must be validated against project configuration."
  ]
}
---

# Purchase order to receipt and vendor bill

## Overview

Acquire goods or services from a vendor, validate actual receipt where applicable, and record the vendor liability. Core `purchase` produces PO and bill data. `purchase_stock` links confirmed POs to stock movements and receptions.

## Configuration and roles

Use an authorized buyer for the RFQ and purchase order, an authorized approver if the company requires approval, a warehouse operator for receipts, and an authorized accounting user for vendor bills. Configure a receipt operation type and destination for goods. The product bill-control policy chooses ordered or received quantities.

## Business flow

1. A buyer confirms the draft or sent RFQ. `button_confirm()` checks approval and either advances through `button_approve()` to `purchase` or puts the document in `to approve`.
2. The stock bridge extends approval through `_create_picking()`. Stock rules determine actual receipt steps. Validate the relevant receipt through the standard stock action. The received quantity calculation uses completed eligible moves for stock-managed lines.
3. Create the vendor bill from the PO with `action_create_invoice()`. The bill line keeps a `purchase_line_id` and obtains its quantity from `qty_to_invoice`. Post the bill through Accounting once its quantities, taxes, and vendor reference are checked.

## Accounting and inventory impact

Receipt validation changes stock quantities at the configured locations. A posted bill records payables. Exact expense and inventory valuation effects depend on the stock-accounting configuration, accounts, and localization. A bill status and a receipt status answer different business questions.

## Extension points and edge cases

Inspect the `purchase_stock` approval override and purchase-line bill preparation before modifying either step. Check partial receipts and backorders, vendor returns, units of measure, receipt-based versus order-based bills, and source behavior for service lines. Preserve the invoice linkage and avoid running receipt creation as a substitute for approval.

## Testing strategy

Confirm a ten-unit synthetic PO and receive six units. Under received-quantity policy, verify six invoiceable units before creating the first bill and no duplicate billing on retry. Test ordered-quantity policy separately, then post the bill and check warehouse and accounting records with the relevant roles.

## Edition and customization scope

This flow describes the pinned Community modules and their configuration-dependent behavior. Licensed Enterprise additions, OCA rules, and project-specific receipt or billing overrides require separate evidence.

## Related engineering rules

`EOC-ODO-007`, `EOC-FUNC-001`, `EOC-TEST-002`.

## Source evidence

- **buy** — [`PurchaseOrder.button_confirm / button_approve`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L727)
- **bridge** — [`depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/__manifest__.py#L7-L12)
- **approve-hook** — [`PurchaseOrder.button_approve`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215)
- **receipt** — [`PurchaseOrder._create_picking`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L392-L414)
- **compute-receipt** — [`PurchaseOrderLine._prepare_qty_received`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order_line.py#L61-L85)
- **bill-policy** — [`PurchaseOrderLine._compute_qty_invoiced`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order_line.py#L210-L223)
- **bill-quantity** — [`PurchaseOrderLine._prepare_account_move_line`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order_line.py#L791-L807)
- **bill-create** — [`PurchaseOrder.action_create_invoice`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L826-L877)
- **posting** — [`AccountMove.action_post`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L6938-L6957)
