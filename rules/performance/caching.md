---
{
  "id": "EOC-PERF-003",
  "title": "Preserve ORM prefetch and scope custom caches",
  "category": "performance",
  "severity": "high",
  "enforcement": "SHOULD",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L6242-L6276",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.invalidate_recordset"
    }
  ],
  "related": [
    "EOC-PERF-001",
    "EOC-DB-002",
    "EOC-FUNC-001"
  ],
  "paths": [
    "**/models/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Preserve ORM prefetch and scope custom caches

## Purpose

Reuse fetched data within the correct context and prevent serving stale or incorrectly scoped values.

## Applicability

Recordset iteration, expensive computed results, custom memoization, and SQL changes affecting ORM caches.

## Requirement

Keep related work on a coherent recordset to benefit from prefetch. Before adding a cache, define its input and context keys, invalidation triggers, and lifetime. Include company, user, or language when they affect the result, and avoid sharing access-sensitive results across unrelated contexts.

## Rationale

Context can change a result even when the record identifier stays constant. Cache invalidation needs to follow changes that affect the cached value.

## Compliant example

Keep a short-lived calculation per transaction and key it by the owning company and pricing inputs, then refresh it when a price input changes.

## Non-compliant example

Store an environment-bound recordset in process-global state and reuse it for every later request.

## Exceptions

Immutable, public lookup data may be shared if its lifetime and refresh behavior are established and tested.

## Verification procedure

Check query counts with a realistic recordset, then change the affecting records or context and verify the result refreshes. Cover two companies or users for access-sensitive results.

## Related rules

See `EOC-PERF-001`, `EOC-DB-002`, `EOC-FUNC-001`.

## Source references

[Odoo 20.0 ORM reference](https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html). [Pinned Odoo 20.0 Community source for `BaseModel.invalidate_recordset`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L6242-L6276).

## Version applicability

Odoo 20.0 Community documents record cache and prefetch behavior. Custom cache scope is an EOC design rule.
