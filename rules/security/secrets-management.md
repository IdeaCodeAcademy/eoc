---
{
  "id": "EOC-SEC-006",
  "title": "Keep live credentials out of repository artifacts",
  "category": "security",
  "severity": "critical",
  "enforcement": "MUST_NOT",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "safety",
  "global": true,
  "sources": [
    {
      "url": "https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html"
    }
  ],
  "related": [
    "EOC-SEC-005",
    "EOC-INT-001"
  ]
}
---

# Keep live credentials out of repository artifacts

## Purpose

Prevent accidental credentials disclosure in code, tooling, and agent work products.

## Applicability

All EOC or Odoo changes, including deployment inputs, logs, comments, prompts, and test artifacts.

## Requirement

Never include live tokens, passwords, secret keys, session material, or signed private URLs in tracked files, prompts, logs, or exports. Provision runtime secrets through the project's approved mechanism and restrict them to the consuming workload.

## Rationale

Removing a credential from a current file leaves copies in history, archives, and logs. Rotation or revocation is needed when exposure is confirmed.

## Compliant example

Document the variable name with a synthetic placeholder and inject the actual secret into the authorized service at runtime.

## Non-compliant example

Commit a working external API token as a test convenience or include it in a handoff transcript.

## Exceptions

Synthetic fixtures and public identifiers are acceptable when visibly fictional and incapable of authorizing access. Live credentials have no publishing exception.

## Verification procedure

Review staged files and generated artifacts for credential material. Run the project's approved local secret checks if available. If exposure is confirmed, follow the authorized incident process and retain only redacted evidence.

## Related rules

See `EOC-SEC-005`, `EOC-INT-001`.

## Source references

[OWASP Secrets Management guidance](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## Version applicability

Applies to every target version, edition, and host. This is a mandatory global EOC safety rule.
