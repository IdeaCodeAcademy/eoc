---
{
  "id": "EOC-KB-FIELD-001",
  "title": "Computed fields, stored values, inverses, and related fields",
  "category": "core",
  "topic": "fields",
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
  "fields": [
    "purchase.order.amount_total",
    "purchase.order.amount_untaxed"
  ],
  "methods": [
    "depends"
  ],
  "related_rules": [
    "EOC-ODO-008",
    "EOC-ODO-004",
    "EOC-TEST-003"
  ],
  "related_knowledge": [
    "EOC-KB-ORM-002",
    "EOC-KB-DEC-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/fields.py",
      "symbol": "Field",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:990bc91296bba15e52a63dad0dda583a537f5acf08cd6a2c91403fa852929dac"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/decorators.py",
      "symbol": "depends",
      "lines": [
        209,
        233
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L209-L233",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c03349d08454da15eae8d8f7f81bc7f0050affb6f513020f9033258429afb865"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/models/purchase_order.py",
      "symbol": "PurchaseOrder amount fields",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:66fbc03686df6b7995ebaa9e40f46fe5d72ba77643191387bff9010aaa5cf90f"
    }
  ],
  "keywords": [
    "computed fields",
    "computed field",
    "depends",
    "store",
    "inverse",
    "related"
  ],
  "aliases": [
    "တွက်ချက် field"
  ],
  "claims": [
    {
      "id": "c1",
      "text": "A compute function assigns a value to each record; dependency metadata drives recomputation when required inputs change.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    },
    {
      "id": "c2",
      "text": "Stored computed fields persist computed values. Purchase totals are a concrete stored example. An inverse handles write-back to the input data, while related fields follow a field path.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s3"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The example identifies the upstream module's definitions. Business applicability and security of exposing one of those fields require separate review."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Computed fields, stored values, inverses, and related fields

## Overview

- A compute function assigns a value to each record; dependency metadata drives recomputation when required inputs change. (s1, s2)
- Stored computed fields persist computed values. Purchase totals are a concrete stored example. An inverse handles write-back to the input data, while related fields follow a field path. (s1, s3)

## Correct usage and testing strategy

Before adding a duplicated total, inspect existing fields and dependencies. Test create, edit of a dependency, multi-record recomputation, and upgrade behavior for stored data. If an inverse is added, test the input/output round trip.

## Known limitations

The example identifies the upstream module's definitions. Business applicability and security of exposing one of those fields require separate review.

## Related engineering rules

`EOC-ODO-008`, `EOC-ODO-004`, `EOC-TEST-003`.

## Source evidence

- s1 — [Field](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields.py)
- s2 — [depends](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L209-L233)
- s3 — [PurchaseOrder amount fields](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py)
