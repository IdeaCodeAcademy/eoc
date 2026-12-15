# Phase 3 acceptance report

Phase 3 delivers read-only Odoo source discovery, project-bound indexing,
criterion review and impact, and portable source-aware context. The
[Phase 0](phase-acceptance.md), [Phase 1](phase-1-acceptance.md), and
[Phase 2](phase-2-acceptance.md) acceptance reports remain unchanged.

## Baseline before edits

All three existing validators passed on the original workspace. The
rule catalog had 71 rules. The knowledge catalog had 31 documents, with
30 verified Community documents and one unverified Enterprise advisory.
All 56 existing tests and `git diff --check` passed.

## Real Odoo source validation

No suitable authorized local Community checkout was found in the inspected
workspace. A temporary sparse public checkout was reconstructed from the
pinned archive and Git tree. The SHA-1 Git blob identity was independently
checked for all 3,680 retrieved regular files in the selected slice. The
checkout was detached and clean at
[`3cd2912ec1fd23193316157c1fa0001226b5cda0`](https://github.com/odoo/odoo/commit/3cd2912ec1fd23193316157c1fa0001226b5cda0).
The official `20.0` branch was one commit ahead during this check, and the
[comparison](https://api.github.com/repos/odoo/odoo/compare/3cd2912ec1fd23193316157c1fa0001226b5cda0...20.0)
confirmed the accepted pin as the merge base. The pin was retained.

The selected addons were `base`, `purchase`, `purchase_stock`, `sale`,
`sale_stock`, `stock`, `account`, `mrp`, `hr`, `hr_holidays`, and
`project`. The index used the supported source file types. It did not load
Odoo, install addons, or contact a database.

| Observed indexed example | Source pointer |
| --- | --- |
| `purchase.order.amount_total` | `addons/purchase/models/purchase_order.py:144` |
| `purchase.order.button_approve` | `addons/purchase/models/purchase_order.py:704–708` |
| `purchase.order.button_confirm` | `addons/purchase/models/purchase_order.py:714–727` |
| `purchase.order._approval_allowed` | `addons/purchase/models/purchase_order.py:1339–1348` |
| `res.company.po_double_validation` / `po_double_validation_amount` | `addons/purchase/models/res_company.py:33` / `:39` |
| `res.config.settings.po_double_validation_amount` | `addons/purchase/models/res_config_settings.py:14` |
| `purchase_stock` approval extension | `addons/purchase_stock/models/purchase_order.py:211–215` |

Feature discovery surfaced both settings and approval methods, with
`EOC-KB-PUR-002` as the first Phase 2 knowledge hit. Static contributors
to `purchase.order` included `purchase` and `purchase_stock`. A depth-one
impact query also identified `account` as a potential affected addon, not a
runtime dependency confirmation. Gap AC-01 matched two current declarations
and AC-02 matched none. Both remained UNVERIFIED pending reviewed business
fit. The source-aware Markdown context returned OK and used 7,218 estimated
units of the 8,000 budget.

## Performance

macOS 27.2.1 on Apple M5 arm64 (10 logical CPUs, 16 GiB RAM),
CPython 3.14.8 and SQLite 3.53.4.
Index measurements used the public slice and a separate temporary copied
slice for the one-file edit. Timings for scans include loading the project
descriptor and source snapshot. Search timings cover 100 warmed FTS5 queries
against the already opened project descriptor, excluding CLI startup.

| Measure | Observed result |
| --- | ---: |
| Git repositories / modules / supported source files | 1 / 11 / 2,315 |
| Indexed entities / model declarations | 31,546 / 549 |
| Field declarations / method declarations | 5,026 / 8,391 |
| Views / XML IDs | 979 / 2,131 |
| Derived relationship nodes / edges | 34,248 / 74,675 |
| Parser diagnostics in this supported-source slice | 0 |
| Inventory diagnostics | 34, including 33 out-of-slice dependencies and one unresolved asset path |
| Initial scan | 3,785.586 ms |
| No-change scan | 513.531 ms, zero files reparsed |
| One changed-file scan in a detached copy | 248.693 ms, one file reparsed |
| Private SQLite index | 39,436,288 bytes |
| Peak RSS, scan stage / whole benchmark including graph | 92,798,976 / 287,522,816 bytes |
| Search median / p95 | 18.525 / 18.991 ms |

These measurements describe the selected corpus. They are not a throughput
guarantee. The measured search was `purchase approval by amount` using
indexed lexical candidates, without graph or report rendering overhead.

## Acceptance matrix

| Criterion | Status | Evidence |
| --- | --- | --- |
| P3-01 · Existing phases preserved | PASS | Accepted reports, rule and knowledge catalogs and all original test files compared byte-for-byte. The 56 baseline tests remain in the suite. |
| P3-02 · Project detection | PASS | Native, Compose and INI fixtures exercised. The detached public checkout reported the expected version, revision and clean state. |
| P3-03 · Source configuration | PASS | Ordered source and addon paths, project-local override and validation of missing or unsafe roots exercised. |
| P3-04 · Module discovery | PASS | Manifest literals, duplicate/shadowed paths, dependencies and declaration diagnostics tested. Eleven real modules indexed. |
| P3-05 · Python AST | PASS | Multiline aliases and unavailable expressions exercised without importing or running source modules. |
| P3-06 · Models and fields | PASS | Purchase model and threshold/amount field lookups matched the pinned source. |
| P3-07 · Methods and decorators | PASS | Python source spans and decorator extraction tested, including exact approval method evidence. |
| P3-08 · Inheritance analysis | PASS | Classical, extension and delegation fixtures plus real Purchase/Purchase Stock contributions. Runtime MRO remains UNKNOWN. |
| P3-09 · XML discovery | PASS | View inheritance, qualified/local IDs, malformed XML, and DTD/entity rejection covered. |
| P3-10 · Security declarations | PASS | Legacy ACL fixture and pinned Odoo 20 company restriction distinguished from effective permissions. |
| P3-11 · Frontend discovery | PASS | Static assets and conservative component, template, registration and patch detection exercised within the stated heuristic scope. |
| P3-12 · SQLite index | PASS | Private project snapshot, integrity checks, atomic updates and rollback on interruption exercised. |
| P3-13 · Incremental indexing | PASS | No-change scan parsed zero files. The copy with one modified file parsed one. |
| P3-14 · Deleted and renamed files | PASS | Snapshot removed obsolete paths and indexed the moved declarations at their new paths in synthetic tests. |
| P3-15 · Relationships | PASS | Forward/reverse traversal, bounded depth, cycles, graph output and ambiguity fixtures exercised. |
| P3-16 · Feature discovery | PASS | Public Purchase settings and methods, local SQLite candidate search, Phase 2 knowledge, and curated Myanmar alias tests. |
| P3-17 · Gap analysis | PASS | Review-gated fixture classifications exercised. Public Purchase sample retained two UNVERIFIED criteria and matched two references for AC-01. |
| P3-18 · Impact analysis | PASS | Bounded dependency and test candidates, with possible impacts on Purchase, Purchase Stock and Accounting in the public sample. |
| P3-19 · Source traceability | PASS | Relative path, actual symbol/span, observed revision, dirty state, parser and fingerprint reported. Staleness tested. |
| P3-20 · Source-aware context | PASS | Opt-in source evidence, inheritance, gap, impact and budget behavior verified. The 8,000-unit real example selected local evidence and kept mandatory rules. |
| P3-21 · Host adapters | PASS | Discovery-first Codex commands, ChatGPT manual fallback and reusable prompts documented. |
| P3-22 · Project isolation | PASS | Foreign cache, changed authorized scope, sensitive config output, symlink boundaries, and explicit configuration for absolute roots tested. Private indexes excluded from ZIP. |
| P3-23 · Real Community source | PASS | Exact pinned public slice, all eight requested addons present in the index, and Purchase approval declarations checked. |
| P3-24 · Performance benchmark | PASS | Independent scan and query measurements recorded above, with a disposable one-file edit. |
| P3-25 · Regression tests | PASS | 103 tests passed on all four available supported Python interpreters. |
| P3-26 · Documentation and clean ZIP | PASS | Relative links checked. Integrity and byte comparison passed. Clean extracted ZIP passed all three validators and 103 tests. |

| CPython on macOS arm64 | Repository, rule and knowledge validators | Automated tests |
| --- | --- | --- |
| 3.11.15 | PASS | 103 passed |
| 3.12.13 | PASS | 103 passed |
| 3.13.16 | PASS | 103 passed |
| 3.14.8 | PASS | 103 passed |

## Boundaries after delivery

- Odoo runtime, installed addons, effective access, final composed views,
  runtime MRO and actual business acceptance are **NOT RUN** or **UNKNOWN**.
  The final real-source scan used CPython 3.14.8. Older interpreters report
  unsupported newer source syntax when encountered.
- Enterprise, OCA, and customer-specific sources were unavailable in the
  real-source exercise. Their relationships were exercised with synthetic
  fixtures. No customer or Enterprise source or private index is shipped.
- JavaScript and dynamic calls are heuristic or unresolved where full
  static reconstruction is unavailable. Compose detection uses literal
  hints. Git worktree indirection, runtime mounts, and dynamic environment
  substitution can require separately supplied evidence.
- The public source slice does not close the full dependency graph. The
  index is not an Odoo install or a test approval.
