---
{
  "id": "EOC-SEC-005",
  "title": "Minimize project data in exported artifacts",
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
  "verification": "manual",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "safety",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/OWASP/CheatSheetSeries/blob/master/cheatsheets/Logging_Cheat_Sheet.md"
    }
  ],
  "related": [
    "EOC-SEC-006",
    "EOC-TEST-004"
  ]
}
---

# Minimize project data in exported artifacts

## Purpose

Protect customer and employee information that can escape a project's authorized boundary.

## Applicability

Logs, test fixtures, screenshots, issue attachments, support exports, model prompts, and handoff records.

## Requirement

Include only the data needed by the authorized audience. Prefer synthetic examples and redacted identifiers. Verify attachment and export scope. Keep licensed or private source and production data within their approved environment.

## Rationale

Debug traces, screenshots, and archives are often copied to wider channels and retained longer than the source system.

## Compliant example

Report the failing business state and a synthetic record reference, and keep the original support file in the access-controlled incident record.

## Non-compliant example

Attach a real customer order export to a public issue for a rounding demonstration.

## Exceptions

An approved incident or compliance workflow may require identifiable evidence. Share the minimum necessary through the authorized restricted channel and follow its retention policy.

## Verification procedure

Inspect outgoing data, archive contents, logs, and screenshots for customer identifiers, payloads, credentials, and proprietary source. Check the intended recipients and retention.

## Related rules

See `EOC-SEC-006`, `EOC-TEST-004`.

## Source references

[OWASP guidance on logging sensitive data](https://github.com/OWASP/CheatSheetSeries/blob/master/cheatsheets/Logging_Cheat_Sheet.md).

## Version applicability

Applies independently of Odoo version or edition. Project data classification and retention policy govern the implementation details.
