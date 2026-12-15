---
{
  "id": "EOC-INT-002",
  "title": "Authenticate and validate webhook deliveries",
  "category": "integration",
  "severity": "critical",
  "enforcement": "MUST",
  "versions": [
    "*"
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
      "url": "https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html"
    },
    {
      "url": "https://www.odoo.com/documentation/20.0/applications/studio/automated_actions.html",
      "version": "20.0"
    }
  ],
  "related": [
    "EOC-SEC-004",
    "EOC-SEC-005",
    "EOC-INT-003"
  ],
  "paths": [
    "**/controllers/**",
    "**/services/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Authenticate and validate webhook deliveries

## Purpose

Protect Odoo record changes initiated by external event publishers.

## Applicability

Custom inbound webhook handlers and reviewed integrations that send event payloads.

## Requirement

Use the sender's verified authentication scheme over TLS. Authenticate before applying business effects, validate event types and required payload data, and scope records to the intended workload. Apply freshness and replay controls supported by the sender protocol, and report only safe identifiers or outcomes.

## Rationale

A delivery can arrive more than once or later than the state it describes. The endpoint needs a way to recognize the sender and decide whether the event is current and permitted.

## Compliant example

A fulfillment integration verifies the sender's signature and delivery identity, accepts only the agreed event types, and delegates the change to a narrowly authorized business operation.

## Non-compliant example

Update an order immediately based on an unauthenticated webhook payload.

## Exceptions

If the provider lacks a suitable inbound authentication option, assess a trusted gateway or authorized polling. Document the verified equivalent control before enabling mutation.

## Verification procedure

Use synthetic messages in a disposable environment to verify valid delivery, invalid authentication, stale or duplicate events, and company scope. Confirm rejected events leave state unchanged.

## Related rules

See `EOC-SEC-004`, `EOC-SEC-005`, `EOC-INT-003`.

## Source references

[OWASP webhook security guidance](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html). [Odoo 20.0 Studio automation documentation](https://www.odoo.com/documentation/20.0/applications/studio/automated_actions.html).

## Version applicability

The security rule is version-independent. Studio documentation describes Odoo 20.0 automation features and does not establish the controls of a custom handler.
