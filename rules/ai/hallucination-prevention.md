---
{
  "id": "EOC-AI-004",
  "title": "Use observed APIs, references, and tool output",
  "category": "ai",
  "severity": "critical",
  "enforcement": "MUST_NOT",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "source",
  "status": "active",
  "authority": "eoc",
  "evidence": "NOT_APPLICABLE",
  "layer": "safety",
  "global": true,
  "sources": [],
  "related": [
    "EOC-AI-001",
    "EOC-AI-003"
  ]
}
---

# Use observed APIs, references, and tool output

## Purpose

Prevent plausible details from becoming incorrect source or execution claims.

## Applicability

Answers, diffs, source citations, issue summaries, and test reports.

## Requirement

Never invent an Odoo API, source location, revision, documentation reference, terminal output, or execution status. Separate direct observations from hypotheses. Mark unknown facts and request the smallest artifact needed to verify them.

## Rationale

An invented method can produce a broken addon while an invented run hides the problem.

## Compliant example

Report that the Enterprise override is unavailable and identify the model method needed to decide applicability.

## Non-compliant example

Cite an uninspected method with guessed line numbers or claim a shell run succeeded without output.

## Exceptions

Clearly labeled pseudocode and fictional examples may illustrate a design without assuming that its symbols exist in Odoo.

## Verification procedure

Resolve each claim to inspected evidence. Recheck that edition and revision agree with the intended target.

## Related rules

See `EOC-AI-001` and `EOC-AI-003`.

## Source references

[Evidence record](../../docs/source-discovery.md).

## Version applicability

All series and editions.
