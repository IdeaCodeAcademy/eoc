---
{
  "id": "EOC-FUNC-003",
  "title": "Keep instants and business-local dates distinct",
  "category": "functional",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_temporal.py#L221-L244",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/fields_temporal.py",
      "symbol": "Datetime.context_timestamp"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_temporal.py#L133-L166",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/fields_temporal.py",
      "symbol": "Date.context_today"
    }
  ],
  "related": [
    "EOC-FUNC-001",
    "EOC-TEST-004"
  ],
  "paths": [
    "**/models/**",
    "**/controllers/**",
    "**/report/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Keep instants and business-local dates distinct

## Purpose

Make deadline and reporting behavior consistent across timezones.

## Applicability

Odoo Date and Datetime fields, schedules, cutoff computations, imports, and reports.

## Requirement

Define whether a value is an instant or a calendar date. Normalize external instants to the target's UTC datetime representation. Convert at display or business calculation boundaries using the intended user's or company's timezone. Preserve date-only values as dates.

## Rationale

A UTC instant can occur on different calendar dates for different users. A fixed offset cannot account for seasonal timezone changes.

## Compliant example

Calculate a company-local reporting day by converting its local start and end to UTC for the query window.

## Non-compliant example

Truncate UTC timestamps to date and assume they represent the same local day for all companies.

## Exceptions

A business requirement may explicitly use UTC calendar days. Document that choice and cover it with boundary tests.

## Verification procedure

Use a fixed clock and test around local midnight, a daylight-saving change where applicable, and operation in two relevant timezones.

## Related rules

See `EOC-FUNC-001`, `EOC-TEST-004`.

## Source references

[Odoo 20.0 ORM reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html). [Pinned Odoo 20.0 Community source for `Datetime.context_timestamp`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_temporal.py#L221-L244). [Pinned Odoo 20.0 Community source for `Date.context_today`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields_temporal.py#L133-L166).

## Version applicability

The target Date and Datetime helpers are verified from Community Odoo 20.0. Verify timezone settings and external format assumptions on the project.
