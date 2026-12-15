---
{
  "id": "EOC-ODO-016",
  "title": "Authorize and validate controller requests before applying effects",
  "category": "odoo",
  "severity": "critical",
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
  "layer": "safety",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/routing_map.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/http/routing_map.py",
      "symbol": "route"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/requestlib.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/http/requestlib.py",
      "symbol": "Request.csrf_token"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/controllers/dataset.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/web/controllers/dataset.py",
      "symbol": "DataSet"
    }
  ],
  "related": [
    "EOC-COM-004",
    "EOC-ODO-011",
    "EOC-ODO-013"
  ],
  "paths": [
    "**/controllers/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Authorize and validate controller requests before applying effects

## Purpose

Protect application actions and data at HTTP entry points.

## Applicability

New or extended routes, portal endpoints, webhooks, and controllers that dispatch to model actions.

## Requirement

Declare authentication, route type, and allowed HTTP methods for the real use case. Use state-changing routes with appropriate request protections. Validate typed inputs, authorize object access and the business action, call the owning model in the caller's environment, and return only necessary data.

## Rationale

Route authentication establishes the caller. Object access and authorization still depend on the operation and target record.

## Compliant example

Use an authenticated state-changing endpoint with the target's applicable CSRF protection, validate a bounded request body, and invoke the order's authorized transition.

## Non-compliant example

Make a state-changing endpoint public by convenience, permit GET, and forward the entire request as model values.

## Exceptions

An external webhook can use a verified signature, replay protection, and narrow write scope instead of form-based CSRF when the integration contract requires it.

## Verification procedure

Inspect the effective routing declaration and inherited controller. Test authenticated allowed and denied cases, unrecognized input, method restrictions, and unchanged state on rejection.

## Related rules

See `EOC-COM-004`, `EOC-ODO-011`, `EOC-ODO-013`.

## Source references

- [Odoo 20.0 `route`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/routing_map.py).
- [Odoo 20.0 `Request.csrf_token`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/http/requestlib.py).
- [Odoo 20.0 `DataSet`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/controllers/dataset.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
