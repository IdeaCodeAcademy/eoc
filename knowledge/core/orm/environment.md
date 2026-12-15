---
{
  "id": "EOC-KB-ORM-001",
  "title": "ORM environment and context propagation",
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
    "with_company",
    "with_context"
  ],
  "related_rules": [
    "EOC-ODO-011",
    "EOC-ODO-012",
    "EOC-FUNC-001"
  ],
  "related_knowledge": [
    "EOC-KB-REG-001",
    "EOC-KB-SEC-002"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/environments.py",
      "symbol": "Environment",
      "lines": [
        45,
        58
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py#L45-L58",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:810258e6566cac9861c0e293dafd5bafca11683ae9821717d1e9a68ba0b6ee63"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "with_company and with_context",
      "lines": [
        5479,
        5527
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5479-L5527",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    }
  ],
  "keywords": [
    "ORM environment",
    "context",
    "with_context",
    "with_company",
    "active company"
  ],
  "aliases": [
    "ပတ်ဝန်းကျင်"
  ],
  "claims": [
    {
      "id": "c1",
      "text": "The environment holds cursor, user, context, privilege mode, and access to the registry and transaction cache.",
      "status": "VERIFIED",
      "sources": [
        "s1"
      ]
    },
    {
      "id": "c2",
      "text": "Changing company or context creates a recordset in an adjusted environment; the method arguments determine the active company and context values.",
      "status": "VERIFIED",
      "sources": [
        "s2"
      ]
    }
  ],
  "relationships": [
    {
      "type": "depends_on",
      "target": "EOC-KB-REG-001"
    }
  ],
  "limitations": [
    "A context key can influence behavior but does not grant authority or establish company access."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# ORM environment and context propagation

## Overview

- The environment holds cursor, user, context, privilege mode, and access to the registry and transaction cache. (s1)
- Changing company or context creates a recordset in an adjusted environment; the method arguments determine the active company and context values. (s2)

## Correct usage and testing strategy

Prefer a narrow context adjustment at the boundary that needs it. Test an allowed and a denied user, then a record owned by a different allowed company.

## Known limitations

A context key can influence behavior but does not grant authority or establish company access.

## Related engineering rules

`EOC-ODO-011`, `EOC-ODO-012`, `EOC-FUNC-001`.

## Source evidence

- s1 — [Environment](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py#L45-L58)
- s2 — [with_company and with_context](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5479-L5527)
