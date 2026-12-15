# Evidence and source revision policy

Use the source appropriate to the claim. Prefer exact target implementation,
then version-matched official docs, licensed Enterprise source when relevant
and authorized, official tests, maintained OCA guidance, verified project
source, and plainly labeled engineering recommendations. An official test
file is source evidence; executing the test is a separate observation.

## Baseline

No sibling Odoo Community or Enterprise source checkout was identified in the
working directory inventory. Phase 2 verified the Phase 1 public Community
pin `3cd2912ec1fd23193316157c1fa0001226b5cda0` without changing it.
On December 14, 2026 the upstream `20.0` branch API returned that commit and
the comparison reported `identical`, with zero commits ahead or behind.
[GitHub branch record](https://api.github.com/repos/odoo/odoo/branches/20.0) ·
[Exact comparison](https://api.github.com/repos/odoo/odoo/compare/3cd2912ec1fd23193316157c1fa0001226b5cda0...20.0).
Enterprise implementation coverage depends on future authorized evidence.

## Independent classifications

| Classification | Values |
| --- | --- |
| Verification | `VERIFIED`, `PARTIALLY_VERIFIED`, `UNVERIFIED`, `DEPRECATED`, `NOT_APPLICABLE` |
| Freshness | `CURRENT`, `STALE`, `UNKNOWN` |

Record repository and revision, relative path and symbol, line range when
checked, verification date and method, edition and series, and a content
fingerprint when available. A checksum indicates byte identity. It cannot
establish the meaning or completeness of an observation.

When a source moves, compare against the new revision before refreshing the
canonical registry. Use a local revision override to identify affected
documents. The old reference, verification status, date, and fingerprint
remain available for audit; no new revision automatically earns verification.
Unknown source versions remain unknown. Verify applicable claims individually
and update scope and evidence through normal review.

```sh
python -m eoc knowledge stale --source-revision odoo-community=0000000000000000000000000000000000000001
```

The override above is synthetic; it demonstrates change detection without
asserting that the revision exists or checking it out.
