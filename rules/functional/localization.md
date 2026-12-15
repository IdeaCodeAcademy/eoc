---
{
  "id": "EOC-FUNC-004",
  "title": "Use project localization and preserve translatable messages",
  "category": "functional",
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
      "url": "https://www.odoo.com/documentation/20.0/sl/developer/howtos/translations.html",
      "version": "20.0"
    },
    {
      "url": "https://www.odoo.com/documentation/20.0/applications/finance/accounting/fiscal_localizations.html"
    }
  ],
  "related": [
    "EOC-FUNC-001",
    "EOC-FUNC-002",
    "EOC-MIG-002"
  ],
  "paths": [
    "**/i18n/**",
    "**/views/**",
    "**/report/**"
  ],
  "extensions": [
    ".py",
    ".js",
    ".xml",
    ".po",
    ".pot"
  ]
}
---

# Use project localization and preserve translatable messages

## Purpose

Keep user-facing content translatable and business output aligned with each company's configured localization.

## Applicability

Labels, validation messages, reports, monetary and date formats, and fiscal localization behavior.

## Requirement

Mark translatable literal messages with the verified mechanisms and place variable data in placeholders. Use the target's formatting helpers and configured country localization for company-specific behavior. Verify any change to localization-specific tax or document rules against the project's authoritative requirements.

## Rationale

Literal translation keys can be extracted and translated consistently, while company and language settings may change the correct output.

## Compliant example

Use a translatable approval message with a placeholder for the purchase number, and verify the rendered document using the owning company's currency and language settings.

## Non-compliant example

Construct an English message before translation and assume that the same tax formatting is appropriate for all companies.

## Exceptions

Technical identifiers, protocol values, and explicitly required fixed-format content stay stable. Keep those separate from user-facing text.

## Verification procedure

Inspect extraction or locale resources and verify representative output in two configured languages or companies where applicable. Check populated variables and formatted totals.

## Related rules

See `EOC-FUNC-001`, `EOC-FUNC-002`, `EOC-MIG-002`.

## Source references

[Odoo 20.0 module translation guide](https://www.odoo.com/documentation/20.0/sl/developer/howtos/translations.html). [Odoo 20.0 fiscal localization documentation](https://www.odoo.com/documentation/20.0/applications/finance/accounting/fiscal_localizations.html).

## Version applicability

This rule references Odoo 20.0 translation and localization mechanisms. Specific localization modules and fiscal behavior require target and project verification.
