---
{
  "id": "EOC-KB-SALES-001",
  "title": "Sales order to delivery and invoice",
  "category": "functional",
  "topic": "sales",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "sale",
    "sale_stock",
    "stock",
    "account"
  ],
  "models": [
    "sale.order",
    "sale.order.line",
    "stock.picking",
    "stock.move",
    "account.move",
    "sale.advance.payment.inv"
  ],
  "fields": [
    "sale.order.state",
    "sale.order.picking_ids",
    "sale.order.warehouse_id",
    "sale.order.invoice_status",
    "sale.order.line.invoice_policy",
    "sale.order.line.qty_delivered",
    "sale.order.line.qty_to_invoice"
  ],
  "methods": [
    "sale.order.action_confirm",
    "sale.order._action_confirm",
    "sale.order.line._action_launch_stock_rule",
    "stock.picking.button_validate",
    "sale.advance.payment.inv.create_invoices",
    "sale.order._create_invoices",
    "account.move.action_post"
  ],
  "related_rules": [
    "EOC-ODO-007",
    "EOC-FUNC-001",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-INV-001",
    "EOC-KB-ACC-001"
  ],
  "source_references": [
    {
      "id": "sale-confirm",
      "source": "odoo-community",
      "path": "addons/sale/models/sale_order.py",
      "symbol": "SaleOrder.action_confirm / _prepare_confirmation_values",
      "lines": [
        1623,
        1679
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/models/sale_order.py#L1623-L1679",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:e08e3cdec2910f4308319a5b63c6d0f13212fa5a1632919caef93754f0c8666b"
    },
    {
      "id": "stock-hook",
      "source": "odoo-community",
      "path": "addons/sale_stock/models/sale_order.py",
      "symbol": "SaleOrder._action_confirm",
      "lines": [
        204,
        207
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/models/sale_order.py#L204-L207",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:0731f7ee81052077c096fcc577fb1ef99b7c6eef1580dd0ea238cc29c9e51e53"
    },
    {
      "id": "stock-rule",
      "source": "odoo-community",
      "path": "addons/sale_stock/models/sale_order_line.py",
      "symbol": "SaleOrderLine._action_launch_stock_rule",
      "lines": [
        379,
        410
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/models/sale_order_line.py#L379-L410",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c28bc3c12392bc8568d79ea3198cb07ae7d7cc41c7f79fba9babcfb3e54957fc"
    },
    {
      "id": "delivered",
      "source": "odoo-community",
      "path": "addons/sale_stock/models/sale_order_line.py",
      "symbol": "SaleOrderLine._prepare_qty_delivered",
      "lines": [
        185,
        211
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/models/sale_order_line.py#L185-L211",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c28bc3c12392bc8568d79ea3198cb07ae7d7cc41c7f79fba9babcfb3e54957fc"
    },
    {
      "id": "invoice-policy",
      "source": "odoo-community",
      "path": "addons/sale/models/sale_order_line.py",
      "symbol": "SaleOrderLine._compute_qty_to_invoice",
      "lines": [
        1363,
        1388
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/models/sale_order_line.py#L1363-L1388",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:af7fc70b9b9f8447c8461243f37e363a400397c988f54b7f9fc8fcfc3a1f30a4"
    },
    {
      "id": "invoice-order",
      "source": "odoo-community",
      "path": "addons/sale/models/sale_order.py",
      "symbol": "SaleOrder._create_invoices",
      "lines": [
        2041,
        2069
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/models/sale_order.py#L2041-L2069",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:e08e3cdec2910f4308319a5b63c6d0f13212fa5a1632919caef93754f0c8666b"
    },
    {
      "id": "invoice-action",
      "source": "odoo-community",
      "path": "addons/sale/wizard/sale_make_invoice_advance.py",
      "symbol": "SaleAdvancePaymentInv.create_invoices",
      "lines": [
        146,
        150
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/wizard/sale_make_invoice_advance.py#L146-L150",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:bcdbadf26088450d24664d8e686f9d24a7b1cdbc80d1d825e9c1ee4a06e3c52a"
    },
    {
      "id": "bridge",
      "source": "odoo-community",
      "path": "addons/sale_stock/__manifest__.py",
      "symbol": "depends",
      "lines": [
        17,
        25
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/__manifest__.py#L17-L25",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:49cbf2f136ac318079a8183414c3ae5646dc6af3ae61d4ad9c8940eb9bd93741"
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
    "quotation",
    "delivery order",
    "customer invoice",
    "invoicing policy",
    "delivered quantities",
    "stock procurement"
  ],
  "aliases": [
    "sales delivery invoicing",
    "အရောင်းအော်ဒါ ပို့ဆောင်မှု"
  ],
  "claims": [
    {
      "id": "confirmation",
      "text": "Sales confirmation writes the sale state and invokes the _action_confirm hook. The sale_stock implementation invokes stock rules for eligible lines.",
      "status": "VERIFIED",
      "sources": [
        "sale-confirm",
        "stock-hook",
        "stock-rule"
      ]
    },
    {
      "id": "delivered-policy",
      "text": "For ordinary sale lines, invoice eligibility subtracts invoiced quantity from ordered or delivered quantity according to policy. Stock-derived delivered quantities count qualifying completed moves.",
      "status": "VERIFIED",
      "sources": [
        "invoice-policy",
        "delivered"
      ]
    },
    {
      "id": "invoice-flow",
      "text": "The create-invoice wizard delegates to invoice creation and opens the resulting account moves. Posting the invoice is a separate accounting action.",
      "status": "VERIFIED",
      "sources": [
        "invoice-action",
        "invoice-order",
        "posting"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Installed routes, warehouses, taxes, accounts, localization, and addon overrides require target verification.",
    "Representative inventory, accounting, and combined-roles scenarios were derived from source and have not been executed."
  ]
}
---

# Sales order to delivery and invoice

## Overview

Turn a confirmed quotation into customer fulfillment and an invoice. Sales covers the order. For stock-managed fulfillment, `sale_stock` brings the Sales and stock-accounting bridge. The workflows below presume the named addons are loaded in the target.

## Configuration and roles

A salesperson manages the quotation, a warehouse operator validates the picking, and a billing user creates and posts the invoice where authorized. Verify the actual group implications and company access. Configure the product's invoicing policy, the warehouse and routes, and the customer invoicing details. Ordered-quantity and delivered-quantity policies can make the invoice eligible at different times.

## Business flow

1. Confirm the quotation with `sale.order.action_confirm()`. Draft or sent quotations progress to `sale`. The stock override of `_action_confirm()` launches applicable rules for eligible lines, and the resulting transfers are exposed by `picking_ids`.
2. Open and validate the delivery through `stock.picking.button_validate()`. The stock route and availability drive intermediate picking states. Completed qualifying moves feed the sale line's delivered quantity. A service or an alternate routing strategy can follow a different fulfillment path.
3. Run the sales invoice wizard. `qty_to_invoice` reflects the invoicing policy and previous invoicing. The `sale.order._create_invoices()` path prepares accounting documents. An authorized accounting user posts the invoice in a separate action.

## Accounting and inventory impact

Standard stock moves represent physical fulfillment. A posted invoice records receivables and the applicable revenue, tax, and related journal effects. Product categories, valuation settings, fiscal positions, and the installed chart govern exact account postings.

## Extension points and edge cases

Inspect existing `_action_confirm()` and invoice preparation overrides before changing either stage. Recheck service lines, combo or overage behavior, returns, down payments, partial deliveries, and warehouse backorders. Verify effective user access on Sales, Stock, and Accounting records separately.

## Testing strategy

Use a synthetic order of ten ordinary items. Complete six units and compare ordered-policy with delivered-policy invoice eligibility. Verify the remaining delivery, a return, and posting under a billing user. Confirm a service-only order does not follow the ordinary warehouse path. Capture invoice totals, stock moves, and actor permissions.

## Edition and customization scope

The pinned sources establish standard Community behavior with the described configuration. Enterprise, OCA, and custom overrides require independent review. Project installation and runtime execution remain unverified.

## Related engineering rules

`EOC-ODO-007`, `EOC-FUNC-001`, `EOC-TEST-002`.

## Source evidence

- **sale-confirm** — [`SaleOrder.action_confirm / _prepare_confirmation_values`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/models/sale_order.py#L1623-L1679)
- **stock-hook** — [`SaleOrder._action_confirm`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/models/sale_order.py#L204-L207)
- **stock-rule** — [`SaleOrderLine._action_launch_stock_rule`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/models/sale_order_line.py#L379-L410)
- **delivered** — [`SaleOrderLine._prepare_qty_delivered`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/models/sale_order_line.py#L185-L211)
- **invoice-policy** — [`SaleOrderLine._compute_qty_to_invoice`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/models/sale_order_line.py#L1363-L1388)
- **invoice-order** — [`SaleOrder._create_invoices`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/models/sale_order.py#L2041-L2069)
- **invoice-action** — [`SaleAdvancePaymentInv.create_invoices`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale/wizard/sale_make_invoice_advance.py#L146-L150)
- **bridge** — [`depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/sale_stock/__manifest__.py#L17-L25)
- **posting** — [`AccountMove.action_post`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/account/models/account_move.py#L6938-L6957)
