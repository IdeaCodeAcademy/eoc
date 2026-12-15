---
{
  "id": "EOC-KB-TX-001",
  "title": "Transaction boundaries and savepoints",
  "category": "core",
  "topic": "transactions",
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
    "retrying",
    "savepoint",
    "commit"
  ],
  "related_rules": [
    "EOC-ODO-013",
    "EOC-DB-003",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-ORM-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/http/retrying.py",
      "symbol": "retrying",
      "lines": [
        27,
        27
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/retrying.py#L27",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:48592a8dccc89349f1e784005c07b381ecc82e946cf4748eb5622bcee7ad2124"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/sql_db.py",
      "symbol": "Cursor.savepoint",
      "lines": [
        308,
        308
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py#L308",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:08792c47a4466b84793468cf78c8d69e06edd554ae9959213bba087399759422"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/sql_db.py",
      "symbol": "Cursor.commit",
      "lines": [
        554,
        554
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py#L554",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:08792c47a4466b84793468cf78c8d69e06edd554ae9959213bba087399759422"
    }
  ],
  "keywords": [
    "transaction",
    "savepoint",
    "rollback",
    "commit",
    "retry"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The HTTP request execution path has retry handling around database work. Cursor savepoints provide a bounded rollback mechanism within a transaction.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    },
    {
      "id": "c2",
      "text": "A cursor commit is a boundary with wider effects than a savepoint. Arbitrary commits inside model overrides can defeat rollback of the overall operation.",
      "status": "VERIFIED",
      "sources": [
        "s2",
        "s3"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Manual commit is not a general recovery strategy; scheduled work can have separately documented framework boundaries."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Transaction boundaries and savepoints

## Overview

- The HTTP request execution path has retry handling around database work. Cursor savepoints provide a bounded rollback mechanism within a transaction. (s1, s2)
- A cursor commit is a boundary with wider effects than a savepoint. Arbitrary commits inside model overrides can defeat rollback of the overall operation. (s2, s3)

## Correct usage and testing strategy

Inject an expected validation error in a controlled test and check that related writes roll back together. Design external effects for retry and use an appropriate authorized boundary.

## Known limitations

Manual commit is not a general recovery strategy; scheduled work can have separately documented framework boundaries.

## Related engineering rules

`EOC-ODO-013`, `EOC-DB-003`, `EOC-TEST-002`.

## Source evidence

- s1 — [retrying](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/retrying.py#L27)
- s2 — [Cursor.savepoint](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py#L308)
- s3 — [Cursor.commit](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py#L554)
