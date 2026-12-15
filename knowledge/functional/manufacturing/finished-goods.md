---
{
  "id": "EOC-KB-MRP-001",
  "title": "Manufacturing order to finished goods",
  "category": "functional",
  "topic": "manufacturing",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "functional",
  "modules": [
    "mrp",
    "stock",
    "mrp_account",
    "stock_account"
  ],
  "models": [
    "mrp.production",
    "mrp.bom",
    "mrp.workorder",
    "stock.move",
    "stock.move.line"
  ],
  "fields": [
    "mrp.production.bom_id",
    "mrp.production.state",
    "mrp.production.product_qty",
    "mrp.production.qty_producing",
    "mrp.production.move_raw_ids",
    "mrp.production.move_finished_ids",
    "mrp.production.workorder_ids",
    "mrp.production.lot_producing_ids"
  ],
  "methods": [
    "mrp.production.action_confirm",
    "mrp.production.button_mark_done",
    "mrp.production._post_inventory",
    "mrp.production._compute_move_raw_ids",
    "mrp.production._compute_move_finished_ids"
  ],
  "related_rules": [
    "EOC-ODO-007",
    "EOC-ODO-013",
    "EOC-FUNC-001",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-INV-001"
  ],
  "source_references": [
    {
      "id": "bom",
      "source": "odoo-community",
      "path": "addons/mrp/models/mrp_production.py",
      "symbol": "MrpProduction.bom_id",
      "lines": [
        165,
        180
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L165-L180",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:892d7c02d2a025678ea5ca3e60fc90d96199a153330c209b3aa5da4528d31207"
    },
    {
      "id": "states",
      "source": "odoo-community",
      "path": "addons/mrp/models/mrp_production.py",
      "symbol": "MrpProduction.state / component and finished moves",
      "lines": [
        182,
        226
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L182-L226",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:892d7c02d2a025678ea5ca3e60fc90d96199a153330c209b3aa5da4528d31207"
    },
    {
      "id": "moves",
      "source": "odoo-community",
      "path": "addons/mrp/models/mrp_production.py",
      "symbol": "MrpProduction._compute_move_raw_ids / _compute_move_finished_ids",
      "lines": [
        850,
        887
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L850-L887",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:892d7c02d2a025678ea5ca3e60fc90d96199a153330c209b3aa5da4528d31207"
    },
    {
      "id": "confirm",
      "source": "odoo-community",
      "path": "addons/mrp/models/mrp_production.py",
      "symbol": "MrpProduction.action_confirm",
      "lines": [
        1765,
        1805
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L1765-L1805",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:892d7c02d2a025678ea5ca3e60fc90d96199a153330c209b3aa5da4528d31207"
    },
    {
      "id": "close",
      "source": "odoo-community",
      "path": "addons/mrp/models/mrp_production.py",
      "symbol": "MrpProduction.button_mark_done",
      "lines": [
        2403,
        2457
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L2403-L2457",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:892d7c02d2a025678ea5ca3e60fc90d96199a153330c209b3aa5da4528d31207"
    },
    {
      "id": "post-stock",
      "source": "odoo-community",
      "path": "addons/mrp/models/mrp_production.py",
      "symbol": "MrpProduction._post_inventory",
      "lines": [
        2078,
        2134
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L2078-L2134",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:892d7c02d2a025678ea5ca3e60fc90d96199a153330c209b3aa5da4528d31207"
    },
    {
      "id": "post-labour",
      "source": "odoo-community",
      "path": "addons/mrp_account/models/mrp_production.py",
      "symbol": "MrpProduction._post_inventory",
      "lines": [
        174,
        177
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp_account/models/mrp_production.py#L174-L177",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:e405a8f8991fcde6bc3b59761c57791c736a41d132bafe7b2d67c113328b54b9"
    },
    {
      "id": "role",
      "source": "odoo-community",
      "path": "addons/mrp/security/mrp_security.xml",
      "symbol": "group_mrp_user / group_mrp_manager",
      "lines": [
        10,
        22
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/security/mrp_security.xml#L10-L22",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:b7ac4dac7fdf5cf67964dc77fc44b37952b1ca7bb41f0d867be62a7d5f3f819e"
    }
  ],
  "keywords": [
    "manufacturing order",
    "bill of materials",
    "finished goods",
    "component consumption",
    "work orders",
    "production backorder",
    "MRP"
  ],
  "aliases": [
    "MO completion",
    "ထုတ်လုပ်မှုအော်ဒါ ကုန်ချော"
  ],
  "claims": [
    {
      "id": "bom-and-moves",
      "text": "The manufacturing order associates a compatible bill of materials with computed component and finished-product stock moves.",
      "status": "VERIFIED",
      "sources": [
        "bom",
        "states",
        "moves"
      ]
    },
    {
      "id": "confirmation",
      "text": "Confirmation checks company consistency, confirms raw or finished moves and work orders, and advances draft manufacturing orders to confirmed.",
      "status": "VERIFIED",
      "sources": [
        "confirm"
      ]
    },
    {
      "id": "completion",
      "text": "Completion can require lot or serial handling and open a pre-completion action or split a backorder. The completion path processes component and finished goods inventory.",
      "status": "VERIFIED",
      "sources": [
        "close",
        "post-stock"
      ]
    },
    {
      "id": "account-bridge",
      "text": "The public mrp_account bridge extends inventory posting and invokes labor posting on completed manufacturing orders.",
      "status": "VERIFIED",
      "sources": [
        "post-labour"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Detailed shop-floor, labor costing, and finished-good valuation depend on installed modules, product properties, and company accounting configuration.",
    "No manufacturing order was executed for this guide."
  ]
}
---

# Manufacturing order to finished goods

## Overview

Convert component inventory into a finished product on a manufacturing order. `mrp` and `stock` provide the core flow. `mrp_account` and `stock_account` are relevant to cost and posting investigations.

## Configuration and roles

Use a Manufacturing user for execution and a Manufacturing manager for controlled configuration. Set the finished product, product-specific bill of materials, target quantity, locations, and tracking policy. A bill of materials may define work operations and by-products. Confirm that each referenced product and location fits the order company.

## Business flow

1. Create a draft `mrp.production` for the product and compatible `mrp.bom`. The order holds raw component and finished-product moves and may have work orders.
2. Confirm with `action_confirm()`. The order confirms applicable moves and work orders, and the scheduler can handle component demand. Execute operations and record quantities. `progress` and `to_close` are possible intermediate states.
3. Complete with `button_mark_done()`. The method handles applicable lot and serial checks, pre-completion actions, and backorders, then calls inventory posting. Verify the resulting `done` state and all affected moves.

## Accounting and inventory impact

Inventory posting records component consumption and finished goods movements. The accounting bridge can post labor during completion. Check stock valuation, costing, and accounting configuration before predicting amounts or journal lines.

## Extension points and edge cases

Inspect the existing move generation, reservation, and completion hooks before extending them. Keep component and finished moves aligned. Verify shortages, partial production, backorders, lot and serial quantity, output units, and by-products.

## Testing strategy

Use a synthetic bill of materials of two components per finished unit. Manufacture three units and verify component consumption, finished quantity, and final status. Repeat with one component short and with a partial completion or serial-tracked output. Inspect accounting separately if that bridge is installed.

## Edition and customization scope

The source evidence covers Community manufacturing and its public accounting bridge. Enterprise shop-floor additions, OCA extensions, custom work-center behavior, and the project's actual installation require independent evidence.

## Related engineering rules

`EOC-ODO-007`, `EOC-ODO-013`, `EOC-FUNC-001`, `EOC-TEST-002`.

## Source evidence

- **bom** — [`MrpProduction.bom_id`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L165-L180)
- **states** — [`MrpProduction.state / component and finished moves`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L182-L226)
- **moves** — [`MrpProduction._compute_move_raw_ids / _compute_move_finished_ids`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L850-L887)
- **confirm** — [`MrpProduction.action_confirm`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L1765-L1805)
- **close** — [`MrpProduction.button_mark_done`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L2403-L2457)
- **post-stock** — [`MrpProduction._post_inventory`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/models/mrp_production.py#L2078-L2134)
- **post-labour** — [`MrpProduction._post_inventory`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp_account/models/mrp_production.py#L174-L177)
- **role** — [`group_mrp_user / group_mrp_manager`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/mrp/security/mrp_security.xml#L10-L22)
