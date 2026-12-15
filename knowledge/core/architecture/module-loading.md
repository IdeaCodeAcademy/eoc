---
{
  "id": "EOC-KB-ARC-001",
  "title": "Module loading and dependency order",
  "category": "core",
  "topic": "architecture",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "purchase"
  ],
  "models": [],
  "fields": [],
  "methods": [],
  "related_rules": [
    "EOC-ODO-001",
    "EOC-ODO-002"
  ],
  "related_knowledge": [
    "EOC-KB-REG-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/modules/loading.py",
      "symbol": "load_module_graph",
      "lines": [
        115,
        115
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/loading.py#L115",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:87758ad06cd28b24b2c67eb85ff0aa3b47f699c93cb91c60a9981af20547525c"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/__manifest__.py",
      "symbol": "depends and data",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:c47bd359caa677b42c8b2ee0f702aa533bad488bed43438cb32bac2a55e76588"
    }
  ],
  "keywords": [
    "module loading",
    "manifest",
    "dependencies",
    "addon architecture"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The loader processes a graph of addon packages. The Purchase manifest declares dependencies and an ordered list of data files, including its security and view definitions.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "An available source tree or manifest alone does not establish install state, effective addon path precedence, or override order for a deployment."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Module loading and dependency order

## Overview

- The loader processes a graph of addon packages. The Purchase manifest declares dependencies and an ordered list of data files, including its security and view definitions. (s1, s2)

## Correct usage and testing strategy

For a dependent view or model class, trace the defining addon first and verify that the extension declares the dependency. Test on a clean database and then with the installed predecessor upgraded.

## Known limitations

An available source tree or manifest alone does not establish install state, effective addon path precedence, or override order for a deployment.

## Related engineering rules

`EOC-ODO-001`, `EOC-ODO-002`.

## Source evidence

- s1 — [load_module_graph](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/modules/loading.py#L115)
- s2 — [depends and data](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py)
