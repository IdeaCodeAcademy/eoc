# Phase 6.1 workflow context measurements

The computed-field workflow generated **6 of 6** representative stage packages at the original **8,000-unit** limit. The purchase configuration workflow generated **3 of 4** active agent packages at that limit. Its design stage reported `CONTEXT_OVERFLOW` and emitted no context. The pinned-source design required 8,338 units. A boundary replay blocked at 8,337 and rendered 33,350 UTF-8 bytes at 8,338.

## Representative computed-field workflow

The benchmark uses the Phase 6 source-free fixture to add a computed monetary field to `purchase.order`. A value in parentheses is the required minimum reported by an overflow. The final column is the measured indispensable package before ranked context is added.

| Stage | Agent | Phase 6 at 8,000 | Phase 6.1 at 8,000 | Phase 6.1 minimum |
| --- | --- | ---: | ---: | ---: |
| Analyze | `odoo-business-analyst` | 7,909 | 6,950 | 6,650 |
| Design | `odoo-architect` | Overflow (8,803) | 7,946 | 7,646 |
| Implementation | `odoo-backend-developer` | 7,547 | 7,184 | 6,385 |
| Review | `odoo-code-reviewer` | Overflow (8,490) | 7,737 | 7,437 |
| QA plan | `odoo-qa-engineer` | 7,908 | 7,718 | 6,956 |
| Release readiness | `odoo-release-manager` | 7,846 | 7,949 | 6,880 |

The largest indispensable computed-field packet uses 7,646 units. The 8,000-unit default keeps room for relevant material. For the measured purchase workflow, specify at least 8,338 units on the design stage when the same required input must fit. An explicitly chosen 9,000-unit budget gives that stage headroom for ranked evidence. The default stays at 8,000.

## Why design and review overflowed

Phase 6 counted the full rendered mandatory rule documents. Fourteen design rules contributed 6,295 of the 8,712 required Markdown units. Thirteen review rules contributed 5,946 of 8,424. The architect or reviewer instructions, two required skills, open evidence and critical warnings account for most of the remainder. Phase 6 reserved a separate estimated envelope of 91 design units and 66 review units. Both stages exceeded budget before adding optional evidence. The design packet had 212 duplicate URL bytes and review had 281. Eliminating all of those literal bytes would save roughly 53 and 70 units, respectively.

| Required contribution | Phase 6 design | Phase 6.1 design | Phase 6 review | Phase 6.1 review |
| --- | ---: | ---: | ---: | ---: |
| Agent instructions | 622 | 622 | 570 | 570 |
| Mandatory rules | 6,295 | 5,170 | 5,946 | 4,923 |
| Skill instructions | 1,093 | 1,094 | 1,214 | 1,215 |
| Capability matrix | 64 | 65 | 65 | 65 |
| Critical warnings | 171 | 171 | 171 | 171 |
| Open evidence | 102 | 103 | 106 | 106 |
| Stage contract including predecessor pointers | 91 | 60 | 66 | 36 |
| Optional rules, knowledge, skill resources, indexed source, gap, impact and full handoffs at minimum | 0 | 0 | 0 | 0 |

Each row is the marginal difference when that layer is removed from the same rendered packet. Rounding and shared section boundaries make the contributions non-additive. Phase 6 measured the entire stage envelope separately. Phase 6.1 records the output contract, acceptance criteria and validated handoff summary sizes separately and includes their actual rendered content in the total. The previously blocked design and review now each include 307 marginal units of knowledge in their emitted packages.

## Published purchase workflow

The probe loads the published purchase task and configuration-only plan and applies 8,000 units for comparison. The original acceptance run used 24,000 units. The probe uses the published prerequisite hashes with stable example handles and reads the current, clean, pinned Community source index at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. Each active agent package was measured separately. Reaching a downstream package in this probe does not authorize skipping an earlier overflow or approval gate. [Purchase task](../examples/phase-6-purchase-workflow/task.json)

| Stage | Phase 6 at 8,000 | Phase 6.1 at 8,000 | Phase 6.1 minimum or status |
| --- | ---: | ---: | --- |
| Analyze | Overflow (8,085) | 7,998 | 7,158 |
| Discover | Local | Local | Source discovery |
| Gap | Local | Local | Gap analysis |
| Impact | Local | Local | Impact analysis |
| Accounting impact | Skipped | Skipped | Excluded from this configuration-only plan |
| Design | Overflow (9,463) | Overflow (8,338) | 8,338 |
| Design approval | Human gate | Human gate | Approval scoped to the produced design |
| Implementation | Skipped | Skipped | Excluded from this configuration-only plan |
| Frontend implementation | Skipped | Skipped | Excluded from this configuration-only plan |
| Review | Skipped | Skipped | Excluded from this configuration-only plan |
| QA plan | Overflow (8,574) | 7,780 | 7,656 |
| Release readiness | Overflow (8,488) | 7,949 | 7,556 |
| Final report | Local | Local | Report generation |

The purchase design requires the role instructions, three skill bodies, 14 mandatory rules, capabilities, warnings, open evidence and the stage contract. Its largest marginal inputs are rules at 5,127 units, skills at 1,483, role instructions at 622 and the stage contract at 169, including the 105-unit acceptance criteria. At this minimum every optional rule, knowledge item, skill resource and indexed finding stays excluded. Suppressing the remaining required content would misstate the stage contract. The published case supplies predecessor pointers. It does not supply Phase 5 agent handoff payloads to this probe, so full handoff summary size is zero here. A separate offline engine benchmark measured handoff generation and validation.

