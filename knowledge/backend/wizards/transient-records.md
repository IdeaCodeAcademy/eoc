---
{
  "id": "EOC-KB-BE-002",
  "title": "Transient models and wizards",
  "category": "backend",
  "topic": "wizards",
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
  "models": [
    "bill.to.po.wizard"
  ],
  "fields": [],
  "methods": [
    "bill.to.po.wizard.action_add_to_po"
  ],
  "related_rules": [
    "EOC-ODO-014",
    "EOC-SEC-001"
  ],
  "related_knowledge": [],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models_transient.py",
      "symbol": "TransientModel",
      "lines": [
        10,
        10
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models_transient.py#L10",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:545442e92555a9e9da881fc57168aa806c55fd067e6a50093cf36317cefaf972"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/wizard/bill_to_po_wizard.py",
      "symbol": "BillToPoWizard",
      "lines": [
        6,
        18
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/wizard/bill_to_po_wizard.py#L6-L18",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:cb48b22640afcb8308a61c665419f8652c9772bce3636fc7876bd207141c0082"
    }
  ],
  "keywords": [
    "transient model",
    "wizard",
    "computed defaults",
    "workflow wizard"
  ],
  "aliases": [],
  "claims": [
    {
      "id": "c1",
      "text": "TransientModel supplies temporary ORM records for interactions such as wizards. The Purchase bill-to-PO wizard is a concrete example with a wizard action that operates on business records.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "Wizard visibility and record lifecycle do not establish authorization on the business record."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Transient models and wizards

## Overview

- TransientModel supplies temporary ORM records for interactions such as wizards. The Purchase bill-to-PO wizard is a concrete example with a wizard action that operates on business records. (s1, s2)

## Correct usage and testing strategy

Keep lasting state in the business model. Exercise the action on an authorized and an unauthorized target, and check behavior if the original record changed while the wizard was open.

## Known limitations

Wizard visibility and record lifecycle do not establish authorization on the business record.

## Related engineering rules

`EOC-ODO-014`, `EOC-SEC-001`.

## Source evidence

- s1 — [TransientModel](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models_transient.py#L10)
- s2 — [BillToPoWizard](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/wizard/bill_to_po_wizard.py#L6-L18)
