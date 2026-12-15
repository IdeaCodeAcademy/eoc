---
name: odoo-record-rules
description: "Review Odoo record rule domains, operation applicability, group interactions, and record-level visibility tests."
---

# Review Odoo record visibility restrictions

## Scope

Use for record-level access or a rule-domain change. Gather desired visibility by operation, eligible roles, and representative record states.

## Procedure

1. Use `source security` and the owning manifest to locate group-less restrictions and group-bound grants. Trace domain fields, operation coverage, and interacting declarations in loaded addons.
2. Verify the exact target rules engine's combination behavior. Analyze how permissions, groups, and the domain affect read, create, write, and unlink on applicable records.
3. Design allowed, boundary, and denied checks with synthetic users and records. Compare search results and allowed modifications without changing sensitive data.

## Deliverable and verification

Return the declared configuration, potential effective implications, and separately observed test outcomes. The public Purchase company restriction is an example of a group-less declaration with operation coverage.

## Stop and recover

Without effective group or installed-module evidence, stop short of claiming user access. Request the specific missing rule, role, or sandbox setup.

## References

- [EOC-SEC-002](../../rules/security/record-rules.md).
- [EOC-SEC-001](../../rules/security/access-rights.md).
- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-TEST-002](../../rules/testing/integration-testing.md).
- [EOC-KB-SEC-001](../../knowledge/security/access-rights/access-domains.md).
- [EOC-KB-SEC-002](../../knowledge/security/multi-company/company-visibility.md).
- [purchase_order_comp_rule](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L2-L7).
