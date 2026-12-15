---
{
  "id": "EOC-TEST-001",
  "title": "Test business logic at the smallest faithful boundary",
  "category": "testing",
  "severity": "medium",
  "enforcement": "SHOULD",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/backend/testing.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L1305-L1319",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/tests/common.py",
      "symbol": "TransactionCase"
    }
  ],
  "related": [
    "EOC-TEST-002",
    "EOC-TEST-004"
  ],
  "paths": [
    "**/tests/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Test business logic at the smallest faithful boundary

## Purpose

Provide fast, deterministic evidence for an individual business rule or model behavior.

## Applicability

New or changed calculations, validations, model method behavior, or pure helpers.

## Requirement

Test pure calculations directly. Use an Odoo `TransactionCase` when the relevant behavior depends on ORM state or permissions. Assert business results with the smallest useful dataset and import addon test modules so the runner collects them.

## Rationale

A fast test can diagnose a specific mistake, while a standalone helper test cannot exercise Odoo access or persistence behavior.

## Compliant example

Test a pure threshold comparison with below, equal, and above amounts, then assert the resulting state in an ORM case if the transition depends on the model.

## Non-compliant example

Create a browser test for a pure calculation and assert the text of an implementation-specific log line.

## Exceptions

Some behavior only exists across addons or request boundaries. Cover that behavior at the integration level and avoid duplicating every assertion.

## Verification procedure

Review fixtures and assertions, then confirm that the selected test cases were actually collected and run. Report the exact test scope and result.

## Related rules

See `EOC-TEST-002`, `EOC-TEST-004`.

## Source references

[Odoo 20.0 testing reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/testing.html). [Pinned Odoo 20.0 Community source for `TransactionCase`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L1305-L1319).

## Version applicability

The cited test framework and `TransactionCase` are verified for Odoo 20.0 Community. Check the actual target when choosing tags or helpers.
