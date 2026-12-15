# Phase 9 acceptance

Scope limited to local engineering and documented external observations on 2026-12-15. Production release remains **BLOCKED**. No external writes, messages, deployment, tunnel, global configuration changes or publication are part of this delivery.

## Independent categories

| ID | Category | Status | Evidence and boundary |
| --- | --- | --- | --- |
| A | Offline MCP engineering | PASS | Optional SDK isolation, local authorization, registries, scoped services, proposals and offline regression suite |
| B | MCP protocol interoperability | PASS | Real pinned SDK sessions with STDIO and authenticated HTTP loopback plus local provider fixtures |
| C | Local Codex integration | PASS | [Native receipt](../evaluations/phase-9-codex.json) records configuration, SDK checks and seven model-driven tool calls on synthetic data |
| D | Live Odoo | BLOCKED | Host metadata reads for `purchase.order` and `project.task` required reauthentication. No HR or employee records were retrieved. |
| E | Live GitHub | PARTIAL | Authenticated host connector read the public [purchase manifest](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py). The EOC adapter normalized it and matched the current local index. Direct EOC-to-GitHub MCP negotiation was NOT RUN. |
| F | Live self-hosted GitLab | BLOCKED | No approved self-managed target and dedicated credential were configured. |
| G | Hosted ChatGPT | NOT RUN | [Preparation](phase-9-platforms.md) only. No reachable deployment, tunnel or registration. |
| H | Authorization and privacy | PASS | Scoped local tests for denial, per-process secret isolation, project and organization boundaries, audit minimization and untrusted data. No production assurance or independent penetration test. |

[Host observations](../evaluations/phase-9-host-evidence.json) are separate from [fixture evaluations](../evaluations/phase-9-results.json). The host read at the requested SHA returned 2,165 bytes. It was checked against the authorized static checkout at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. Matching bytes do not establish branch head or runtime installation.

## Baseline

Before edits, all 628 files in the Phase 8 ZIP matched the checkout. ZIP SHA-256 was `0d6a8ccafa117d51f8f2f89554b4c64824a0704b69b0b8810f59349612addc67`. The repository and seven catalog validators, 355 tests, 111 earlier evaluation cases, workflow recovery, rework and local skill and role discovery passed. The Phase 6 report matched byte-for-byte. The preserved catalogs contain 71 rules, 31 knowledge documents, 48 skills, 18 roles, 20 commands, 14 workflows, 25 internal events, 15 hooks, 12 gates, 15 memory types and six scopes.

Previous reports, evaluation receipts and test files are protected during packaging. Unrelated files from the working tree stay in place. See the companion inventory for the full tree and comparison with Phase 8. The package excludes private state and configurations, caches, VCS internals, standalone operator prompt files, credentials, databases and customer or Enterprise checkouts.

## What to reproduce

Use the [quick start](phase-9-operations.md) and [integration suite](../integration/README.md). The [scenario report](../evaluations/phase-9-results.json) records the expected assertion, observation and test method for A–Z plus six supplemental checks. The duplicate-read assertion shares case E. Scenario totals must not be added to the automated test count. The [16-step demonstration](phase-9-demonstration.md) reopens persisted workflow artifacts in a temporary project. A source check passed, the reuse gate warned, four business criteria remain unverified and design is waiting for human approval. Both write proposals remain disabled.

The [benchmark](phase-9-performance.md) used a synthetic purchase module on an Apple M5 with 16 GiB of memory. [Observed samples](../evaluations/phase-9-performance.json) include registration, dispatch, transport, normalization, source, knowledge, memory, role and context costs. Five starts yielded median ready times of 492.8 ms over STDIO and 516.2 ms over HTTP. With 20 timed calls, median context generation took 63.3 ms directly, 71.9 ms over STDIO and 72.8 ms over HTTP. Descriptors measured 80,194 bytes for 47 tools, 65,215 bytes for a 38-tool developer profile and 7,110 bytes for the four-tool default. Schema bytes exclude client-specific framing. No external latency was measured.

## Python compatibility

Each row covers the original automated suite and the Phase 9 additions. Offline tests run with the host interpreter. A separate virtual environment at the same version runs SDK tests. Earlier scenarios comprise 15 skill, 20 agent, 24 workflow, 26 quality and 26 memory cases. The Phase 9 evaluation reuses named test assertions. The companion clean-validation JSON binds final rerun results to the delivered ZIP digest.

| CPython on macOS arm64 | Offline | SDK | Earlier scenarios | Phase 9 main + supplemental |
| --- | --- | --- | --- | --- |
| 3.11.15 | 393 | 26 | 111 | 26 + 6 |
| 3.12.13 | 393 | 26 | 111 | 26 + 6 |
| 3.13.16 | 393 | 26 | 111 | 26 + 6 |
| 3.14.6 | 393 | 26 | 111 | 26 + 6 |
| 3.14.8 | 393 | 26 | 111 | 26 + 6 |
| 3.14.10 | 393 | 26 | 111 | 26 + 6 |

