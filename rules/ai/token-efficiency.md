---
{
  "id": "EOC-AI-006",
  "title": "Load the smallest relevant rule and source set",
  "category": "ai",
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
    "EOC-AI-005",
    "EOC-AI-001"
  ]
}
---

# Load the smallest relevant rule and source set

## Purpose

Keep the context budget available for the current task and its evidence.

## Applicability

Rule selection, code search, source retrieval, and handoff writing.

## Requirement

Apply the selected rule IDs and applicable mandatory rules. Start with file paths, metadata, and symbols, then load only the sections and source needed for this stage. Expand the set when a discovered dependency changes applicability.

## Rationale

Progressive loading supports review without losing high-priority constraints in a large prompt.

## Compliant example

Select backend rules and read the target ORM method and access declarations before widening the search.

## Non-compliant example

Paste the complete rule library and unrelated addon trees into each prompt.

## Exceptions

A justified audit can cover more source. Keep a scoped inventory and retain references rather than repeating large excerpts.

## Verification procedure

Record selected IDs and why larger excerpts were needed. Verify mandatory controls remain in scope.

## Related rules

See `EOC-AI-005` and `EOC-AI-001`.

## Source references

[Progressive skill loading](../../skills/README.md).

## Version applicability

All series and editions.
