---
{
  "id": "EOC-KB-TEST-001",
  "title": "Odoo testing architecture and evidence boundaries",
  "category": "testing",
  "topic": "architecture",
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
    "TransactionCase",
    "HttpCase"
  ],
  "related_rules": [
    "EOC-TEST-001",
    "EOC-TEST-002",
    "EOC-TEST-003",
    "EOC-TEST-004"
  ],
  "related_knowledge": [
    "EOC-KB-TX-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/tests/common.py",
      "symbol": "TransactionCase",
      "lines": [
        1305,
        1305
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L1305",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:40628d46a40582e882d68d8a71ae31f3c47aa506942dc7e683a0101db7ad5d45"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/tests/common.py",
      "symbol": "HttpCase",
      "lines": [
        2622,
        2622
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L2622",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:40628d46a40582e882d68d8a71ae31f3c47aa506942dc7e683a0101db7ad5d45"
    }
  ],
  "keywords": [
    "testing architecture",
    "TransactionCase",
    "HttpCase",
    "browser tests",
    "test tags"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The Odoo test framework supplies transaction-backed cases and HTTP-oriented cases. Test paths can cover model invariants independently from client or HTTP behavior.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The EOC test suite verifies the knowledge engine; it does not run these Odoo cases."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Odoo testing architecture and evidence boundaries

## Overview

- The Odoo test framework supplies transaction-backed cases and HTTP-oriented cases. Test paths can cover model invariants independently from client or HTTP behavior. (s1, s2)

## Correct usage and testing strategy

Design tests around observable invariants with synthetic records, an identified Odoo database, and the least privilege needed. Record the command and output. Keep source inspection separate from observed test results.

## Known limitations

The EOC test suite verifies the knowledge engine; it does not run these Odoo cases.

## Related engineering rules

`EOC-TEST-001`, `EOC-TEST-002`, `EOC-TEST-003`, `EOC-TEST-004`.

## Source evidence

- s1 — [TransactionCase](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L1305)
- s2 — [HttpCase](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L2622)