The first extracted candidate ran 392 offline and 25 SDK tests per build. The added catalog consistency and end-to-end connector bridge tests were then executed separately on all six builds. Full suites on 3.14.8 also passed together with those additions. Each final delivery requires a new extraction and full rerun. Other operating systems and interpreters are unverified.

Ruff passed for Phase 9 Python files and the CLI entry point. The EOC package-wide diagnostic count fell from 57 to 56 after correcting the touched entry-point import order. Existing unrelated findings remain, including import order and exception choice in the local runner. The separate earlier demo addon still reports eight advisory findings across six Python files, including registration imports, manifest syntax, ordering and a mutable class attribute. No addon source was changed or packaged. The repository-wide lint check is not green.

## Phase 9 criteria

A PASS in this table is limited to the named engineering check. Categories D–G above govern live coverage.

| ID | Status | Evidence |
| --- | --- | --- |
| P9-01 | PASS | Phase 8 file comparison, 164 protected files preserved, previous tests and scenarios rerun |
| P9-02 | PASS | [Architecture and capability matrix](phase-9-architecture.md) trace both roles and their service boundaries |
| P9-03 | PASS | [SDK server](../eoc/mcp_server.py) provides lifecycle, registries, reads and structured errors |
| P9-04 | PASS | A, subprocess STDIO initialization, calls and graceful EOF |
| P9-05 | PASS | B, authenticated loopback plus Host, Origin, route and size denials |
| P9-06 | PASS | C, four supported negotiation replies and unsupported proposal fallback |
| P9-07 | PASS | [Client manager](../eoc/mcp_client.py) exercised on subprocess and HTTP peers, J–M |
| P9-08 | PASS | [47 descriptors](../mcp/catalog.json), snapshot comparison and Draft 2020-12 schema checks |
| P9-09 | PASS | D, E, H, I, paging, repeated calls and invalid or denied requests |
| P9-10 | PASS | F and N, scoped resource read and unauthorized resource refusal |
| P9-11 | PASS | G, parameterized Myanmar prompt with the original query and scoped context |
| P9-12 | PASS | [Six profiles](phase-9-operations.md), custom allowlist, host ceilings and protected configuration |
| P9-13 | PASS | [Connector registry](../eoc/mcp_connectors.py), explicit registrations and advertised capability intersection |
| P9-14 | PASS | [Configuration tests](../tests/test_phase_9_client.py), disabled defaults and rejected unsafe registration |
| P9-15 | PASS | U and Z, Odoo fixture ticket and metadata comparison |
| P9-16 | PASS | V and P, GitHub fixture file evidence and revision mismatch. See category E for public evidence. |
| P9-17 | PASS | W and Z, self-managed GitLab mappings and synthetic review |
| P9-18 | PASS | R, no write dispatcher and no mutation tools |
| P9-19 | PASS | [Policy tests](../tests/test_phase_9_mcp.py) and service checks refuse role or request escalation |
| P9-20 | PASS | R and S, Phase 6 approval binding, expiration, fingerprint and disabled write assessment |
| P9-21 | PASS | N and O, active project and cross-project exclusions |
| P9-22 | PASS | Two isolated credential-bearing fixture processes, reserved and duplicate credential denials |
| P9-23 | PASS | T, synthetic key, path, contact and error redaction, metadata-only audit |
| P9-24 | PASS | O, X and Z, scoped memory, evidence rights and unapproved candidate capture |
| P9-25 | PASS | P, Y, static source resolution and public file digest comparison |
| P9-26 | PASS | Q and Z, stale run denial, duplicate intake and verified workflow persistence |
| P9-27 | PASS | Phase 7 observations reloaded with historical scope. The actual reuse warning is retained. |
| P9-28 | PASS | Z and [public-source replay](../evaluations/phase-9-demonstration.json), no business action executed |
| P9-29 | PASS | Temporary isolated Codex configuration, independent SDK calls and a separate native turn |
| P9-30 | PASS | [Hosted requirements and fallback](phase-9-platforms.md) documented |
| P9-31 | PASS | [MCP CLI](../eoc/mcp_cli.py), offline checks, authenticated probes and earlier CLI regressions |
| P9-32 | PASS | [A–Z and supplemental results](../evaluations/phase-9-results.json), all expected assertions observed |
| P9-33 | PASS | [Direct, dispatch and transport measurements](../evaluations/phase-9-performance.json) |
| P9-34 | PASS | 355 preserved tests plus 38 offline and 26 protocol additions |
| P9-35 | PASS | Markdown local targets, reference catalog consistency and example parse checks |
| P9-36 | PASS | Extracted candidate verified. Companion archive integrity, checksum and clean-validation receipts identify the exact final delivery. |

## Remaining limits

The live Odoo account needs reauthentication and scoped authorization. Dedicated EOC peer endpoints, validated provider mappings and least-privilege credentials remain prerequisites for real remote tests. Hosted ChatGPT access requires separate approval and identity controls. The session-based SDK pin, local-token model, dependency updates, workload scale and privacy review require reassessment before deployment. The earlier production approval and rollback blockers remain in force. Work ends at Phase 9.
