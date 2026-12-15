---
{
  "id": "EOC-KB-INV-001",
  "title": "Inventory internal transfer",
  "category": "functional",
  "topic": "inventory",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "stock",
    "stock_account"
  ],
  "models": [
    "stock.picking",
    "stock.picking.type",
    "stock.move",
    "stock.move.line",
    "stock.location"
  ],
  "fields": [
    "stock.picking.state",
    "stock.picking.location_id",
    "stock.picking.location_dest_id",
    "stock.picking.move_ids",
    "stock.picking.picking_type_id",
    "stock.picking.type.code",
    "stock.picking.type.reservation_method",
    "stock.picking.type.create_backorder"
  ],
  "methods": [
    "stock.picking.action_confirm",
    "stock.picking.action_assign",
    "stock.picking.button_validate",
    "stock.picking._action_done",
    "stock.move._is_in",
    "stock.move._is_out"
  ],
  "related_rules": [
    "EOC-FUNC-001",
    "EOC-SEC-002",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-SALES-001",
    "EOC-KB-PUR-001",
    "EOC-KB-MRP-001"
  ],
  "source_references": [
    {
      "id": "type",
      "source": "odoo-community",
      "path": "addons/stock/models/stock_picking_type.py",
      "symbol": "code / reservation_method",
      "lines": [
        73,
        107
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking_type.py#L73-L107",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dfcf87f32c0a33bd3d25fd4a659dd794e673c7495ba803fcb16e6d03da70da90"
    },
    {
      "id": "backorder",
      "source": "odoo-community",
      "path": "addons/stock/models/stock_picking_type.py",
      "symbol": "create_backorder",
      "lines": [
        190,
        202
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking_type.py#L190-L202",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:dfcf87f32c0a33bd3d25fd4a659dd794e673c7495ba803fcb16e6d03da70da90"
    },
    {
      "id": "states",
      "source": "odoo-community",
      "path": "addons/stock/models/stock_picking.py",
      "symbol": "StockPicking.state / location_id / location_dest_id / picking_type_id",
      "lines": [
        54,
        105
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking.py#L54-L105",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:5e53de481f059b5a52a88dc508d8c5e836a1264d46ac5076a6df122a2c5915c3"
    },
    {
      "id": "reserve",
      "source": "odoo-community",
      "path": "addons/stock/models/stock_picking.py",
      "symbol": "StockPicking.action_confirm / action_assign",
      "lines": [
        798,
        830
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking.py#L798-L830",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:5e53de481f059b5a52a88dc508d8c5e836a1264d46ac5076a6df122a2c5915c3"
    },
    {
      "id": "validate",
      "source": "odoo-community",
      "path": "addons/stock/models/stock_picking.py",
      "symbol": "StockPicking.button_validate",
      "lines": [
        1211,
        1243
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking.py#L1211-L1243",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:5e53de481f059b5a52a88dc508d8c5e836a1264d46ac5076a6df122a2c5915c3"
    },
    {
      "id": "roles",
      "source": "odoo-community",
      "path": "addons/stock/security/ir.access.csv",
      "symbol": "access_stock_picking_user",
      "lines": [
        8,
        15
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/security/ir.access.csv#L8-L15",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:f160d2620d0599bef892e511f7d720db2a7ef147495186838eff4da769cc491e"
    },
    {
      "id": "valuation",
      "source": "odoo-community",
      "path": "addons/stock_account/models/stock_move.py",
      "symbol": "StockMove._get_in_move_lines / _get_out_move_lines",
      "lines": [
        752,
        810
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock_account/models/stock_move.py#L752-L810",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:e43b258b41a7046e1277bad6aef35c5cca58699af88eb6586094f3b6a8ebb9b2"
    }
  ],
  "keywords": [
    "move stock",
    "internal transfer",
    "warehouse",
    "location",
    "reservation",
    "backorder"
  ],
  "aliases": [
    "inventory location transfer",
    "ဂိုဒေါင်အတွင်း ကုန်ရွှေ့ပြောင်းမှု"
  ],
  "claims": [
    {
      "id": "transfer-type",
      "text": "Internal Transfer is the internal operation type. A picking carries source and destination locations and related stock moves.",
      "status": "VERIFIED",
      "sources": [
        "type",
        "states"
      ]
    },
    {
      "id": "reservation",
      "text": "Confirmation delegates to draft moves. The availability action assigns eligible moves and can change their reservation state and the picking's computed state.",
      "status": "VERIFIED",
      "sources": [
        "states",
        "reserve"
      ]
    },
    {
      "id": "completion",
      "text": "Picking validation applies sanity checks and a pre-completion hook, then processes the picking with the applicable backorder strategy.",
      "status": "VERIFIED",
      "sources": [
        "validate",
        "backorder"
      ]
    },
    {
      "id": "valuation-boundary",
      "text": "In the stock-accounting bridge, incoming and outgoing valuation classification checks valued locations and eligible move lines.",
      "status": "VERIFIED",
      "sources": [
        "valuation"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Stock availability, reservation strategy, valuation effects, and effective company access depend on the target configuration.",
    "The synthetic transfer scenarios were not executed."
  ]
}
---

# Inventory internal transfer

## Overview

Move products between locations in the same warehouse or across a configured warehouse route. `stock` provides transfers, operation types, reservations and move completion. `stock_account` is relevant when inspecting valuation effects.

## Configuration and roles

A stock user processes transfers within their authorized company scope. An inventory manager maintains operation types and location configuration. Select operation code `internal`, verify source and destination, and check reservation, lot or serial, and backorder settings.

## Business flow

1. Enter the operation type, locations, product demand and quantities on a draft `stock.picking`.
2. Confirm the transfer and check availability. `action_confirm()` prepares linked moves and `action_assign()` tries to reserve. Depending on the moves, the picking can show `waiting`, `confirmed`, or `assigned`.
3. Enter the actual quantities and tracked identifiers, then validate. The pre-completion hook may request further input. A completed picking reaches `done`, and a partial transfer can create a backorder or cancel remaining demand depending on configuration.

## Accounting and inventory impact

Completion moves the physical quantity from source to destination. A move between two eligible valued internal locations stays on the same side of incoming/outgoing valuation classification. Inspect transit, inter-company, owner-specific, and valuation configuration before describing journal effects.

## Extension points and edge cases

Inspect the operation type and picking or move validation chain. Extend the effective validation hook while preserving dependencies and required dialogs. Verify shortage, partial transfer, lots or serials, company checks, destination restrictions, and warehouse route behavior.

## Testing strategy

Move five of ten synthetic units between two internal locations. Verify the source and destination balances and unchanged company-wide quantity. Repeat with a shortage or partial completion, capture any backorder, and verify company isolation with a stock user.

## Edition and customization scope

This is standard Community stock behavior. Enterprise, OCA, and custom scanning or route flows require independent evidence. Actual installed modules and runtime results remain unverified.

## Related engineering rules

`EOC-FUNC-001`, `EOC-SEC-002`, `EOC-TEST-002`.

## Source evidence

- **type** — [`code / reservation_method`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking_type.py#L73-L107)
- **backorder** — [`create_backorder`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking_type.py#L190-L202)
- **states** — [`StockPicking.state / location_id / location_dest_id / picking_type_id`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking.py#L54-L105)
- **reserve** — [`StockPicking.action_confirm / action_assign`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking.py#L798-L830)
- **validate** — [`StockPicking.button_validate`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_picking.py#L1211-L1243)
- **roles** — [`access_stock_picking_user`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/security/ir.access.csv#L8-L15)
- **valuation** — [`StockMove._get_in_move_lines / _get_out_move_lines`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock_account/models/stock_move.py#L752-L810)
