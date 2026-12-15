---
{
  "id": "EOC-GIT-001",
  "title": "Use the correct base for an upstream contribution",
  "category": "git",
  "severity": "medium",
  "enforcement": "SHOULD",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "source",
  "status": "active",
  "authority": "official_odoo",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/contributing/development.html",
      "version": "20.0"
    }
  ],
  "related": [
    "EOC-GIT-002"
  ]
}
---

# Use the correct base for an upstream contribution

## Purpose

Keep an Odoo contribution aligned with the upstream target and its stability policy.

## Applicability

Changes intended for the official Odoo repositories.

## Requirement

Check the verified target branch and upstream eligibility. Follow the branch naming convention in the target contribution guide and keep the contribution focused.

## Rationale

An inappropriate base can import unrelated behavior and invalidate review evidence.

## Compliant example

For a correction targeting the official 20.0 branch, use a dedicated topic branch such as `20.0-fix-order-rounding`.

## Non-compliant example

Start a 20.0 bug fix from the tip of a different series and leave the intended merge target implicit.

## Exceptions

For a private project, use its published branching policy and record the upstream baseline separately.

## Verification procedure

Compare the merge base and intended target. Check the topic name and repository-specific rules before publishing.

## Related rules

See `EOC-GIT-002`.

## Source references

[Odoo 20.0 contribution workflow](https://www.odoo.com/documentation/20.0/contributing/development.html).

## Version applicability

Official Odoo 20.0 Community and Enterprise contributions.
