---
{
  "id": "EOC-COM-002",
  "title": "Follow the local style and keep control flow readable",
  "category": "common",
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
  "sources": [
    {
      "url": "https://peps.python.org/pep-0008/"
    }
  ],
  "related": [
    "EOC-COM-003",
    "EOC-ODO-003"
  ],
  "extensions": [
    ".py",
    ".js",
    ".xml",
    ".scss"
  ]
}
---

# Follow the local style and keep control flow readable

## Purpose

Keep new code consistent with nearby code and easy to review.

## Applicability

New code and changed lines in addon source, tests, and supporting tooling.

## Requirement

Follow the repository's formatter, linter, import style, and module conventions. Prefer direct control flow and descriptive identifiers. Add comments for decisions or constraints that the code alone cannot communicate. Keep formatting churn outside a behavior patch.

## Rationale

Consistent conventions make a behavioral diff readable and reduce the effort to maintain it.

## Compliant example

Use the surrounding method's validation and import style. Document why a verified legacy API contract requires a seemingly redundant option.

## Non-compliant example

Rename and reformat every method in a module while fixing one missing validation check.

## Exceptions

Apply a broader formatting change when the repository requires it and the change can be independently reviewed.

## Verification procedure

Run the repository's applicable formatting and lint checks. Review changed lines for unrelated reformatting, hidden side effects, and nested control flow.

## Related rules

See `EOC-COM-003`, `EOC-ODO-003`.

## Source references

- [PEP 8](https://peps.python.org/pep-0008/), a Python convention reference.
- [EOC contribution conventions](../../CONTRIBUTING.md).

## Version applicability

Applies to all supported series and both editions.
