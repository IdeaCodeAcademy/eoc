---
{
  "id": "EOC-KB-ORM-002",
  "title": "Recordsets and CRUD method contracts",
  "category": "core",
  "topic": "orm",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [],
  "models": [],
  "fields": [],
  "methods": [
    "create",
    "write",
    "unlink",
    "model_create_multi"
  ],
  "related_rules": [
    "EOC-ODO-005",
    "EOC-ODO-006",
    "EOC-PERF-001"
  ],
  "related_knowledge": [
    "EOC-KB-ORM-001",
    "EOC-KB-CACHE-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "create",
      "lines": [
        4090,
        4090
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L4090",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "write",
      "lines": [
        3807,
        3807
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3807",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "unlink",
      "lines": [
        3660,
        3660
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3660",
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
      "path": "odoo/orm/decorators.py",
      "symbol": "model_create_multi",
      "lines": [
        327,
        327
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L327",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c03349d08454da15eae8d8f7f81bc7f0050affb6f513020f9033258429afb865"
    }
  ],
  "keywords": [
    "recordset",
    "CRUD",
    "create",
    "write",
    "unlink",
    "multiple records"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Core create accepts a batch of value mappings. The model-create-multi decorator handles single-mapping compatibility for decorated methods.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s4"
      ]
    },
    {
      "id": "c2",
      "text": "Write updates the selected recordset; unlink removes its records subject to model behavior and access checks.",
      "status": "VERIFIED",
      "sources": [
        "s2",
        "s3"
      ]
    }
  ],
  "relationships": [
    {
      "type": "depends_on",
      "target": "EOC-KB-ORM-001"
    }
  ],
  "limitations": [
    "Custom overrides can narrow allowed behavior while preserving core method contracts."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Recordsets and CRUD method contracts

## Overview

- Core create accepts a batch of value mappings. The model-create-multi decorator handles single-mapping compatibility for decorated methods. (s1, s4)
- Write updates the selected recordset; unlink removes its records subject to model behavior and access checks. (s2, s3)

## Correct usage and testing strategy

Exercise a multi-record update and a failed access check using a non-admin user. A method expecting one record should establish that contract explicitly.

## Known limitations

Custom overrides can narrow allowed behavior while preserving core method contracts.

## Related engineering rules

`EOC-ODO-005`, `EOC-ODO-006`, `EOC-PERF-001`.

## Source evidence

- s1 — [create](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L4090)
- s2 — [write](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3807)
- s3 — [unlink](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3660)
- s4 — [model_create_multi](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L327)
