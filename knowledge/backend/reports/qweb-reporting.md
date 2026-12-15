---
{
  "id": "EOC-KB-BE-005",
  "title": "Report actions and QWeb rendering",
  "category": "backend",
  "topic": "reports",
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
    "ir.actions.report",
    "ir.qweb"
  ],
  "fields": [],
  "methods": [
    "ir.actions.report._render_qweb_pdf",
    "ir.qweb._render"
  ],
  "related_rules": [
    "EOC-FE-004",
    "EOC-ODO-002",
    "EOC-TEST-002"
  ],
  "related_knowledge": [
    "EOC-KB-FE-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_actions_report.py",
      "symbol": "IrActionsReport._render_qweb_pdf",
      "lines": [
        677,
        677
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_actions_report.py#L677",
      "verified_on": "2026-12-14",
      "method": "source-inspection"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/addons/base/models/ir_qweb.py",
      "symbol": "IrQweb._render",
      "lines": [
        711,
        711
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_qweb.py#L711",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:98605536f7e2137e341b0c4ade5bdf9279339a776541e15e034d4ab784f14fee"
    }
  ],
  "keywords": [
    "QWeb reports",
    "PDF report",
    "report action",
    "template rendering"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "The report action provides a PDF render path, and server QWeb takes a template and a value mapping. Report actions, template selection, and record data are separate pieces of the render flow.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "A source inspection does not prove rendering dependencies, installed custom templates, or access to report payloads in a live database."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Report actions and QWeb rendering

## Overview

- The report action provides a PDF render path, and server QWeb takes a template and a value mapping. Report actions, template selection, and record data are separate pieces of the render flow. (s1, s2)

## Correct usage and testing strategy

Identify the report action and inherited templates before changing layout. Test HTML or PDF output in the proper language and company with both a single record and a batch.

## Known limitations

A source inspection does not prove rendering dependencies, installed custom templates, or access to report payloads in a live database.

## Related engineering rules

`EOC-FE-004`, `EOC-ODO-002`, `EOC-TEST-002`.

## Source evidence

- s1 — [IrActionsReport._render_qweb_pdf](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_actions_report.py#L677)
- s2 — [IrQweb._render](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_qweb.py#L711)
