---
{
  "id": "EOC-INT-001",
  "title": "Verify and scope the external API contract",
  "category": "integration",
  "severity": "high",
  "enforcement": "MUST",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/external_api.html",
      "version": "20.0"
    }
  ],
  "related": [
    "EOC-SEC-001",
    "EOC-SEC-006",
    "EOC-INT-003",
    "EOC-MIG-003"
  ],
  "paths": [
    "**/controllers/**",
    "**/services/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Verify and scope the external API contract

## Purpose

Make Odoo integrations depend on an explicit, least-privilege contract for the target deployment.

## Applicability

New or modified external callers, service users, API endpoints, and version transitions.

## Requirement

Verify that the endpoint and intended model operation are available on the target deployment. Scope the integration identity and company access, validate requests and responses, and define timeouts and safe retry behavior. Keep a business unit that requires atomicity in a single supported server operation.

## Rationale

API availability and model exposure vary by deployment. A chain of separate JSON-2 calls cannot provide one shared database transaction.

## Compliant example

Verify a purchase integration's allowed service user and confirm-order action on a disposable target, then assert the expected response and resulting state.

## Non-compliant example

Reuse an administrator credential and assume that several consecutive API calls have one shared transaction.

## Exceptions

A maintained existing protocol may remain during a documented migration window. Record the supported target range, client obligations, and cutover tests.

## Verification procedure

Check the target's published API and actual endpoint availability. Test a scoped service identity, denied permissions, timeouts, and an observable business result. Keep credentials out of artifacts.

## Related rules

See `EOC-SEC-001`, `EOC-SEC-006`, `EOC-INT-003`, `EOC-MIG-003`.

## Source references

[Odoo 20.0 External JSON-2 API](https://www.odoo.com/documentation/20.0/developer/reference/external_api.html).

## Version applicability

JSON-2 transaction behavior is documented for Odoo 20.0. Verify availability, plan constraints, installed endpoints, and licensed extensions on the target.
