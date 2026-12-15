---
{
  "id": "EOC-KB-FE-003",
  "title": "Frontend services, registries, and asset activation",
  "category": "frontend",
  "topic": "services",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "web",
    "base"
  ],
  "models": [],
  "fields": [],
  "methods": [],
  "related_rules": [
    "EOC-FE-002",
    "EOC-FE-003",
    "EOC-FE-005"
  ],
  "related_knowledge": [
    "EOC-KB-FE-002",
    "EOC-KB-ARC-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/core/services.js",
      "symbol": "services",
      "lines": [
        7,
        7
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/services.js#L7",
      "verified_on": "2026-12-14",
      "method": "source-inspection"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/env.js",
      "symbol": "makeEnv and app plugins",
      "lines": [
        104,
        123
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/env.js#L104-L123",
      "verified_on": "2026-12-14",
      "method": "source-inspection"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/static/src/core/registry.js",
      "symbol": "Registry.category",
      "lines": [
        186,
        186
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/registry.js#L186",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:99cd7c49b2191ed1a099de0f473f2271f074f1b039b874cfe8a4a252d4234581"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_asset.py",
      "symbol": "IrAsset._get_asset_paths",
      "lines": [
        119,
        119
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_asset.py#L119",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:31c267c12e9f19e322e317228efa131908c7a0f579e2519c100d5b7e60a457a3"
    },
    {
      "id": "s5",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/web/__manifest__.py",
      "symbol": "assets",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/__manifest__.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:8a78d282bcdd20d649bfa00c6c1180fa242dbc033f92c4d0d78d651068f00856"
    }
  ],
  "keywords": [
    "JavaScript services",
    "frontend registry",
    "asset bundles",
    "registries",
    "web plugin",
    "assets"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The pinned web environment starts registered services through app plugins. The registry supports scoped categories for extension points.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    },
    {
      "id": "c2",
      "text": "Client assets are resolved as bundles using manifest and asset definitions rather than assuming all files in an addon are loaded.",
      "status": "VERIFIED",
      "sources": [
        "s4",
        "s5"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The service lifecycle and bundle names are revision-specific. Treat apparently similarly named older helpers as separate until verified."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Frontend services, registries, and asset activation

## Overview

- The pinned web environment starts registered services through app plugins. The registry supports scoped categories for extension points. (s1, s2, s3)
- Client assets are resolved as bundles using manifest and asset definitions rather than assuming all files in an addon are loaded. (s4, s5)

## Correct usage and testing strategy

Verify both the intended service or registry entry and its loaded bundle. Test in the target application with debug asset inspection and a production-like asset bundle.

## Known limitations

The service lifecycle and bundle names are revision-specific. Treat apparently similarly named older helpers as separate until verified.

## Related engineering rules

`EOC-FE-002`, `EOC-FE-003`, `EOC-FE-005`.

## Source evidence

- s1 — [services](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/services.js#L7)
- s2 — [makeEnv and app plugins](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/env.js#L104-L123)
- s3 — [Registry.category](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/registry.js#L186)
- s4 — [IrAsset._get_asset_paths](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_asset.py#L119)
- s5 — [assets](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/__manifest__.py)
