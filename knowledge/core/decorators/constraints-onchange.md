---
{
  "id": "EOC-KB-DEC-001",
  "title": "Constraints, field dependencies, and form onchange",
  "category": "core",
  "topic": "decorators",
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
    "constrains",
    "onchange",
    "depends"
  ],
  "related_rules": [
    "EOC-ODO-006",
    "EOC-ODO-009",
    "EOC-ODO-010",
    "EOC-DB-001"
  ],
  "related_knowledge": [
    "EOC-KB-FIELD-001",
    "EOC-KB-ORM-002"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/decorators.py",
      "symbol": "constrains",
      "lines": [
        53,
        53
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L53",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c03349d08454da15eae8d8f7f81bc7f0050affb6f513020f9033258429afb865"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/decorators.py",
      "symbol": "onchange",
      "lines": [
        150,
        150
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L150",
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
      "path": "odoo/orm/table_objects.py",
      "symbol": "Constraint",
      "lines": [
        88,
        88
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py#L88",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:23a9c603efd16cd4bae080ff88c02bd0f05df193dc473c9e6886051e5eb7d7a1"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/decorators.py",
      "symbol": "depends",
      "lines": [
        209,
        209
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L209",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c03349d08454da15eae8d8f7f81bc7f0050affb6f513020f9033258429afb865"
    }
  ],
  "keywords": [
    "constraints",
    "onchange",
    "decorators",
    "SQL constraint",
    "depends"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Dependency declarations, Python constraints, and onchange registrations are distinct mechanisms; onchange uses form-side pseudo-record semantics.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s4"
      ]
    },
    {
      "id": "c2",
      "text": "The ORM also supports declaring SQL constraints, which cover durable database invariants where appropriate.",
      "status": "VERIFIED",
      "sources": [
        "s3"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The applicable constraint depends on the data contract and upgrade state, not on the display widget."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Constraints, field dependencies, and form onchange

## Overview

- Dependency declarations, Python constraints, and onchange registrations are distinct mechanisms; onchange uses form-side pseudo-record semantics. (s1, s2, s4)
- The ORM also supports declaring SQL constraints, which cover durable database invariants where appropriate. (s3)

## Correct usage and testing strategy

Keep form convenience in onchange, but validate an invariant through a constraint or server business method. Exercise form input and a non-UI create or write in the test plan.

## Known limitations

The applicable constraint depends on the data contract and upgrade state, not on the display widget.

## Related engineering rules

`EOC-ODO-006`, `EOC-ODO-009`, `EOC-ODO-010`, `EOC-DB-001`.

## Source evidence

- s1 — [constrains](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L53)
- s2 — [onchange](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L150)
- s3 — [Constraint](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/table_objects.py#L88)
- s4 — [depends](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L209)
