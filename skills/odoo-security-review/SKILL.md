---
name: odoo-security-review
description: "Defensively review Odoo access declarations, public operations, and company scope against a role and data matrix."
---

# Review Odoo authorization defensively

## Scope

Use for a scoped authorization review, permission regression, or data visibility concern. For a view-only visibility change, identify the UI scope before examining access declarations.

## Inputs and source discovery

Start with the redacted change or use case, target revision, permitted roles, allowed companies, and affected records. Check `source status` and `source security MODEL`. Read the actual declarations and caller for each affected operation.

## Procedure

1. Build a matrix of actor × operation × company/record outcome. Separate model permissions, group implication, record domains, field restrictions, and business authorization.
2. Trace public operations and alternate entry points to the same server checks. For privileged operations, record why elevation is needed, which records it can affect, and how caller or company scope is established.
3. Check what inputs change ownership, scope, or state and where they are validated. Review sensitive payloads, logs, and exports using redacted metadata.
4. Propose allow and deny cases using ordinary synthetic users, shared and restricted records, and two companies where relevant.

## Example

For a fictional approval action, compare the policy for a buyer and a manager on Company A and Company B records. Check the server action and scoped record access separately from button visibility.

## Deliverable and verification

Return findings with severity, relative path and symbol, expected versus observed scope, consequence, smallest correction, and regression check. Label declared access, potential effective access, and observed runtime access separately.

## Stop and recover

Stop an effective-permission conclusion if the active groups, company memberships, installed addons, or runtime result are unavailable. Continue with declaration findings and list the smallest missing evidence.

## References

- [EOC-SEC-001](../../rules/security/access-rights.md).
- [EOC-SEC-002](../../rules/security/record-rules.md).
- [EOC-SEC-003](../../rules/security/sudo-usage.md).
- [EOC-SEC-004](../../rules/security/input-validation.md).
- [EOC-SEC-005](../../rules/security/data-privacy.md).
- [EOC-FUNC-001](../../rules/functional/multi-company.md).
- [EOC-KB-SEC-001](../../knowledge/security/access-rights/access-domains.md).
- [EOC-KB-SEC-002](../../knowledge/security/multi-company/company-visibility.md).
- [EOC-KB-BE-003](../../knowledge/backend/controllers/request-boundary.md).
