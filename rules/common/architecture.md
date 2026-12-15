---
{
  "id": "EOC-COM-004",
  "title": "Keep business invariants in the component that owns them",
  "category": "common",
  "severity": "high",
  "enforcement": "MUST",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "manual",
  "status": "active",
  "authority": "eoc",
  "evidence": "NOT_APPLICABLE",
  "layer": "general",
  "global": false,
  "sources": [],
  "related": [
    "EOC-ODO-007",
    "EOC-ODO-016"
  ],
  "extensions": [
    ".py",
    ".js",
    ".xml"
  ]
}
---

# Keep business invariants in the component that owns them

## Purpose

Keep policy decisions consistent across interfaces and make ownership explicit.

## Applicability

Features that span model logic, views, controllers, integrations, or several addons.

## Requirement

Place each persistent invariant in the owning model or existing service. Keep UI and transport code focused on presenting, validating, and dispatching requests. Declare dependencies in the direction of ownership. Use a verified extension point to combine behavior across addon boundaries.

## Rationale

A single enforcement point prevents competing implementations from accepting different values or transitions.

## Compliant example

A wizard, API route, and form action invoke the same authorized order approval method. The method applies the same company and amount rules to each call.

## Non-compliant example

Repeat a threshold calculation in each controller and widget, leaving imports and other model callers without the same checks.

## Exceptions

A dedicated adapter may translate payloads or sequence external calls. It delegates persistent state transitions to the owning business layer.

## Verification procedure

Trace each affected entry point to the business check. Inspect dependency direction and exercise equivalent requests through the relevant entry points.

## Related rules

See `EOC-ODO-007`, `EOC-ODO-016`.

## Source references

- [EOC project boundaries](../../AGENTS.md).
- [EOC discovery procedure](../../docs/source-discovery.md).

## Version applicability

Applies to all supported series and both editions.
