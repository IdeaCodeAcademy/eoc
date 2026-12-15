---
{
  "id": "EOC-ODO-006",
  "title": "Match Odoo decorators to the actual method contract",
  "category": "odoo",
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
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "model_create_multi"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "depends"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "constrains"
    }
  ],
  "related": [
    "EOC-ODO-005",
    "EOC-ODO-008",
    "EOC-ODO-009"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Match Odoo decorators to the actual method contract

## Purpose

Keep framework dispatch, batch creation, and recomputation aligned with the method signature.

## Applicability

Adding, overriding, or moving an ORM method with an Odoo decorator.

## Requirement

Verify the decorator's input and dispatch semantics on the exact target. Preserve the parent method's supported caller shapes and return contract. A batch create override using `@api.model_create_multi` processes a list of value mappings and returns the created recordset.

## Rationale

The ORM adapts inputs and schedules methods based on these contracts. An incompatible override can change record count, bypass validation, or break bulk import.

## Compliant example

Accept `vals_list`, apply one shared preprocessing step to the batch, and return `super().create(vals_list)` with the resulting records intact.

## Non-compliant example

Replace a batch create override with code that assumes every call passes a single dictionary.

## Exceptions

Only change a caller contract when the request explicitly calls for it and the affected inherited and external callers are updated or migrated.

## Verification procedure

Inspect the target decorator definition and parent method. Test relevant caller shapes, including batch creation, and verify that the recordset and expected hooks are preserved.

## Related rules

See `EOC-ODO-005`, `EOC-ODO-008`, `EOC-ODO-009`.

## Source references

- [Odoo 20.0 `model_create_multi`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).
- [Odoo 20.0 `depends`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).
- [Odoo 20.0 `constrains`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