QA and release each retain five indexed method findings and both impact and inheritance summaries under budget. Their emitted marginal contributions are 156 units for references, 42 for impact and 37 for inheritance. Release also fits 275 units of optional rules. Analyze fits 846 units of knowledge. The task declares no indexed gap record to insert into these agent packets. Its separate gap stage still has its own operation and output. The machine report identifies every admitted source item and records the marginal size of agent instructions, rules, knowledge, skills and resources, evidence, handoffs, contracts and capabilities for each measured stage. [Machine-readable measurements](../evaluations/phase-6-1-context.json)

## Rendering and evidence handling

`minimal` workflow contexts render the complete normative sections of mandatory rules, including applicability, requirement, exceptions, verification procedure, related rules, source references and version applicability. The renderer can omit sections explicitly named as rationale or examples and lists those section names next to the rule's canonical path. It keeps a whole explanatory section when it detects a rule citation, URL or imperative marker. It keeps the full document for unrecognized layouts. All canonical mandatory rule IDs and content digests match before and after for the ten active stages. `balanced`, `comprehensive`, direct context requests and canonical JSON keep the full rule text.

The UTF-8 estimator counts the actual workflow Markdown including the compact stage contract and one trailing newline. That contract carries output requirements, criterion records, approval requirements, predecessor artifact IDs and hashes, and validated handoff summaries when supplied. Exact repeated criteria merge, including portable evidence attached to those criteria. Conflicting records fail context preparation. Budget estimates remain available as machine metadata. Per-layer estimate labels do not appear in a workflow brief. Applicable mandatory rules, required skill bodies, open evidence and the verified handoff fields are all present in the indispensable packet. Ranked evidence and optional resources continue to expand only if they fit. The rendered exclusion report identifies out-of-budget material. Genuine overflow returns a typed status and the required minimum, with no partial execution context.

## Timings, memory and storage

CPython 3.14.8 on Apple M5 arm64 macOS. Each elapsed figure is the median of three samples per stage or operation, with one separate `tracemalloc` sample for peak Python bytes. Measurements use a local temporary workspace. The source-backed probe reads the existing index, without rescanning it or modifying the checkout. Instrumentation captures the rendered packet for decomposition and adds some allocation overhead. These small samples report observed results.

| Context build | Phase 6 median ms | Phase 6.1 median ms | Phase 6 peak bytes | Phase 6.1 peak bytes |
| --- | ---: | ---: | ---: | ---: |
| Computed analyze | 50.947 | 54.280 | 2,578,820 | 2,579,613 |
| Computed design | 50.575 | 56.729 | 2,578,798 | 2,579,219 |
| Computed implementation | 49.807 | 56.727 | 2,576,878 | 2,577,965 |
| Computed review | 52.834 | 55.537 | 2,577,359 | 2,577,504 |
| Computed QA plan | 50.322 | 54.693 | 2,577,008 | 2,578,102 |
| Computed release readiness | 50.769 | 57.022 | 2,576,009 | 2,579,858 |
| Purchase analyze | 51.379 | 56.513 | 2,577,475 | 2,577,565 |
| Purchase design with index | 3,515.285 | 3,337.883 | 226,185,246 | 226,184,070 |
| Purchase QA plan with index | 3,367.734 | 3,518.346 | 226,161,583 | 226,163,402 |
| Purchase release readiness with index | 3,349.170 | 3,418.302 | 226,184,945 | 226,183,597 |

The six computed contexts all fit after compaction and each took about 3 to 7 ms longer in these samples. The measured purchase stages that load indexed findings still take about 3.3 to 3.5 seconds and peak around 226 MB of traced Python allocations. This phase improved fit. These measurements leave source retrieval resource use as a distinct performance limit.

| Offline engine operation | Phase 6 median ms | Phase 6.1 median ms |
| --- | ---: | ---: |
| Workflow initialization with plan and SQLite | 2.147 | 2.265 |
| Planning | 0.565 | 0.572 |
| Stage transition and audit commit | 0.470 | 0.588 |
| Approval binding validation | 0.354 | 0.336 |
| Human approval commit in the fixture | 2.230 | 2.478 |
| Resume after approval | 43.890 | 43.979 |
| Handoff generation | 0.055 | 0.053 |
| Handoff validation | 0.041 | 0.041 |
| Audit read and export | 0.486 | 0.478 |

The same offline state-machine fixture recorded 13 artifacts, 5,321 JSON payload bytes and 112 audit events in each run. SQLite stayed at 114,688 bytes before resume and 163,840 after resume. The exported audit JSON was 37,943 bytes. Resume used 706,846 and 707,166 peak traced Python bytes respectively. The benchmark executed the individual fixture operations and records the resumed completion path. It has no native invocation duration, hosted token count, cost or hosted end-to-end duration. The stage unit estimate is `ceil(UTF-8 bytes / 4)`.

Run the detailed context probe with `python3 scripts/measure_workflow_context.py`. For the measured source-backed purchase case add `--project <authorized-project> --source-config <local-config>` for a current index with the exact pinned revision. Repeat the offline workflow benchmark with `python3 scripts/benchmark_workflows.py --samples 3 --memory-samples 1`. [Context probe](../scripts/measure_workflow_context.py) · [Phase 6 performance](../evaluations/phase-6-performance.md)
