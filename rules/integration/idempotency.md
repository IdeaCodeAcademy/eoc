---
{
  "id": "EOC-INT-003",
  "title": "Make repeated events produce one business outcome",
  "category": "integration",
  "severity": "high",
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
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html"
    },
    {
      "url": "https://www.postgresql.org/docs/current/ddl-constraints.html"
    }
  ],
  "related": [
    "EOC-DB-003",
    "EOC-INT-001",
    "EOC-INT-002"
  ],
  "paths": [
    "**/controllers/**",
    "**/models/**",
    "**/services/**"
  ],
  "extensions": [
    ".py"
  ]
}
---

# Make repeated events produce one business outcome

## Purpose

Handle repeated inbound deliveries and outbound retries without duplicating their effects.

## Applicability

Webhook consumers, import jobs, external API integrations, and commands retried after lost responses.

## Requirement

Define a stable operation identity scoped by the integration and tenant or company where applicable. Record acceptance atomically with the business mutation, or use a durable coordination mechanism. Make retries and identity collisions observable and reconcile uncertain external outcomes.

## Rationale

A timeout can occur after the destination processed the operation. Duplicate deliveries and parallel retries are normal integration cases.

## Compliant example

On receiving the same supplier shipment event twice, the integration records one receipt outcome and returns the existing result for the repeated delivery.

## Non-compliant example

Assign a new random identity on every retry and create a new receipt for every delivery.

## Exceptions

A naturally idempotent update that sets already-current state can omit a deduplication ledger if repeated execution has no additional side effects and can be demonstrated.

## Verification procedure

Test repeated and concurrent requests, timeout recovery, reused identity with different content, and restart behavior. Assert the final business state and count of external effects.

## Related rules

See `EOC-DB-003`, `EOC-INT-001`, `EOC-INT-002`.

## Source references

[OWASP webhook delivery and replay guidance](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html). [PostgreSQL constraint reference](https://www.postgresql.org/docs/current/ddl-constraints.html).

## Version applicability

Applies across supported versions. Verify transaction and integration guarantees against each deployment.
