---
{
  "id": "EOC-GIT-003",
  "title": "Review the actual diff against the agreed criteria",
  "category": "git",
  "severity": "medium",
  "enforcement": "SHOULD",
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
  "evidence": "NOT_APPLICABLE",
  "layer": "general",
  "global": false,
  "sources": [],
  "related": [
    "EOC-AI-003",
    "EOC-TEST-003"
  ]
}
---

# Review the actual diff against the agreed criteria

## Purpose

Give reviewers a concrete basis to approve a change.

## Applicability

Patch reviews and release evidence preparation.

## Requirement

Review the actual diff and affected callers. Report findings by impact with rule or criterion ID, evidence, and a minimal correction. Describe unreviewed files or behavior.

## Rationale

A plan can be correct while the submitted patch has a different boundary or fallback.

## Compliant example

Tie a missing manager authorization check to its server method and AC-03.

## Non-compliant example

Approve a change from the pull request title without comparing the diff and affected tests.

## Exceptions

Partial reviews are useful when explicitly scoped and labeled.

## Verification procedure

Confirm reviewed revision, reviewed paths, findings, and tests against published evidence.

## Related rules

See `EOC-AI-003` and `EOC-TEST-003`.

## Source references

[EOC contributing guide](../../CONTRIBUTING.md).

## Version applicability

All series and editions.
