---
{
  "id": "EOC-SEC-001",
  "title": "Grant model operations to the roles that need them",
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
      "url": "https://www.odoo.com/documentation/20.0/developer/tutorials/getting_started/05_securityintro.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/security/ir.access.csv",
      "symbol": "purchase_order_user_rule"
    }
  ],
  "related": [
    "EOC-SEC-002",
    "EOC-SEC-003",
    "EOC-V20-001"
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

# Grant model operations to the roles that need them

## Purpose

Keep an addon's model permissions aligned with the actors and operations in its business requirements.

## Applicability

New models, access declarations, and changes to group implication on an Odoo 20.0 target.

## Requirement

Map each role to the minimum create, read, update, and delete operations it needs. Check the addon manifest, inherited groups, and all effective declarations. Keep authorization for a special business action in the server-side action as well.

## Rationale

A group can inherit operations from another group. Model-level permission alone cannot prove that a specific action or record is permitted.

## Compliant example

Give a procurement clerk read and update access to draft request records where needed, with manager-only approval enforced by the business method.

## Non-compliant example

Give all internal users full access to a sensitive procurement model because some employees need to read it.

## Exceptions

A genuinely public model may intentionally allow a public operation. Document the public data contract and keep unrelated operations restricted.

## Verification procedure

Review each operation against the role matrix. On a disposable target, verify applicable group combinations and an ordinary user without the group. Record which operations and records were allowed.

## Related rules

See `EOC-SEC-002`, `EOC-SEC-003`, `EOC-V20-001`.

## Source references

[Odoo 20.0 security introduction](https://www.odoo.com/documentation/20.0/developer/tutorials/getting_started/05_securityintro.html). [Pinned Odoo 20.0 Community source for `purchase_order_user_rule`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11).

## Version applicability

The referenced 20.0 Community declarations establish the access format. Inspect licensed or project overrides on the actual target.
