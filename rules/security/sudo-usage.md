---
{
  "id": "EOC-SEC-003",
  "title": "Keep privileged record operations narrowly scoped",
  "category": "security",
  "severity": "high",
  "enforcement": "SHOULD_NOT",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/tutorials/restrict_data_access.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5442-L5470",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.sudo"
    }
  ],
  "related": [
    "EOC-SEC-001",
    "EOC-FUNC-001"
  ],
  "paths": [
    "**/models/**",
    "**/controllers/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Keep privileged record operations narrowly scoped

## Purpose

Preserve caller and company boundaries when a business flow requires elevated access.

## Applicability

Calls to `sudo()` or equivalent service contexts in Odoo business logic and integrations.

## Requirement

Avoid elevation when the ordinary caller or a scoped service role can perform the operation. If elevation is needed, establish authorization under the caller context first, restrict the recordset, company, values, and privileged step, and keep privileged records out of user-visible results.

## Rationale

Superuser mode changes access enforcement while retaining the caller identity. Broad elevation can combine records that normal access domains keep separate.

## Compliant example

After a manager's authorization is established for one request, a scoped internal step creates its system-owned audit entry. Subsequent user-visible work stays in the ordinary context.

## Non-compliant example

Run the full confirmation workflow in superuser mode to silence access errors.

## Exceptions

A target-verified framework hook or approved system invariant may require elevation. Document why the existing access model cannot perform that specific action safely.

## Verification procedure

Inspect each elevation and follow its input, output, record scope, and company context. Use ordinary-user tests to confirm intended outcomes and denied operations without production access.

## Related rules

See `EOC-SEC-001`, `EOC-FUNC-001`.

## Source references

[Odoo 20.0 data access tutorial](https://www.odoo.com/documentation/20.0/developer/tutorials/restrict_data_access.html). [Pinned Odoo 20.0 Community source for `BaseModel.sudo`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5442-L5470).

## Version applicability

The cited behavior is verified in Community Odoo 20.0. Evaluate each Enterprise caller and its effective company context separately.
