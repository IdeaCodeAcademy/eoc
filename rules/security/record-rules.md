---
{
  "id": "EOC-SEC-002",
  "title": "Enforce record scope for each protected operation",
  "category": "security",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/tutorials/restrict_data_access.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L64-L86",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_access.py",
      "symbol": "IrAccess"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/security/ir.access.csv",
      "symbol": "purchase_order_comp_rule"
    }
  ],
  "related": [
    "EOC-SEC-001",
    "EOC-FUNC-001"
  ],
  "paths": [
    "**/security/**"
  ],
  "extensions": [
    ".csv",
    ".xml"
  ]
}
---

# Enforce record scope for each protected operation

## Purpose

Restrict which records a granted operation can reach, including during non-UI workflows.

## Applicability

Company-scoped, owner-scoped, or otherwise restricted records whose access changes.

## Requirement

Identify the access declarations and domains that apply to each protected operation. Use a restriction when every granting group must obey the same boundary. Account for group implications, complementary grants, and intentionally shared records.

## Rationale

UI filtering and model grants answer different questions from record-domain enforcement. An operation omitted from the intended restriction has a separate effective scope.

## Compliant example

Verify that a buyer may update eligible documents in Company A and cannot read or update Company B documents when B is outside that buyer's allowed companies.

## Non-compliant example

Review only the RFQ list action domain and infer that all PO operations have the same company boundary.

## Exceptions

A shared model can permit records without a company where the data contract deliberately allows sharing. Test shared and exclusive records separately.

## Verification procedure

Inspect effective access domains and operation coverage for the target addon. Test allowed and denied records with an ordinary user and the relevant group combinations on the identified test target.

## Related rules

See `EOC-SEC-001`, `EOC-FUNC-001`.

## Source references

[Odoo 20.0 data access tutorial](https://www.odoo.com/documentation/20.0/developer/tutorials/restrict_data_access.html). [Pinned Odoo 20.0 Community source for `IrAccess`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L64-L86). [Pinned Odoo 20.0 Community source for `purchase_order_comp_rule`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11).

## Version applicability

Evidence covers Odoo 20.0 Community access domains. Enterprise and project additions can change effective access and require target verification.
