---
{
  "id": "EOC-TEST-003",
  "title": "Link bug fixes to a reproducible regression test",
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
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/backend/testing.html",
      "version": "20.0"
    },
    {
      "url": "https://www.odoo.com/documentation/20.0/contributing/development.html"
    }
  ],
  "related": [
    "EOC-TEST-001",
    "EOC-TEST-002",
    "EOC-MIG-002"
  ],
  "paths": [
    "**/tests/**"
  ],
  "extensions": [
    ".py",
    ".js"
  ]
}
---

# Link bug fixes to a reproducible regression test

## Purpose

Demonstrate that a fix addresses its reported failure and protects the expected behavior.

## Applicability

Corrections to previously incorrect addon behavior, configuration, or integration contracts.

## Requirement

Capture the failure conditions and add or strengthen a test that would fail for the old behavior. Associate it with the bug or criterion. Where possible, verify the reproducer fails on the baseline and passes with the fix.

## Rationale

A test which already passed before the fix may exercise only the normal path and leave the original boundary unprotected.

## Compliant example

Reproduce the shortfall with an order equal to the approval threshold and assert it waits for manager approval.

## Non-compliant example

Add a passing buyer test only for an order far below the threshold when the reported issue concerns equality.

## Exceptions

When automation cannot reproduce an environment-specific failure, record why, the safest available manual reproduction, and which results were actually observed.

## Verification procedure

Review the scenario and assertion against the reported outcome. Record baseline and fixed outcomes separately and mark an unexecuted comparison `NOT RUN`.

## Related rules

See `EOC-TEST-001`, `EOC-TEST-002`, `EOC-MIG-002`.

## Source references

[Odoo 20.0 testing reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/testing.html). [Odoo 20.0 contribution workflow](https://www.odoo.com/documentation/20.0/contributing/development.html).

## Version applicability

The regression rule is version-independent. Odoo 20.0 references describe test mechanics and the contribution workflow.
