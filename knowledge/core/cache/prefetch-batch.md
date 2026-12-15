---
{
  "id": "EOC-KB-CACHE-001",
  "title": "ORM cache, prefetch, and batch operations",
  "category": "core",
  "topic": "cache",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [],
  "models": [],
  "fields": [],
  "methods": [
    "search_fetch",
    "fetch",
    "_read_group"
  ],
  "related_rules": [
    "EOC-ODO-005",
    "EOC-PERF-001",
    "EOC-PERF-002",
    "EOC-PERF-003"
  ],
  "related_knowledge": [
    "EOC-KB-ORM-002"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/environments.py",
      "symbol": "Environment cache",
      "lines": [
        45,
        58
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py#L45-L58",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:810258e6566cac9861c0e293dafd5bafca11683ae9821717d1e9a68ba0b6ee63"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "search_fetch",
      "lines": [
        1452,
        1452
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1452",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    },
    {
      "id": "s3",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "fetch",
      "lines": [
        3100,
        3100
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3100",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "_read_group",
      "lines": [
        1996,
        1996
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1996",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4bc984e1fc226141a9b03fed17d4b5a4af80dcc5af021ef6ed30c42b299e4862"
    }
  ],
  "keywords": [
    "ORM performance",
    "prefetch",
    "cache",
    "batch operations",
    "N+1",
    "query count",
    "search_fetch"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Environment-managed caching and recordset prefetching can reduce repeated field reads; fetch methods make a useful set of fields available on a recordset.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    },
    {
      "id": "c2",
      "text": "Batch or grouped ORM work supports consolidating record processing and aggregate reads instead of initiating a search per row.",
      "status": "VERIFIED",
      "sources": [
        "s2",
        "s4"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Query counts are workload measurements. Source inspection verifies the available methods, not the query total of a specific project."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# ORM cache, prefetch, and batch operations

## Overview

- Environment-managed caching and recordset prefetching can reduce repeated field reads; fetch methods make a useful set of fields available on a recordset. (s1, s2, s3)
- Batch or grouped ORM work supports consolidating record processing and aggregate reads instead of initiating a search per row. (s2, s4)

## Correct usage and testing strategy

Measure query counts on an identified fixture before replacing a per-record lookup. Keep the result set together, compare a batch query and the original behavior, then repeat under an ordinary user.

## Known limitations

Query counts are workload measurements. Source inspection verifies the available methods, not the query total of a specific project.

## Related engineering rules

`EOC-ODO-005`, `EOC-PERF-001`, `EOC-PERF-002`, `EOC-PERF-003`.

## Source evidence

- s1 — [Environment cache](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py#L45-L58)
- s2 — [search_fetch](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1452)
- s3 — [fetch](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L3100)
- s4 — [_read_group](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1996)
