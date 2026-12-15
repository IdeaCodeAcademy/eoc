---
name: odoo-orm
description: "Implement or review Odoo ORM recordset operations, domain queries, create and write contracts, and transaction behavior."
---

# Design an Odoo ORM operation

## Scope

Use for a Python model operation whose data access, cardinality, or transaction matters. Collect caller paths, model, input shapes, and user or company scope.

## Procedure

1. Use `source model` and `source method` to find the owning method and its callers. Verify the target API and which caller contracts permit zero, one, or many records.
2. Choose a verified ORM operation and explicit domain. Keep common reads and writes batched. Check field access and company constraints using the relevant caller environment.
3. Preserve return types, decorator semantics, and the normal transaction boundary. Include a representative failure that could occur partway through the operation.

## Deliverable and verification

Return the targeted change or review, supported recordset shapes, and tests for empty, singleton, and batch inputs where applicable. Measure query counts before claiming a performance change.

## Stop and recover

If the inherited API or caller shape is ambiguous, retain alternatives and request exact target source. Avoid forcing a singleton on a supported batch.

## References

- [EOC-ODO-005](../../rules/odoo/orm.md).
- [EOC-ODO-006](../../rules/odoo/decorators.md).
- [EOC-ODO-013](../../rules/odoo/transactions.md).
- [EOC-PERF-001](../../rules/performance/batch-operations.md).
- [EOC-KB-ORM-002](../../knowledge/core/orm/recordsets-crud.md).
- [EOC-KB-CACHE-001](../../knowledge/core/cache/prefetch-batch.md).
- [BaseModel.search_fetch](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1452-L1466).
