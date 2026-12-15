# Verify rules and Odoo claims

## Declare authority

| Metadata | Meaning |
| --- | --- |
| `official_odoo` | Published requirement or convention for the cited upstream context |
| `odoo_behavior` | Behavior observed in official implementation or its tests |
| `oca` | Guidance applicable to the OCA project or an adopting repository |
| `eoc` | EOC engineering convention or recommendation |
| `organization` | Approved local policy supported by identified evidence |

Determine the series and edition from authorized evidence. Prefer official, versioned documentation and exact source revisions. Where a claim concerns a specific behavior, capture the path and symbol and compare the documented behavior with the implementation. Use licensed Enterprise source only in an authorized project. Publish references and redacted claims while keeping the proprietary source in its authorized location.

| Evidence label | Use |
| --- | --- |
| `VERIFIED` | Direct authoritative evidence supports the stated scope |
| `PARTIALLY_VERIFIED` | Evidence covers a subset; identify the missing edition, situation, or revision |
| `UNVERIFIED` | Required source or context is unavailable; state the smallest missing artifact |
| `DEPRECATED` | Evidence supports marking earlier guidance obsolete; record the replacement when known |
| `NOT_APPLICABLE` | A recommendation or operating control makes no Odoo implementation claim |

The offline validator checks the structure and consistency of declared evidence. It neither opens external links nor verifies claims. An upstream test definition counts as source evidence. Actual runtime results require an identified, authorized test execution. Keep report labels for structural checks, source inspection, and tests separate.

For example, a pinned Community Purchase access declaration can establish the file layout and company restriction used at that revision. Applicability to a deployed database depends on effective installed addons and configuration. Enterprise-only overrides remain unverified until inspected with authorization.
