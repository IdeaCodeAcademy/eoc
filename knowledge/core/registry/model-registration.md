---
{
  "id": "EOC-KB-REG-001",
  "title": "Registry and model registration",
  "category": "core",
  "topic": "registry",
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
    "EOC-ODO-002",
    "EOC-ODO-003"
  ],
  "related_knowledge": [
    "EOC-KB-ARC-001",
    "EOC-KB-ORM-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/registry.py",
      "symbol": "Registry",
      "lines": [
        86,
        102
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/registry.py#L86-L102",
      "verified_on": "2026-12-14",
      "method": "source-inspection"
    },
    {
      "id": "s2",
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
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/modules/loading.py",
      "symbol": "load_modules",
      "lines": [
        320,
        320
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/loading.py#L320",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:87758ad06cd28b24b2c67eb85ff0aa3b47f699c93cb91c60a9981af20547525c"
    }
  ],
  "keywords": [
    "registry",
    "model registration",
    "database registry",
    "addon loading"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The registry is keyed by database and maps technical model names to model classes. An ORM environment gives request-side access to the registry, while module loading builds the database's model set.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Source inspection does not show which registry a particular worker has loaded."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Registry and model registration

## Overview

- The registry is keyed by database and maps technical model names to model classes. An ORM environment gives request-side access to the registry, while module loading builds the database's model set. (s1, s2, s3)

## Correct usage and testing strategy

When a model is missing, establish the active database, installed addon and dependency paths, and import registration before assuming an API was removed. Test with the correct installed set.

## Known limitations

Source inspection does not show which registry a particular worker has loaded.

## Related engineering rules

`EOC-ODO-002`, `EOC-ODO-003`.

## Source evidence

- s1 — [Registry](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/registry.py#L86-L102)
- s2 — [Environment](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py#L45-L58)
- s3 — [load_modules](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/loading.py#L320)
