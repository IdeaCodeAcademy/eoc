---
{
  "id": "EOC-ODO-012",
  "title": "Pass explicit and minimal Odoo context",
  "category": "odoo",
  "severity": "medium",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models.py",
      "symbol": "BaseModel.with_context"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/decorators.py",
      "symbol": "depends_context"
    }
  ],
  "related": [
    "EOC-ODO-008",
    "EOC-ODO-011"
  ],
  "extensions": [
    ".py",
    ".xml"
  ]
}
---

# Pass explicit and minimal Odoo context

## Purpose

Make context-driven behavior explicit and keep context changes local.

## Applicability

Creating a recordset with modified context, an action context, or a computation that reads context values.

## Requirement

Use narrowly named context keys for presentation or defaults, and preserve existing context unless the caller intentionally replaces it. Add dependencies for computations whose non-stored result varies by context. Use validated model data and explicit authorization for permission decisions.

## Rationale

Context flows through nested calls and can vary by caller. Replacing it broadly can change language, defaults, and record selection.

## Compliant example

Set one project-specific display option on the recordset passed to a formatter while preserving the current language and company selection.

## Non-compliant example

Replace the entire context to set a display flag, or grant permission because a caller supplied that flag.

## Exceptions

A controlled queue may rebuild context from a validated payload. Carry the required language and company inputs intentionally and make omissions explicit.

## Verification procedure

Trace callers that set each new context key. Test original and changed contexts and inspect the permitted effects when context comes from an external boundary.

## Related rules

See `EOC-ODO-008`, `EOC-ODO-011`.

## Source references

- [Odoo 20.0 `BaseModel.with_context`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py).
- [Odoo 20.0 `depends_context`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/decorators.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
