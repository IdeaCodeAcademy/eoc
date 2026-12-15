---
{
  "id": "EOC-KB-I18N-001",
  "title": "Translation paths for frontend and server text",
  "category": "frontend",
  "topic": "javascript",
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
  "methods": [
    "_t",
    "get_translation"
  ],
  "related_rules": [
    "EOC-FUNC-004",
    "EOC-FE-003"
  ],
  "related_knowledge": [
    "EOC-KB-FE-002"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/core/l10n/translation.js",
      "symbol": "_t",
      "lines": [
        93,
        93
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/l10n/translation.js#L93",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:f88cf114934a97b738544a7c8ceff94ad29a8a5e8b857beede889e4c4d1883fb"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/tools/translate.py",
      "symbol": "get_translation",
      "lines": [
        993,
        993
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/translate.py#L993",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:93ad61aaf80ed11859f0345c58b7591076e979025ad9085ad971be3d16055dfe"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/tools/translate.py",
      "symbol": "LazyTranslate",
      "lines": [
        1228,
        1228
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/translate.py#L1228",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:93ad61aaf80ed11859f0345c58b7591076e979025ad9085ad971be3d16055dfe"
    }
  ],
  "keywords": [
    "translation",
    "localization",
    "i18n",
    "javascript translations",
    "language"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Frontend and backend have explicit translation entry points. Stable source strings can carry placeholders so runtime data can be substituted without creating a different message for every value.",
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
    "The presence of a translation function does not prove that a particular language is installed or its translation loaded."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Translation paths for frontend and server text

## Overview

- Frontend and backend have explicit translation entry points. Stable source strings can carry placeholders so runtime data can be substituted without creating a different message for every value. (s1, s2, s3)

## Correct usage and testing strategy

Test under at least two languages, with placeholders, missing catalog entries, and varied label length. Review localization and company contexts separately.

## Known limitations

The presence of a translation function does not prove that a particular language is installed or its translation loaded.

## Related engineering rules

`EOC-FUNC-004`, `EOC-FE-003`.

## Source evidence

- s1 — [_t](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/l10n/translation.js#L93)
- s2 — [get_translation](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/translate.py#L993)
- s3 — [LazyTranslate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/translate.py#L1228)
