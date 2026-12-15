---
{
  "id": "EOC-KB-BE-001",
  "title": "Model-owned business transitions",
  "category": "backend",
  "topic": "models",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "purchase"
  ],
  "models": [
    "purchase.order"
  ],
  "fields": [],
  "methods": [
    "purchase.order.button_confirm",
    "purchase.order.button_approve"
  ],
  "related_rules": [
    "EOC-ODO-003",
    "EOC-ODO-007",
    "EOC-AI-002"
  ],
  "related_knowledge": [
    "EOC-KB-INH-001",
    "EOC-KB-PUR-002"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.button_confirm",
      "lines": [
        714,
        727
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L714-L727",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder.button_approve",
      "lines": [
        704,
        708
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L708",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    }
  ],
  "keywords": [
    "business logic",
    "model workflow",
    "button_confirm",
    "state transitions"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Purchase confirmation and approval are implemented as server model methods. A buyer's confirmation evaluates approval allowance and either proceeds or sets a pending approval state.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Other installed addons may add transition side effects; review them before changing the model."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Model-owned business transitions

## Overview

- Purchase confirmation and approval are implemented as server model methods. A buyer's confirmation evaluates approval allowance and either proceeds or sets a pending approval state. (s1, s2)

## Correct usage and testing strategy

When extending a transition, map callers and side effects before changing the model. Test allowed and denied roles, state prerequisites, and the expected downstream documents.

## Known limitations

Other installed addons may add transition side effects; review them before changing the model.

## Related engineering rules

`EOC-ODO-003`, `EOC-ODO-007`, `EOC-AI-002`.

## Source evidence

- s1 — [PurchaseOrder.button_confirm](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L714-L727)
- s2 — [PurchaseOrder.button_approve](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L708)
