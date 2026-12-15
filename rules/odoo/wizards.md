---
{
  "id": "EOC-ODO-014",
  "title": "Keep temporary wizard state separate from durable business state",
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
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models_transient.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "odoo/orm/models_transient.py",
      "symbol": "TransientModel"
    },
    {
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/wizard/bill_to_po_wizard.py",
      "version": "20.0",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "path": "addons/purchase/wizard/bill_to_po_wizard.py",
      "symbol": "BillToPoWizard"
    }
  ],
  "related": [
    "EOC-ODO-009",
    "EOC-ODO-011"
  ],
  "paths": [
    "**/wizard/**"
  ],
  "extensions": [
    ".py",
    ".xml"
  ]
}
---

# Keep temporary wizard state separate from durable business state

## Purpose

Use wizard records to guide an operation while keeping its durable effects on the owning model.

## Applicability

Wizard models, actions that open wizards, and operations triggered by wizard confirmation.

## Requirement

Treat wizard storage and selection context as temporary. Recheck selected records and user authorization when the confirmation applies changes. Use the owning model for persistent business logic and keep any audit data in durable storage.

## Rationale

Wizard rows can be vacuumed. The underlying records, company access, or status can change between opening and confirming a wizard.

## Compliant example

A bulk approval wizard keeps temporary display choices, revalidates the selected records, then calls the authorized order action.

## Non-compliant example

Keep the only audit evidence on the transient record or trust selection defaults as authorization for the final write.

## Exceptions

A multi-session process that must retain submissions, history, or responsibility can use a dedicated persisted model and an optional wizard for data entry.

## Verification procedure

Inspect transient access configuration and selected record handling. Exercise opening, canceling, confirming, and rejection when a selected record becomes unavailable.

## Related rules

See `EOC-ODO-009`, `EOC-ODO-011`.

## Source references

- [Odoo 20.0 `TransientModel`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models_transient.py).
- [Odoo 20.0 `BillToPoWizard`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/wizard/bill_to_po_wizard.py).

## Version applicability

Checked against the pinned Odoo 20.0 Community source. Apply the same review to Enterprise and verify any installed overrides against authorized source.
