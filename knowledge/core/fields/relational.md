---
{
  "id": "EOC-KB-FIELD-002",
  "title": "Relational field shapes and company-aware links",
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
  "modules": [],
  "models": [],
  "fields": [],
  "methods": [],
  "related_rules": [
    "EOC-ODO-004",
    "EOC-FUNC-001"
  ],
  "related_knowledge": [
    "EOC-KB-FIELD-001",
    "EOC-KB-SEC-002"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/fields_relational.py",
      "symbol": "Many2one",
      "lines": [
        208,
        208
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py#L208",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:60bc0ae69028502301c3112a263e2f7f4835b2d5a442ea717cc052f212a05d56"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/fields_relational.py",
      "symbol": "One2many",
      "lines": [
        899,
        899
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py#L899",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:60bc0ae69028502301c3112a263e2f7f4835b2d5a442ea717cc052f212a05d56"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/fields_relational.py",
      "symbol": "Many2many",
      "lines": [
        1242,
        1242
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py#L1242",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:60bc0ae69028502301c3112a263e2f7f4835b2d5a442ea717cc052f212a05d56"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel company checks",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    }
  ],
  "keywords": [
    "relational fields",
    "many2one",
    "one2many",
    "many2many",
    "inverse relation",
    "check_company"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Many-to-one links one related record; one-to-many uses a corresponding inverse relationship; many-to-many links sets of records through a relation.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    },
    {
      "id": "c2",
      "text": "Company-aware linkage is a separate constraint from model access and must be considered on the fields that carry a company boundary.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s4"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "A shared relation is project-specific. Do not add an access bypass to repair an incompatible target relation."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Relational field shapes and company-aware links

## Overview

- Many-to-one links one related record; one-to-many uses a corresponding inverse relationship; many-to-many links sets of records through a relation. (s1, s2, s3)
- Company-aware linkage is a separate constraint from model access and must be considered on the fields that carry a company boundary. (s1, s4)

## Correct usage and testing strategy

On an existing company-scoped relation, test allowed same-company linkage, intended shared records, and a denied cross-company link. Check what a relation update does to related records before designing import behavior.

## Known limitations

A shared relation is project-specific. Do not add an access bypass to repair an incompatible target relation.

## Related engineering rules

`EOC-ODO-004`, `EOC-FUNC-001`.

## Source evidence

- s1 — [Many2one](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py#L208)
- s2 — [One2many](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py#L899)
- s3 — [Many2many](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_relational.py#L1242)
- s4 — [BaseModel company checks](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py)
