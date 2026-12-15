---
{
  "id": "EOC-KB-FE-001",
  "title": "XML form view inheritance, actions, and menus",
  "category": "frontend",
  "topic": "xml",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "base",
    "purchase"
  ],
  "models": [
    "ir.ui.view",
    "ir.actions.act_window",
    "ir.ui.menu",
    "purchase.order"
  ],
  "fields": [],
  "methods": [
    "apply_inheritance_specs"
  ],
  "related_rules": [
    "EOC-FE-001",
    "EOC-ODO-007",
    "EOC-SEC-002"
  ],
  "related_knowledge": [
    "EOC-KB-INH-001",
    "EOC-KB-SEC-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_ui_view.py",
      "symbol": "apply_inheritance_specs",
      "lines": [
        960,
        960
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py#L960",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:2d8780d9d7747c33e568c81325329b97f50fa7294a7e4d55fb7e1461b3783798"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_actions.py",
      "symbol": "IrActionsAct_Window",
      "lines": [
        243,
        246
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_actions.py#L243-L246",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4353a994a928fa86984241f8e17c2f84a478250c19915e2b85f977d3d8488770"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_ui_menu.py",
      "symbol": "IrUiMenu",
      "lines": [
        15,
        15
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_menu.py#L15",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:ee1ca90dbbe59f06676b0408f3d25478a7e4099a3b59750fa3eac891fe2a9f44"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/views/purchase_views.xml",
      "symbol": "Purchase order form and confirmation buttons",
      "lines": [
        112,
        119
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml#L112-L119",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:030e06278ef3299fe7238e979ab77894d68f59a2d7deb93c11329ce9212eeeca"
    }
  ],
  "keywords": [
    "XML view",
    "form view",
    "view inheritance",
    "xpath",
    "action",
    "menu"
  ],
  "aliases": [
    "ဖောင် မြင်ကွင်း"
  ],
  "claims": [
    {
      "id": "c1",
      "text": "View inheritance combines architecture using inheritance specifications. Window actions select model and view behavior, and menu records provide navigation entry points.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    },
    {
      "id": "c2",
      "text": "The purchase form illustrates state-dependent button presentation; view visibility is distinct from server-side authorization.",
      "status": "VERIFIED",
      "sources": [
        "s4"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "A source fixture does not establish which Studio or project-specific view overrides are installed."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# XML form view inheritance, actions, and menus

## Overview

- View inheritance combines architecture using inheritance specifications. Window actions select model and view behavior, and menu records provide navigation entry points. (s1, s2, s3)
- The purchase form illustrates state-dependent button presentation; view visibility is distinct from server-side authorization. (s4)

## Correct usage and testing strategy

Locate the effective inherited view and a stable anchor that actually exists after competing extensions. Test the result with different applicable groups and separately exercise backend permissions.

## Known limitations

A source fixture does not establish which Studio or project-specific view overrides are installed.

## Related engineering rules

`EOC-FE-001`, `EOC-ODO-007`, `EOC-SEC-002`.

## Source evidence

- s1 — [apply_inheritance_specs](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_view.py#L960)
- s2 — [IrActionsAct_Window](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_actions.py#L243-L246)
- s3 — [IrUiMenu](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_ui_menu.py#L15)
- s4 — [Purchase order form and confirmation buttons](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml#L112-L119)
