---
{
  "id": "EOC-KB-FE-002",
  "title": "OWL components and frontend templates",
  "category": "frontend",
  "topic": "owl",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "web"
  ],
  "models": [],
  "fields": [],
  "methods": [],
  "related_rules": [
    "EOC-FE-002",
    "EOC-FE-003",
    "EOC-FE-004",
    "EOC-FE-007"
  ],
  "related_knowledge": [
    "EOC-KB-FE-003"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/core/checkbox/checkbox.js",
      "symbol": "CheckBox",
      "lines": [
        19,
        19
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.js#L19",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:860ab04705809afe3108bcfaef3d91674030e6fb91d192767ff281d840fe4fc5"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/core/confirmation_dialog/confirmation_dialog.js",
      "symbol": "ConfirmationDialog",
      "lines": [
        27,
        27
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.js#L27",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:2873b0b1d50f2c60ad684326bf9469e9a2447e47be26e3faf198dbe75b1b14fd"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml",
      "symbol": "Confirmation dialog template",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:ce8ac0af48b31b10e0555c9c1a2813597e592e9c62398b6ee3c374c3a531963b"
    }
  ],
  "keywords": [
    "OWL components",
    "JavaScript",
    "QWeb template",
    "frontend component",
    "props"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The web client represents UI behavior in components with declared inputs and templates. The checkbox and confirmation dialog are concrete examples at the pinned revision.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Frontend documentation can lag implementation details. Recheck the target plugin and component APIs at a different revision."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# OWL components and frontend templates

## Overview

- The web client represents UI behavior in components with declared inputs and templates. The checkbox and confirmation dialog are concrete examples at the pinned revision. (s1, s2, s3)

## Correct usage and testing strategy

Inspect an existing component and its template before choosing an extension point. Test focus, event handling, and render updates in an authorized browser fixture.

## Known limitations

Frontend documentation can lag implementation details. Recheck the target plugin and component APIs at a different revision.

## Related engineering rules

`EOC-FE-002`, `EOC-FE-003`, `EOC-FE-004`, `EOC-FE-007`.

## Source evidence

- s1 — [CheckBox](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.js#L19)
- s2 — [ConfirmationDialog](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.js#L27)
- s3 — [Confirmation dialog template](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/confirmation_dialog/confirmation_dialog.xml)
