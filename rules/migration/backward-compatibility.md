---
{
  "id": "EOC-MIG-002",
  "title": "Preserve existing contracts across supported updates",
  "category": "migration",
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
      "url": "https://www.odoo.com/documentation/20.0/contributing/development/coding_guidelines.html",
      "version": "20.0"
    },
    {
      "url": "https://www.odoo.com/documentation/20.0/contributing/development.html"
    }
  ],
  "related": [
    "EOC-MIG-001",
    "EOC-MIG-003",
    "EOC-TEST-003"
  ],
  "paths": [
    "**/models/**",
    "**/views/**",
    "**/data/**",
    "**/upgrades/**"
  ],
  "extensions": [
    ".py",
    ".xml",
    ".csv"
  ]
}
---

# Preserve existing contracts across supported updates

## Purpose

Keep existing callers, module extensions, external identifiers, and records working through supported updates.

## Applicability

Changes to method signatures, fields, XML IDs, serialized formats, or published behavior.

## Requirement

Inventory consumers and support expectations before changing an existing contract. Keep stable interfaces where feasible. When an authorized breaking change is essential, provide a scoped migration, a verification plan, and a clearly stated support boundary.

## Rationale

Downstream addons and stored records may reference interfaces that are absent from the changed repository's tests.

## Compliant example

Keep the existing supplier reference's external ID during a compatible update and test a dependent addon that continues to consume it.

## Non-compliant example

Rename published XML IDs in a maintenance update without checking installed references or downstream consumers.

## Exceptions

A breaking change may be necessary for an agreed major release or protection of existing data. Document compatibility impact and coordinate the migration. Follow upstream stable policy for upstream contributions.

## Verification procedure

Trace callers, inherited views, data references, and relevant stable policy. Exercise upgrade behavior with previous data and the supported external clients.

## Related rules

See `EOC-MIG-001`, `EOC-MIG-003`, `EOC-TEST-003`.

## Source references

[Odoo 20.0 coding guidelines](https://www.odoo.com/documentation/20.0/contributing/development/coding_guidelines.html). [Odoo 20.0 stable contribution workflow](https://www.odoo.com/documentation/20.0/contributing/development.html).

## Version applicability

Contract preservation is an EOC rule for every supported series. Verify upstream stable status, target edition, and customer compatibility expectations separately.
