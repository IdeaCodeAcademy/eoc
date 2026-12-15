---
{
  "id": "EOC-KB-SEC-001",
  "title": "Access rights, record domains, and groups",
  "category": "security",
  "topic": "access-rights",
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
    "ir.access",
    "purchase.order"
  ],
  "fields": [],
  "methods": [
    "check_access"
  ],
  "related_rules": [
    "EOC-SEC-001",
    "EOC-SEC-002",
    "EOC-V20-001"
  ],
  "related_knowledge": [
    "EOC-KB-SEC-002",
    "EOC-KB-BE-003"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_access.py",
      "symbol": "IrAccess",
      "lines": [
        64,
        84
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L64-L84",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:e144d6d7fe1700e5937158cedd23c97b1a3b5f6a40821b863e33226198f24a51"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/security/ir.access.csv",
      "symbol": "purchase_order_comp_rule",
      "lines": [
        1,
        9
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L9",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4e2ec7ac5cd0326e20259e13726a5896e15ab4e3937aff2fd07cf012c6a4a12c"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "check_access",
      "lines": [
        3445,
        3445
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3445",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/__manifest__.py",
      "symbol": "data",
      "lines": [34, 34],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L34",
      "verified_on": "2026-12-15",
      "method": "source-inspection",
      "fingerprint": "sha256:c47bd359caa677b42c8b2ee0f702aa533bad488bed43438cb32bac2a55e76588"
    }
  ],
  "keywords": [
    "access rights",
    "record rules",
    "groups",
    "permissions",
    "ir.access",
    "security/ir.access.csv",
    "access csv header",
    "record visibility"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "At the pinned Odoo 20.0 Community revision, Purchase loads security/ir.access.csv with columns id,name,model_id,group_id/id,operation,domain. The plain model column uses a technical model name and the group reference column uses an XML ID. Group-bound rows grant operations and group-less domain rows restrict the listed operations.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s4"
      ]
    },
    {
      "id": "c2",
      "text": "Access checks are executed through model operations; UI filters and menu presentation are separate concerns.",
      "status": "VERIFIED",
      "sources": [
        "s3"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "A visible button or menu does not establish a server grant, and project overlays can change effective rules."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Access rights, record domains, and groups

## Overview

- At the pinned Odoo 20.0 Community revision, Purchase loads `security/ir.access.csv` with columns `id,name,model_id,group_id/id,operation,domain`. The plain model column uses a technical model name and the group reference column uses an XML ID. Group-bound rows grant operations and group-less domain rows restrict the listed operations. (s1, s2, s4)
- Access checks are executed through model operations; UI filters and menu presentation are separate concerns. (s3)

## Correct usage and testing strategy

Check create, read, write, and unlink separately where relevant. Include ordinary users, intended groups, allowed records, and denied records in an authorized fixture.

## Known limitations

A visible button or menu does not establish a server grant, and project overlays can change effective rules.

## Related engineering rules

`EOC-SEC-001`, `EOC-SEC-002`, `EOC-V20-001`.

## Source evidence

- s1 — [IrAccess](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L64-L84)
- s2 — [purchase_order_comp_rule](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L9)
- s3 — [check_access](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3445)
- s4 — [Purchase manifest data list](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L34)
