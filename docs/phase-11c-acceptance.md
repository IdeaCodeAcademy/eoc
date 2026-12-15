# Phase 11C acceptance protocol

EOC 0.2.0a2, local alpha, branch 20.0. The product version advances because
installation ownership, platform handling, CLI surface, package contents
and runtime evidence all changed. Preserve the previous alpha for comparison.
Production release is BLOCKED. Phase 12 requires a separate decision.

The release's **dated acceptance report** and run evidence accompany the ZIP.
This file defines the conditions for evaluating the exact candidate. A report
from a different candidate cannot qualify a new build. A single successful
test case has no authority to change global version support.

| IDs | Condition | Evidence to inspect |
| --- | --- | --- |
| 01–02 | Compare with the 786-file Phase 11B archive. Retain every earlier test. Classify Ruff without suppressions. | Inventory, regression receipt, [lint review](phase-11c-lint.md) |
| 03–06 | Pin reviewed inputs, bound resources, reuse Phase 7 and prove environment identity. | [Runtime guide](phase-11c-runtime.md), registry, steps, configuration and recovery tests |
| 07–11 | Evaluate 20.0, 19.0, 18.0, 17.0 and 16.0 separately. | One owned run per series with loaded release hash and actual environment |
| 12–14 | Require all named methods, populated baseline and update, exact preserved fields and new functionality. | [Fixtures](phase-11c-fixtures.md), suite summaries and ORM observations |
| 15–17 | Exercise allowed and denied access with ordinary principals, multiple companies and overlapping independent transactions. | Per-stage checks, backend identities, SQL outcomes and observed final rows |
| 18–19 | Use a real browser. Verify standard module registration and approval boundaries. | Browser and purchase receipts with expected and actual values |
| 20–22 | Rehearse three mapped imports and retain the entire unverified comparison cohort. | [Reconciliation](phase-11c-reconciliation.md), identity links, check results and stable ledger |
| 23–25 | Keep unauthorized Enterprise, unexecuted native platforms, simulated checks and emulation visibly distinct. | [Platform assessment](phase-11c-platform.md), platform receipts, separate synthetic cases |
| 26–28 | Verify manual pipeline configuration, command guards and interactive dashboard. | [CI guide](phase-11c-ci.md), CLI tests and offline browser receipt |
| 29–31 | Repeat regressions and named scenarios, record measured performance, verify every owned cleanup. | Per-interpreter results, measurement scopes, before/after identifiers and counts |
| 32–34 | Compare independently built wheels, verify the sdist and bundles outside the checkout, exercise a1 to a2 and back. | Manifest, SHA-256 list, project fingerprints, repair, uninstall, English and Myanmar guides |
| 35 | Decide whether to propose additional work. | Report outstanding risks separately from release and deployment authority |

## Interpreting the release

- Report structural validation, offline unit cases, SDK integration, synthetic
  scenarios, live Odoo suites, browser observations and platform rehearsals as
  separate populations. Repeated builds are replication.
- A skipped test, unverified source, missing database identity or absent named
  suite prevents runtime success. Never reuse a successful pilot to conceal
  a failure in the final candidate.
- Record and retain failed development attempts separately from the final
  results. Report console and install warnings even if all assertions pass.
- Native Windows, WSL2, Intel macOS, hosted CI and authorized Enterprise require
  independent evidence. Full-tree lint, reviewed production approval, signing
  and a production rollback drill remain separate release concerns.
- [Quick start](phase-11c-quick-start.md) · [Myanmar](phase-11c-quick-start-my.md).
