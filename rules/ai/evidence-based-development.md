---
{
  "id": "EOC-AI-003",
  "title": "Trace decisions and test outcomes to evidence",
  "category": "ai",
  "severity": "critical",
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
  "evidence": "NOT_APPLICABLE",
  "layer": "safety",
  "global": true,
  "sources": [],
  "related": [
    "EOC-AI-004",
    "EOC-TEST-003"
  ]
}
---

# Trace decisions and test outcomes to evidence

## Purpose

Make the result reproducible by a reviewer or future assistant.

## Applicability

Plans, implementation reports, test summaries, reviews, and handoffs.

## Requirement

Tag acceptance criteria with observed source, a qualified inference, or an unresolved question. Record assumptions, actual change status, test environment and outcome, and known limitations. Use PASS only for executed checks with supporting output.

## Rationale

A criterion linked to a specific revision and test can be reevaluated when either changes.

## Compliant example

Record AC-02 as source-confirmed at the pinned revision and mark its Docker integration check NOT RUN.

## Non-compliant example

Describe a suggested command as passing, or omit the unverified cases from the summary.

## Exceptions

A manual review can produce source evidence. Its outcome must remain distinct from a runtime result.

## Verification procedure

Compare the report to observed tool results, inspected symbols, and requested criteria. Look for limitations and tests left to run.

## Related rules

See `EOC-AI-004` and `EOC-TEST-003`.

## Source references

[Phase acceptance evidence policy](../../docs/phase-acceptance.md).

## Version applicability

All series and editions.
