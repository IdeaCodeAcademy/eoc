---
name: odoo-access-rights
description: "Review defensive Odoo access declarations, CRUD permissions, group implications, and authorization at model and action boundaries."
---

# Review Odoo model access rights

## Scope

Use when adding an addon or reviewing CRUD and business-action authorization. Collect the exact target manifest, model, group behavior, roles, and approved synthetic fixtures.

## Procedure

1. Read the manifest and `source security` output and confirm the loader and declaration format. The pinned Odoo 20.0 Community Purchase file is `security/ir.access.csv` with `id,name,model_id,group_id/id,operation,domain`. `model_id` is a technical model name, and `group_id/id` is a group XML ID or empty. Verify other targets independently.
2. Map each declared operation to the group and model. In 20.0 access rows, `c`, `r`, `u`, and `d` mean create, read, write, and unlink. Group-bound rows grant permissions; group-less rows restrict only their listed operations. Check coverage of each company-sensitive operation. Trace server-side authorization separately from the declaration and visibility evidence.
3. Review privilege elevation and public inputs defensively. Document the minimum needed rights and test representative allowed and denied operations with synthetic ordinary users.

## Deliverable and verification

Return a declaration-level permission matrix and evidence pointers, with effective permissions marked unknown until exercised. Include the operations and paths each negative test checks.

## Stop and recover

If role implications or active rules are unknown, leave effective permissions unresolved and request the missing declarations or isolated configuration. Keep real personal data and credentials outside the report.

## References

- [EOC-SEC-001](../../rules/security/access-rights.md).
- [EOC-SEC-003](../../rules/security/sudo-usage.md).
- [EOC-SEC-004](../../rules/security/input-validation.md).
- [EOC-V20-001](../../rules/versions/20.0/access-declarations.md).
- [EOC-KB-SEC-001](../../knowledge/security/access-rights/access-domains.md).
- [Purchase access declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L9).
