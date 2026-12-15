---
{
  "id": "EOC-V20-001",
  "title": "Inspect Odoo 20.0 access declarations from the actual addon",
  "category": "versions",
  "severity": "high",
  "enforcement": "MUST",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "source",
  "status": "active",
  "authority": "odoo_behavior",
  "evidence": "VERIFIED",
  "layer": "version",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/security/ir.access.csv",
      "symbol": "purchase_order_comp_rule"
    }
  ],
  "related": [
    "EOC-SEC-001",
    "EOC-SEC-002",
    "EOC-MIG-003"
  ],
  "paths": [
    "**/security/**",
    "**/__manifest__.py"
  ],
  "extensions": [
    ".csv"
  ]
}
---

# Inspect Odoo 20.0 access declarations from the actual addon

## Purpose

Avoid assuming that an older series uses the same access declaration files or format as 20.0.

## Applicability

Reviews and ports of access declarations on Odoo 20.0.

## Requirement

Inspect the target manifest and exact loader before changing access data. The pinned Community loader takes the CSV destination model from the basename. Use `security/ir.access.csv` for new CSV access on this verified target, with `id,name,model_id,group_id/id,operation,domain`. The plain `model_id` column takes the technical model name; `group_id/id` takes a group XML ID or is empty. Use supported combinations of `c` (create), `r` (read), `u` (write), and `d` (unlink). Group-bound rows grant permissions, and group-less domain rows restrict each listed operation. Check the operation coverage of all required company restrictions. Older formats and other target layouts need separate source evidence.

## Rationale

Copying a previous series' security layout can omit the relevant 20.0 record restrictions.

## Compliant example

Trace `purchase_order_comp_rule` in the pinned 20.0 Purchase addon, then inspect effective overrides for the project.

## Non-compliant example

Assume an older CSV/XML layout is authoritative for the target 20.0 addon.

## Exceptions

Follow a verified target-specific declaration when an addon uses different supported files.

## Verification procedure

Confirm the manifest loads the declared file and review model, group, operations, and company restrictions against the target. Verify authorization with ordinary and restricted users on a disposable target.

## Related rules

See `EOC-SEC-001`, `EOC-SEC-002`, and `EOC-MIG-003`.

## Source references

[Pinned Community Purchase declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11). [Pinned CSV loader](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/convert.py#L725-L775). [Pinned `IrAccess` fields and operation values](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L16-L86).

## Version applicability

Verified at the cited Community revision. Applies as a review precaution to Enterprise projects; licensed overrides require separate verification.
