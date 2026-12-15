---
{
  "id": "EOC-KB-SEC-002",
  "title": "Multi-company record visibility and company context",
  "category": "security",
  "topic": "multi-company",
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
    "purchase.order"
  ],
  "fields": [
    "purchase.order.company_id"
  ],
  "methods": [
    "with_company"
  ],
  "related_rules": [
    "EOC-FUNC-001",
    "EOC-SEC-002",
    "EOC-SEC-003"
  ],
  "related_knowledge": [
    "EOC-KB-SEC-001",
    "EOC-KB-ORM-001"
  ],
  "source_references": [
    {
      "id": "s1",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "addons/purchase/security/ir.access.csv",
      "symbol": "purchase_order_comp_rule",
      "lines": [
        1,
        9
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L9",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:4e2ec7ac5cd0326e20259e13726a5896e15ab4e3937aff2fd07cf012c6a4a12c"
    },
    {
      "id": "s2",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/models.py",
      "symbol": "with_company",
      "lines": [
        5479,
        5479
      ],
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5479",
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
      "path": "odoo/orm/environments.py",
      "symbol": "Environment.company",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:810258e6566cac9861c0e293dafd5bafca11683ae9821717d1e9a68ba0b6ee63"
    },
    {
      "id": "s4",
      "source": "odoo-community",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "version": "20.0",
      "edition": "community",
      "path": "odoo/orm/fields.py",
      "symbol": "company_dependent",
      "url": "https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields.py",
      "verified_on": "2026-12-14",
      "method": "source-inspection",
      "fingerprint": "sha256:990bc91296bba15e52a63dad0dda583a537f5acf08cd6a2c91403fa852929dac"
    }
  ],
  "keywords": [
    "multi company",
    "multi-company record visibility",
    "allowed companies",
    "company context",
    "company_dependent"
  ],
  "aliases": [
    "ကုမ္ပဏီ အများအပြား"
  ],
  "claims": [
    {
      "id": "c1",
      "text": "Purchase has a company-domain restriction, while the ORM environment separately determines the active company used by business operations.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s2",
        "s3"
      ]
    },
    {
      "id": "c2",
      "text": "Company-dependent values and record visibility are separate concerns; changing active company does not justify bypassing access.",
      "status": "VERIFIED",
      "sources": [
        "s1",
        "s3",
        "s4"
      ]
    }
  ],
  "relationships": [],
  "limitations": [
    "The upstream domain and company API do not certify effective permissions for a project user."
  ],
  "missing_evidence": [
    "Verify effective project overrides and behavior in an identified test database when this matters to a decision."
  ]
}
---

# Multi-company record visibility and company context

## Overview

- Purchase has a company-domain restriction, while the ORM environment separately determines the active company used by business operations. (s1, s2, s3)
- Company-dependent values and record visibility are separate concerns; changing active company does not justify bypassing access. (s1, s3, s4)

## Correct usage and testing strategy

Use a synthetic user allowed for Company A and denied Company B, then an authorized multi-company user with a separate active company. Verify visible records, company-dependent values, and intended shared records.

## Known limitations

The upstream domain and company API do not certify effective permissions for a project user.

## Related engineering rules

`EOC-FUNC-001`, `EOC-SEC-002`, `EOC-SEC-003`.

## Source evidence

- s1 — [purchase_order_comp_rule](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L9)
- s2 — [with_company](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5479)
- s3 — [Environment.company](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/environments.py)
- s4 — [company_dependent](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/fields.py)
