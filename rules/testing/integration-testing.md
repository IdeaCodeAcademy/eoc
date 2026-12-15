---
{
  "id": "EOC-TEST-002",
  "title": "Test boundary behavior through representative entry points",
  "category": "testing",
  "severity": "high",
  "enforcement": "SHOULD",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "runtime",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L2622-L2637",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/tests/common.py",
      "symbol": "HttpCase"
    }
  ],
  "related": [
    "EOC-SEC-002",
    "EOC-INT-001",
    "EOC-TEST-001"
  ],
  "paths": [
    "**/tests/**",
    "**/controllers/**"
  ],
  "extensions": [
    ".py",
    ".js"
  ]
}
---

# Test boundary behavior through representative entry points

## Purpose

Verify that collaborating Odoo components enforce the same externally observable business contract.

## Applicability

Behavior crossing addon, HTTP, UI, scheduled action, or external service boundaries.

## Requirement

Exercise relevant entry points with representative installed dependencies, user roles, and company settings on an authorized disposable target. Assert observable responses and persisted state or downstream artifacts. Stub unrelated external systems where this preserves the integration contract being tested.

## Rationale

A passing model assertion can miss route behavior, dependency load order, or a side effect created by another installed addon.

## Compliant example

Confirm a purchase through its actual boundary and check both the expected order state and the receipt behavior from the installed stock addon.

## Non-compliant example

Treat a route's HTTP status as sole evidence when the response body can carry a business error.

## Exceptions

When the external sandbox is unavailable, verify the local contract with a stub and label end-to-end behavior unverified.

## Verification procedure

Record target edition, database, addons, command, test selection, runtime outcome, and the exact behavior asserted.

## Related rules

See `EOC-SEC-002`, `EOC-INT-001`, `EOC-TEST-001`.

## Source references

[Odoo 20.0 testing reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/testing.html). [Pinned Odoo 20.0 Community source for `HttpCase`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tests/common.py#L2622-L2637).

## Version applicability

The cited Odoo 20.0 `HttpCase` supports HTTP integration tests. Full compatibility depends on the target deployment and installed addons.
