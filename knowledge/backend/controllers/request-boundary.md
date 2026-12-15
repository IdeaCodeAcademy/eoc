---
{
  "id": "EOC-KB-BE-003",
  "title": "Request controllers and ORM authorization boundaries",
  "category": "backend",
  "topic": "controllers",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "web"
  ],
  "models": [],
  "fields": [],
  "methods": [
    "call_kw",
    "check_access"
  ],
  "related_rules": [
    "EOC-ODO-016",
    "EOC-SEC-004",
    "EOC-SEC-001"
  ],
  "related_knowledge": [
    "EOC-KB-ORM-001",
    "EOC-KB-SEC-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/controllers/dataset.py",
      "symbol": "DataSet.call_kw",
      "lines": [
        28,
        32
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/controllers/dataset.py#L28-L32",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:430f0047b8a90873b5b8d45df52d1416614f9b83e2a5a50158f998fd4803a8cf"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.check_access",
      "lines": [
        3445,
        3445
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3445",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    }
  ],
  "keywords": [
    "controllers",
    "HTTP",
    "JSON RPC",
    "route",
    "server authorization"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The web dataset controller declares an authenticated route and delegates the model operation through the request environment. Model-level access remains a separate layer.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Route authentication by itself does not prove the caller may act on the affected records."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Request controllers and ORM authorization boundaries

## Overview

- The web dataset controller declares an authenticated route and delegates the model operation through the request environment. Model-level access remains a separate layer. (s1, s2)

## Correct usage and testing strategy

Choose route options appropriate to the intended interaction and ensure the called operation validates authorization and inputs on the server. Test normal and denied inputs with disposable project data.

## Known limitations

Route authentication by itself does not prove the caller may act on the affected records.

## Related engineering rules

`EOC-ODO-016`, `EOC-SEC-004`, `EOC-SEC-001`.

## Source evidence

- s1 — [DataSet.call_kw](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/controllers/dataset.py#L28-L32)
- s2 — [BaseModel.check_access](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3445)
