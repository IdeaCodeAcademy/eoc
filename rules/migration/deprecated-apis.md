---
{
  "id": "EOC-MIG-003",
  "title": "Verify the status of deprecated APIs on the target",
  "category": "migration",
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
  "layer": "version",
  "global": false,
  "sources": [
    {
      "url": "https://www.odoo.com/documentation/20.0/developer/reference/external_api.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/release.py#L9-L17",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/release.py",
      "symbol": "version_info"
    }
  ],
  "related": [
    "EOC-MIG-002",
    "EOC-INT-001",
    "EOC-V20-001"
  ],
  "paths": [
    "**/models/**",
    "**/controllers/**",
    "**/migrations/**",
    "**/upgrades/**"
  ],
  "extensions": [
    ".py",
    ".js"
  ]
}
---

# Verify the status of deprecated APIs on the target

## Purpose

Avoid introducing dependencies on interfaces that the target version discourages or has removed.

## Applicability

New API calls, ported code, migration scripts, and version-specific compatibility logic.

## Requirement

Check the exact source revision and current documentation for the interface, its availability, its deprecation scope, and the supported replacement. Distinguish interfaces still present from interfaces already removed. Record the evidence and test the replacement where it is used.

## Rationale

A feature can keep the same name while its supported calls or lifecycle change between major, SaaS, and stable releases.

## Compliant example

When reviewing an Odoo 20 integration, distinguish removed legacy database service operations from the deprecated common and object RPC services described in the current migration guidance.

## Non-compliant example

Assume every previously documented RPC operation remains supported or has been removed on the same release date.

## Exceptions

A supported target can temporarily retain a deprecated interface for client compatibility. Record the exact supported versions, remaining risk, and planned removal conditions.

## Verification procedure

Confirm the target revision, inspect the official deprecation record, and trace the replacement contract to the target environment. Leave availability unknown where evidence is absent.

## Related rules

See `EOC-MIG-002`, `EOC-INT-001`, `EOC-V20-001`.

## Source references

[Odoo 20.0 External JSON-2 API](https://www.odoo.com/documentation/20.0/developer/reference/external_api.html). [Pinned Odoo 20.0 Community source for `version_info`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/release.py#L9-L17).

## Version applicability

The cited API lifecycle description applies to Odoo 20.0 public documentation. Reverify dates, hosting, and deployment-specific availability before relying on it.
