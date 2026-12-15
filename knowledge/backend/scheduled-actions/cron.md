---
{
  "id": "EOC-KB-BE-004",
  "title": "Scheduled actions and bounded work",
  "category": "backend",
  "topic": "scheduled-actions",
  "versions": [
    "20.0"
  ],
  "editions": [
    "community"
  ],
  "verification_status": "VERIFIED",
  "knowledge_type": "technical",
  "modules": [
    "base"
  ],
  "models": [
    "ir.cron"
  ],
  "fields": [],
  "methods": [
    "ir.cron._commit_progress"
  ],
  "related_rules": [
    "EOC-ODO-015",
    "EOC-DB-003",
    "EOC-PERF-001"
  ],
  "related_knowledge": [
    "EOC-KB-TX-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_cron.py",
      "symbol": "IrCron",
      "lines": [
        93,
        103
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L93-L103",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:032ad7fa1f6f8f4c018ee2a8db1650a261c938dc2dc7e6f013ca9e748162c679"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_cron.py",
      "symbol": "IrCron._commit_progress",
      "lines": [
        872,
        872
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L872",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:032ad7fa1f6f8f4c018ee2a8db1650a261c938dc2dc7e6f013ca9e748162c679"
    }
  ],
  "keywords": [
    "scheduled action",
    "cron",
    "batch job",
    "progress"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "Scheduled actions are represented by ir.cron. The model exposes a progress method for bounded cron work under the scheduler's transaction conventions.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Scheduling configuration, user context, and whether a job is enabled come from the deployment."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Scheduled actions and bounded work

## Overview

- Scheduled actions are represented by ir.cron. The model exposes a progress method for bounded cron work under the scheduler's transaction conventions. (s1, s2)

## Correct usage and testing strategy

Process a limited batch for the authorized company scope. Test retry and partial progress with disposable job data, including how a second run treats already processed records.

## Known limitations

Scheduling configuration, user context, and whether a job is enabled come from the deployment.

## Related engineering rules

`EOC-ODO-015`, `EOC-DB-003`, `EOC-PERF-001`.

## Source evidence

- s1 — [IrCron](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L93-L103)
- s2 — [IrCron._commit_progress](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py#L872)
