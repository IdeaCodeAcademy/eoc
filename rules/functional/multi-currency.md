---
{
  "id": "EOC-FUNC-002",
  "title": "Compare monetary amounts in an explicit currency",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L289-L321",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/res_currency.py",
      "symbol": "ResCurrency.compare_amounts"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L348-L378",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/res_currency.py",
      "symbol": "ResCurrency._convert"
    }
  ],
  "related": [
    "EOC-FUNC-001",
    "EOC-FUNC-004"
  ],
  "paths": [
    "**/models/**",
    "**/report/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Compare monetary amounts in an explicit currency

## Purpose

Make prices, totals, and amount-based decisions consistent across company and document currencies.

## Applicability

Money comparisons, exchange-rate conversion, threshold checks, and financial reports.

## Requirement

State the source and target currencies, owning company, rate date, and rounding policy. Use verified Odoo currency conversion and comparison methods where they match the approved rule. Compare the measured amount and threshold in the same currency and precision.

## Rationale

Currency precision and the effective rate date affect equality and can change an approval or accounting outcome.

## Compliant example

For a company-currency approval threshold, convert the order total using the agreed rate date and compare using the selected company currency's rounding.

## Non-compliant example

Compare a document amount directly against a threshold stored in another currency or impose two decimal places on every currency.

## Exceptions

A contract may define intermediate or alternative precision. Document the rule and its rounding boundary before implementation.

## Verification procedure

Test below, equal, and above the threshold, including currency precisions that differ and rates on two dates. Include a mixed-company context if company-specific rates apply.

## Related rules

See `EOC-FUNC-001`, `EOC-FUNC-004`.

## Source references

[Pinned Odoo 20.0 Community source for `ResCurrency.compare_amounts`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L289-L321). [Pinned Odoo 20.0 Community source for `ResCurrency._convert`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L348-L378).

## Version applicability

The cited `res.currency` methods are verified in Community Odoo 20.0. Rate policies, source data, and licensed overrides need project evidence.
