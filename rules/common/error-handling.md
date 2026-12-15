---
{
  "id": "EOC-COM-006",
  "title": "Make failures actionable and preserve original causes",
  "category": "common",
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
  "evidence": "NOT_APPLICABLE",
  "layer": "general",
  "global": false,
  "sources": [
    {
      "url": "https://docs.python.org/3/tutorial/errors.html#exception-chaining"
    }
  ],
  "related": [
    "EOC-ODO-013",
    "EOC-ODO-016"
  ],
  "extensions": [
    ".py",
    ".js"
  ]
}
---

# Make failures actionable and preserve original causes

## Purpose

Report errors to the right caller without hiding failures or exposing sensitive information.

## Applicability

Model operations, jobs, imports, integrations, and UI flows that can fail.

## Requirement

Validate expected failures close to the operation and give users an actionable, translatable message where appropriate. Catch only exceptions the caller can handle and preserve the cause for debugging in a protected diagnostic channel. Keep secret values and customer data out of messages and logs. Use the framework transaction semantics for failed writes.

## Rationale

Silent failures leave callers with misleading success and may let partial changes persist.

## Compliant example

Reject an invalid input with a short message about the violated rule. On a known external timeout, keep diagnostic context with redaction and apply the operation's defined retry policy.

## Non-compliant example

Catch every exception in a batch loop, report success, and include the entire request body in a log line.

## Exceptions

An explicitly designed best-effort batch may continue after isolated item failures. Restore each item's state before reporting its outcome.

## Verification procedure

Review exception boundaries and result reporting. Trigger a representative expected failure and confirm the message, diagnostics, and persistent state.

## Related rules

See `EOC-ODO-013`, `EOC-ODO-016`.

## Source references

- [EOC evidence and validation policy](../../AGENTS.md).
- [Python exception chaining](https://docs.python.org/3/tutorial/errors.html#exception-chaining).

## Version applicability

Applies to all supported series and both editions.
