---
{
  "id": "EOC-ODO-011",
  "title": "Keep ORM operations in the correct user and company environment",
  "category": "odoo",
  "severity": "high",
  "enforcement": "MUST",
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
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/environments.py",
      "symbol": "Environment.company"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/environments.py",
      "symbol": "Environment.companies"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.with_company"
    }
  ],
  "related": [
    "EOC-ODO-012",
    "EOC-ODO-016"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Keep ORM operations in the correct user and company environment

## Purpose

Use the intended user, company, and transaction when reading or modifying records.

## Applicability

Company-dependent values, user-scoped actions, background jobs, wizards, and environment changes.

## Requirement

Use the caller's environment by default. Resolve and authorize the record's company before switching a recordset to that company. Keep environment switches scoped and distinguish them from granting permissions.

## Rationale

A user can have access to multiple companies. The active company changes context-sensitive values and may differ from the company that owns a record.

## Compliant example

When calculating a company-specific threshold, use the authorized PO company's context for configuration that depends on the active company.

## Non-compliant example

Compute policy for every company's records using the caller's active company or elevate access to make the mismatch disappear.

## Exceptions

A documented system workflow can use a dedicated service user. Verify its company scope, rights, and persistent effects.

## Verification procedure

Trace the record company, active company, and effective user at the operation. Test distinct companies under an account that may switch companies and an account restricted to one.

## Related rules

See `EOC-ODO-012`, `EOC-ODO-016`.

## Source references

- [Odoo 20.0 `Environment.company`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py).
- [Odoo 20.0 `Environment.companies`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py).
- [Odoo 20.0 `BaseModel.with_company`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
