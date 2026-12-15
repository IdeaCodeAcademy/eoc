---
name: odoo-scheduled-actions
description: "Create or review Odoo cron jobs with bounded batches, explicit execution roles, safe progress, and retry behavior."
---

# Design an Odoo scheduled action

## Scope

Use for a scheduled workflow or a cron reliability review. Start with the job trigger, recorded priority, execution user, company scope, and acceptable retry model.

## Procedure

1. Inspect the scheduled action, its execution identity, and called method. Determine which eligible records and external effects the job can touch.
2. Process bounded batches with a stable eligibility condition and ordering. Use the target's verified progress interface only with its transaction contract understood. Separate durable progress from work that can still roll back.
3. Define the expected outcomes for overlap, repeated calls, and partial failure. Design an idempotency key or persisted completion state where duplicate effects matter.
4. Test a repeated run and an interrupted batch on an authorized isolated target, or provide the proposed test when no runtime is available.

## Deliverable and verification

Return the job configuration, batch limits, rollback and resume behavior, and validation results. Confirm `ir.cron` APIs against the exact revision before proposing the call.

## Stop and recover

If a job's side effects or transaction boundary are unclear, pause execution and request the contract. Continue read-only source analysis.

## References

- [EOC-ODO-015](../../rules/odoo/scheduled-actions.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-INT-003](../../rules/integration/idempotency.md).
- [EOC-KB-BE-004](../../knowledge/backend/scheduled-actions/cron.md).
- [EOC-KB-TX-001](../../knowledge/core/transactions/boundaries.md).
- [IrCron._commit_progress](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L872-L901).
