---
{
  "id": "EOC-SEC-004",
  "title": "Validate external input at the server boundary",
  "category": "security",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/tutorials/restrict_data_access.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/OWASP/CheatSheetSeries/blob/master/cheatsheets/Input_Validation_Cheat_Sheet.md"
    }
  ],
  "related": [
    "EOC-SEC-001",
    "EOC-INT-002"
  ],
  "paths": [
    "**/controllers/**"
  ],
  "extensions": [
    ".py",
    ".js"
  ]
}
---

# Validate external input at the server boundary

## Purpose

Prevent malformed or unauthorized data from becoming a business operation.

## Applicability

Public model actions, web forms, imports, RPC endpoints, and calls receiving integration payloads.

## Requirement

Validate the allowed fields, types, size, and business values on the server. Resolve record references under the intended user and company context. Build domains and mappings from known fields and operations. Use appropriate validation errors without disclosing sensitive values.

## Rationale

Interface controls improve feedback. Server-side validation is the shared boundary for callers that use other supported channels.

## Compliant example

A receipt import validates the external order reference and quantities, then verifies the user's access to the resolved order before it updates anything.

## Non-compliant example

Accept a raw client-provided value map as the write contract for a business action without verifying the allowed keys or the order's eligibility.

## Exceptions

Trusted internal helpers may consume a documented normalized representation from a verified boundary. Keep validation at every public entry point that can reach the helper.

## Verification procedure

Trace input from the public boundary into writes. In a disposable test, exercise valid synthetic data, invalid quantities, unknown fields, and inaccessible records. Confirm rejected inputs leave the state intact.

## Related rules

See `EOC-SEC-001`, `EOC-INT-002`.

## Source references

[Odoo 20.0 data access tutorial](https://www.odoo.com/documentation/20.0/developer/tutorials/restrict_data_access.html). [OWASP input validation guidance](https://github.com/OWASP/CheatSheetSeries/blob/master/cheatsheets/Input_Validation_Cheat_Sheet.md).

## Version applicability

The validation rule is version-independent. Inspect exact target access and input APIs when applying it to an Odoo series.
