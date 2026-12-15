---
name: odoo-computed-fields
description: "Create, review, or debug Odoo computed fields, including monetary values, dependencies, storage, inverse, search, and recomputation."
---

# Design an Odoo computed field

## Scope

Use to add or change a computed field. Collect the intended formula, target field owner, currency basis and rounding, caller company scope, and search or edit requirements.

## Procedure

1. Use `source field` and `source model` to find equivalent fields. Verify the exact inherited compute and its consumers. Name the field for a distinct business value. The public `purchase.order` totals already distinguish order and company currency.
2. List every dependency path and context input. Assign a value on each record, including empty relations, and avoid database queries inside the loop. Review company-specific inputs and authorized recipients if related or sudo-computed values cross access boundaries.
3. Choose stored or non-stored behavior based on actual search, grouping, persistence, and cost requirements. For a writable field, define a tested inverse that updates the authoritative inputs. For non-stored search, verify the target search mechanism and domain semantics.
4. Estimate recomputation during install, input edits, and upgrade. Check one-field dependency changes, multi-record compute, empty components, currency conversion and rounding, restricted users, and existing records on a disposable target.

For a stored-field change affecting existing records, read the [recomputation checks](references/recomputation-checks.md) when planning the upgrade.

## Deliverable and verification

Return the reuse or add decision, dependency and recomputation plan, and tests. Verify storage, inverse, and search separately where they apply, and mark each runtime check by its observed status.

## Stop and recover

An unclear formula, currency date, or owner blocks the corresponding design decision. Ask for the minimum business or source evidence and keep independent field observations usable.

## References

- [EOC-AI-001](../../rules/ai/source-first.md).
- [EOC-ODO-008](../../rules/odoo/computed-fields.md).
- [EOC-ODO-004](../../rules/odoo/fields.md).
- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-FUNC-002](../../rules/functional/multi-currency.md).
- [EOC-TEST-003](../../rules/testing/regression-testing.md).
- [EOC-KB-FIELD-001](../../knowledge/core/fields/computed-fields.md).
- [PurchaseOrder._amount_all](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47).
- [depends and depends_context](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py#L204-L255).
