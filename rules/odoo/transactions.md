---
{
  "id": "EOC-ODO-013",
  "title": "Preserve the framework transaction boundary",
  "category": "odoo",
  "severity": "critical",
  "enforcement": "MUST_NOT",
  "versions": [
    "20.0"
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/sql_db.py",
      "symbol": "Cursor.savepoint"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/sql_db.py",
      "symbol": "Cursor.commit"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/retrying.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/http/retrying.py",
      "symbol": "retrying"
    }
  ],
  "related": [
    "EOC-COM-006",
    "EOC-ODO-015"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Preserve the framework transaction boundary

## Purpose

Preserve atomicity and consistent failure recovery for business operations.

## Applicability

Model methods, controllers, wizards, integrations, and jobs that modify persistent data.

## Requirement

Do not manually commit framework-managed work in ordinary business methods. Keep related changes inside the same transaction. Use a narrow savepoint around a recoverable suboperation when the outer operation intentionally continues.

## Rationale

A mid-operation commit can make earlier writes permanent after a later error. A savepoint limits recovery to a known suboperation within the same transaction.

## Compliant example

When a PO transition and its local audit record must succeed together, let the framework commit at its boundary and propagate both operations' errors.

## Non-compliant example

Commit a confirmed PO before creating its required audit record and then return a handled error if the second operation fails.

## Exceptions

An explicitly owned transaction or a verified cron progress API can define a durable batch boundary. Document why partial progress is valid, how retries resume, and who owns rollback.

## Verification procedure

Identify cursor ownership, explicit commits, savepoint scope, and external side effects. Inject a representative business failure in a disposable environment and confirm durable state matches the intended boundary.

## Related rules

See `EOC-COM-006`, `EOC-ODO-015`.

## Source references

- [Odoo 20.0 `Cursor.savepoint`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py).
- [Odoo 20.0 `Cursor.commit`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/sql_db.py).
- [Odoo 20.0 `retrying`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/retrying.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
