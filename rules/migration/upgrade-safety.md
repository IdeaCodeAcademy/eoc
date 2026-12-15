---
{
  "id": "EOC-MIG-001",
  "title": "Rehearse upgrades against a recoverable test baseline",
  "category": "migration",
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
      "url": "https://www.odoo.com/documentation/20.0/fr/developer/reference/upgrades/upgrade_scripts.html",
      "version": "20.0"
    },
    {
      "url": "https://www.odoo.com/documentation/20.0/administration/upgrade.html",
      "version": "20.0"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/migration.py#L59-L78",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/modules/migration.py",
      "symbol": "MigrationManager"
    }
  ],
  "related": [
    "EOC-DB-001",
    "EOC-MIG-002",
    "EOC-TEST-004"
  ],
  "paths": [
    "**/migrations/**",
    "**/upgrades/**",
    "**/__manifest__.py"
  ],
  "extensions": [
    ".py",
    ".xml",
    ".sql"
  ]
}
---

# Rehearse upgrades against a recoverable test baseline

## Purpose

Protect existing records and workflows when an Odoo addon is updated.

## Applicability

Versioned addon migration scripts, data transforms, schema changes, and upgrade preparation.

## Requirement

Identify source and destination module versions and match each change to the correct phase and dependency state. Establish a recovery plan and rehearse the upgrade on an authorized disposable target with representative prior-version data. Verify reference continuity and business invariants before production handoff.

## Rationale

Installation and updating follow different paths. A clean install can succeed while an existing database retains references or records the upgrade mishandles.

## Compliant example

Use a versioned upgrade script to migrate the old supplier reference, check pre- and post-upgrade counts and references, and verify the documented restore procedure on the test copy.

## Non-compliant example

Apply an irreversible rewrite directly to production after checking only an empty installation.

## Exceptions

An update that changes no persisted data may need fewer migration assertions. Keep the existing-client and module update impact explicit.

## Verification procedure

Verify the actual upgrade directory, version and phase against the loader, run clean install and applicable upgrade checks separately, and record data checks and restore evidence.

## Related rules

See `EOC-DB-001`, `EOC-MIG-002`, `EOC-TEST-004`.

## Source references

[Odoo 20.0 upgrade script reference](https://www.odoo.com/documentation/20.0/fr/developer/reference/upgrades/upgrade_scripts.html). [Odoo 20.0 upgrade guide](https://www.odoo.com/documentation/20.0/administration/upgrade.html). [Pinned Odoo 20.0 Community source for `MigrationManager`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/migration.py#L59-L78).

## Version applicability

The script hooks and ordering are verified against Community Odoo 20.0. Enterprise upgrade tools and customer scripts must be verified in the authorized environment.
