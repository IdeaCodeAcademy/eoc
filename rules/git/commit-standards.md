---
{
  "id": "EOC-GIT-002",
  "title": "Write focused Odoo commit messages",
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
      "url": "https://www.odoo.com/documentation/20.0/contributing/development/git_guidelines.html",
      "version": "20.0"
    }
  ],
  "related": [
    "EOC-GIT-003"
  ]
}
---

# Write focused Odoo commit messages

## Purpose

Make the reason for a change apparent in review and history.

## Applicability

Commits intended for an official Odoo 20.0 contribution.

## Requirement

Use the upstream tag, module, and concise subject format. Explain the reason in the body. Reference an actual ticket or regression where available.

## Rationale

Knowing why a behavior changed is necessary when later compatibility decisions revisit it.

## Compliant example

Use `[FIX] purchase: preserve company rounding` with a body describing a reproducible boundary case.

## Non-compliant example

Use `fix stuff` to combine a behavior change with unrelated formatting.

## Exceptions

Follow a different project's published commit convention when the contribution targets that project.

## Verification procedure

Inspect the subject, scope, explanation, and referenced evidence. Compare with the target contribution guide.

## Related rules

See `EOC-GIT-003`.

## Source references

[Odoo 20.0 Git guidelines](https://www.odoo.com/documentation/20.0/contributing/development/git_guidelines.html).

## Version applicability

Official Odoo 20.0 Community and Enterprise contributions.
