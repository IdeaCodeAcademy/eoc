---
{
  "id": "EOC-FUNC-001",
  "title": "Use the company that owns the business record",
  "category": "functional",
  "severity": "critical",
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
  "layer": "safety",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/sl/developer/howtos/company.html"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5479-L5501",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.with_company"
    }
  ],
  "related": [
    "EOC-SEC-002",
    "EOC-SEC-003",
    "EOC-FUNC-002"
  ],
  "paths": [
    "**/models/**",
    "**/security/**"
  ],
  "extensions": [
    ".py",
    ".xml",
    ".csv"
  ]
}
---

# Use the company that owns the business record

## Purpose

Keep configuration, related records, and operations inside the appropriate company boundary.

## Applicability

Company-dependent values, company-scoped records, mixed-company batches, and shared entities.

## Requirement

Resolve the owning company before applying business policy. Use its company context where company-dependent fields require it. Check related records for compatible ownership and keep record access and company-specific business permissions explicit.

## Rationale

The current company, enabled companies, and an order's owning company can differ. Each serves a different purpose.

## Compliant example

Evaluate an order owned by Company B using B's approval settings while Company A is active, then check the actor's approval scope for B.

## Non-compliant example

Use the active company threshold for every selected order in a batch that contains records from several companies.

## Exceptions

Some records are intentionally company-neutral. Document which fields and relationships can be shared and verify access in each participating company.

## Verification procedure

Exercise two companies with distinct setup, an actor with only one company, and a permitted actor with the other company active. Include a shared record if the model supports one.

## Related rules

See `EOC-SEC-002`, `EOC-SEC-003`, `EOC-FUNC-002`.

## Source references

[Odoo 20.0 multi-company guidelines](https://www.odoo.com/documentation/20.0/sl/developer/howtos/company.html). [Pinned Odoo 20.0 Community source for `BaseModel.with_company`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5479-L5501).

## Version applicability

Community Odoo 20.0 documents company context and consistency checks. Enterprise features and overrides need verification in the licensed project.
