# Phase 6 local workflow performance

Measured on 14 December 2026 on an Apple M5 arm64 Mac with 16 GiB of memory,
macOS 27.2.1, and Python 3.14.8. The fixture used the feature-development
workflow and the task “Add a computed monetary field to purchase.order” on
Odoo 20.0 Community. Resumption used an isolated `DRY_RUN` fixture. Context
measurements used the manual adapter, a minimal profile, and an 8,000-unit
budget. The benchmark did not use a source index, execute Odoo, or invoke
a hosted model or native agent.

```sh
python3 scripts/benchmark_workflows.py --samples 24 --memory-samples 3
```

The [raw measurements](phase-6-benchmark.json) record 24 in-process latency
samples per operation and nearest-rank p95. State setup is outside timed
operations except where initialization is the operation. Memory measurements
run separately after fixture setup and garbage collection. The reported
peaks cover traced Python allocations. Process RSS, SQLite native memory and
filesystem cache are unmeasured.

## Workflow operations

| Operation | Median ms | p95 ms | Median Python peak bytes |
|---|---:|---:|---:|
| Load workflow, command and agent catalogs | 7.806 | 8.774 | 1,515,372 |
| Plan one feature workflow | 0.457 | 0.521 | 23,272 |
| Initialize the workflow with planning and SQLite writes | 1.856 | 2.127 | 68,933 |
| Initialize SQLite and persist a minimal run | 0.545 | 0.590 | 14,866 |
| Read a persisted run snapshot | 0.072 | 0.089 | 9,439 |
| Commit a stage transition and audit records | 0.440 | 0.515 | 14,732 |
| Commit an explicit fixture approval | 2.088 | 2.173 | 107,423 |
| Read and validate the approval binding | 0.315 | 0.357 | 102,349 |
| Generate a Phase 5 handoff record | 0.044 | 0.053 | 13,896 |
| Validate the handoff and reported project scope | 0.036 | 0.038 | 11,152 |
| Resume the approved synthetic run to completion | 40.207 | 40.972 | 707,008 |
| Read and render the audit as JSON | 0.442 | 0.488 | 253,881 |
| Generate the final workflow report | 0.308 | 0.347 | 132,333 |

Catalog load is timed separately. The workflow initialization row uses an
already initialized catalog. The measured resume begins after the explicit
local approval decision is committed and uses the synthetic adapter. Its
result demonstrates local scheduling and persistence. The handoff benchmark
checks the portable schema and supplied project and target fields.

## Stage context and budget

| Stage | Result at 8,000 units | Estimated units | Median ms | p95 ms | Median Python peak bytes |
|---|---|---:|---:|---:|---:|
| Analyze | Manual package ready | 7,909 | 50.059 | 53.797 | 2,667,449 |
| Design | Context overflow | 8,803 required | 50.741 | 52.976 | 2,668,665 |
| Implementation | Manual package ready | 7,547 | 50.334 | 53.106 | 2,668,682 |
| Review | Context overflow | 8,490 required | 50.978 | 51.651 | 2,667,315 |
| QA plan | Manual package ready | 7,908 | 50.925 | 53.025 | 2,667,442 |
| Release readiness | Manual package ready | 7,846 | 51.153 | 51.865 | 2,667,854 |

The context estimate is the ceiling of UTF-8 bytes divided by four and
includes the stage metadata envelope. These are estimated units rather than
provider token counts. A returned manual package still requires an operator to
supply a stage result. Overflow emits an error with the required budget.

The [Phase 5 acceptance report](../docs/phase-5-acceptance.md) records
7,777 units for the backend context with pinned Community source. On the local
source-free fixture used here, the same task uses 7,515 units in the existing
Phase 5 context format and 7,547 in the Phase 6 implementation package. The
32-unit difference is the required stage envelope in this fixture. The
published 7,777-unit result uses a different evidence set and does not measure
a Phase 6 reduction.

The QA-plan stage envelope is 60 units with one predecessor reference. Adding
that synthetic artifact's contents would make the same envelope 2,377 units.
The release-readiness envelope is 63 units with its reference and would be
2,413 units with the contents added. These controls preserve the same evidence
pointer and show the avoided bulk context for the measured fixtures. The
benchmark checks that the complete synthetic predecessor payload is kept out of
the generated context.

## Artifact and audit storage

The representative completed synthetic workflow stored 13 artifact records
with 5,321 bytes of serialized content. It stored 112 ordered audit events,
rendering to 37,943 bytes of compact JSON. The SQLite file was 114,688 bytes
before the approved resume and 163,840 bytes after completion. File size
includes the schema, indexes, SQLite page allocation, and stored state and
audit records. These sizes describe the synthetic fixture.
