---
{
  "id": "EOC-KB-INH-001",
  "title": "Model inheritance and extension boundaries",
  "category": "core",
  "topic": "inheritance",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "purchase",
    "purchase_stock"
  ],
  "models": [
    "purchase.order"
  ],
  "fields": [],
  "methods": [
    "purchase.order.button_approve"
  ],
  "related_rules": [
    "EOC-ODO-003",
    "EOC-ODO-007"
  ],
  "related_knowledge": [
    "EOC-KB-REG-001",
    "EOC-KB-BE-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase_stock/models/purchase_order.py",
      "symbol": "PurchaseOrder.button_approve",
      "lines": [
        211,
        215
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:218ddcc74fa12211d10ff1ad9f28982f9e6c35c19ea5169ea88b84d925323aad"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel model definition",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    }
  ],
  "keywords": [
    "inheritance",
    "model extension",
    "_inherit",
    "override",
    "super"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "A companion addon can extend an existing model and call its parent method. The purchase_stock approval extension preserves the base approval call and adds picking creation.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "A companion addon shown in public source is not assumed installed."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Model inheritance and extension boundaries

## Overview

- A companion addon can extend an existing model and call its parent method. The purchase_stock approval extension preserves the base approval call and adds picking creation. (s1, s2)

## Correct usage and testing strategy

Find the ownership of the method and confirm all addon dependencies. Test the normal path and confirm that a custom override does not bypass the expected parent behavior.

## Known limitations

A companion addon shown in public source is not assumed installed.

## Related engineering rules

`EOC-ODO-003`, `EOC-ODO-007`.

## Source evidence

- s1 — [PurchaseOrder.button_approve](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215)
- s2 — [BaseModel model definition](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py)
