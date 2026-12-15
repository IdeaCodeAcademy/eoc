---
{
  "id": "EOC-TEST-004",
  "title": "Use isolated synthetic fixtures for Odoo validation",
  "category": "testing",
  "severity": "high",
  "enforcement": "MUST",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "safety",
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
    "EOC-SEC-005",
    "EOC-FUNC-003",
    "EOC-MIG-001"
  ],
  "paths": [
    "**/tests/**",
    "**/demo/**"
  ],
  "extensions": [
    ".py",
    ".xml",
    ".csv"
  ]
}
---

# Use isolated synthetic fixtures for Odoo validation

## Purpose

Keep tests reproducible and prevent production information from entering the test and agent surfaces.

## Applicability

Unit, integration, regression, migration, and fixture data used by EOC or addons.

## Requirement

Use minimal synthetic records, explicit references and permissions, and controlled time, currency, and locale where they affect the outcome. Run mutating validation only on an identified disposable target. Keep external effects isolated and clean up resources the framework does not manage.

## Rationale

Tests can silently depend on demo records or real customer data. Such dependencies make outcomes inconsistent across environments and can expose sensitive data.

## Compliant example

Create the company, test buyer, rate, and order records the approval test needs, using invented names and a controlled date.

## Non-compliant example

Import a production partner export so that tests can find existing vendors by name.

## Exceptions

An independently authorized upgrade rehearsal may use a restricted, sanitized copy when synthetic data cannot cover a production shape. Keep that data and its access inside the approved environment.

## Verification procedure

Run with only declared module dependencies and the intended fixtures. Review artifact contents, confirm deterministic outcomes, and verify that no external services or durable customer records were affected.

## Related rules

See `EOC-SEC-005`, `EOC-FUNC-003`, `EOC-MIG-001`.

## Source references

[Odoo 20.0 testing reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/testing.html). [Pinned Odoo 20.0 Community source for `TransactionCase`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L1305-L1319).

## Version applicability

The fixture and isolation requirements apply to all targets. Odoo 20.0 testing behavior is the cited design example.
