---
{
  "id": "EOC-ODO-015",
  "title": "Make scheduled work bounded and safe to resume",
  "category": "odoo",
  "severity": "high",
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
  "layer": "odoo",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_cron.py",
      "symbol": "IrCron._commit_progress"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/addons/base/models/ir_cron.py",
      "symbol": "IrCron._callback"
    }
  ],
  "related": [
    "EOC-ODO-011",
    "EOC-ODO-013"
  ],
  "extensions": [
    ".py",
    ".xml"
  ]
}
---

# Make scheduled work bounded and safe to resume

## Purpose

Keep recurring background operations predictable under load and after a retry.

## Applicability

New or modified `ir.cron` jobs and model methods called by jobs.

## Requirement

Use an intentional execution user and company scope. Process bounded batches from an explicit domain and order. Ensure a repeated run can safely revisit work after failure. When using `_commit_progress`, verify the target cron boundary and stop when the available run time is exhausted.

## Rationale

Large scans exhaust worker time. Partial failure and repeated schedules can duplicate operations when completed work cannot be recognized.

## Compliant example

A reminder job handles an ordered, limited set of eligible records, records each completed delivery with a stable key, and resumes from remaining work.

## Non-compliant example

Load every matching record, send a message for each row, and restart the full set after any exception.

## Exceptions

A demonstrably small maintenance job can complete in one transaction when it needs all-or-nothing effects and has a firm upper bound.

## Verification procedure

Inspect the job definition, execution user, and model method. Run a representative repeat and interruption case in a disposable test environment and verify bounded work and stable results.

## Related rules

See `EOC-ODO-011`, `EOC-ODO-013`.

## Source references

- [Odoo 20.0 `IrCron._commit_progress`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py).
- [Odoo 20.0 `IrCron._callback`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_cron.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
