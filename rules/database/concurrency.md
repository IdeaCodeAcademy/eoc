---
{
  "id": "EOC-DB-003",
  "title": "Make competing writes preserve business invariants",
  "category": "database",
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
  "evidence": "VERIFIED",
  "layer": "safety",
  "global": false,
  "sources": [
    {
      "url": "https://www.postgresql.org/docs/18/transaction-iso.html"
    },
    {
      "url": "https://www.odoo.com/documentation/20.0/contributing/development/coding_guidelines.html",
      "version": "20.0"
    }
  ],
  "related": [
    "EOC-DB-001",
    "EOC-INT-003"
  ],
  "paths": [
    "**/models/**",
    "**/tests/**"
  ],
  "extensions": [
    ".py",
    ".sql"
  ]
}
---

# Make competing writes preserve business invariants

## Purpose

Keep concurrent state transitions and retry outcomes consistent.

## Applicability

Reservations, single-use approvals, unique external references, and other operations with competing writers.

## Requirement

Identify the invariant and choose an atomic database constraint or a reviewed transaction strategy that enforces it. Keep framework-managed transaction boundaries intact. If the application retries, retry the whole relevant operation only for recognized transient failures, and make external effects safe across retries.

## Rationale

A read followed by a write in two overlapping transactions does not establish exclusive ownership. Partial retry can reuse stale assumptions.

## Compliant example

Two requests compete to allocate one inventory reservation and only the winning transaction can allocate it, with a defined outcome for the other request.

## Non-compliant example

Assume that an availability check alone reserves a unit for the current request.

## Exceptions

A proven serialized executor can supply the exclusivity when every writer follows that contract. Record the proof and its fallback behavior.

## Verification procedure

Use independent transactions in an authorized disposable database to exercise the race and retry cases. Verify persisted counts, states, and external effects after each outcome.

## Related rules

See `EOC-DB-001`, `EOC-INT-003`.

## Source references

[PostgreSQL transaction isolation reference](https://www.postgresql.org/docs/18/transaction-iso.html). [Odoo 20.0 coding guidelines](https://www.odoo.com/documentation/20.0/contributing/development/coding_guidelines.html).

## Version applicability

The concurrency invariant is independent of Odoo series. Verify isolation, lock strategy, and framework retry ownership on the named target.
