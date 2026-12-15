# Phase 11B local performance

The [timing record](../evaluations/phase-11b-performance.json) covers a
directional Community 16.0 to 20.0 sample on an Apple M5 with 16 GiB RAM,
macOS 27.2.1 arm64 and CPython 3.14.8. The process ran locally with networking
denied. These measurements apply to the sampled files on this machine.
Full checkouts, Enterprise and runtime migration were outside this probe.

## Coverage

The [reviewed sample inventory](../versions/migration-samples.json) pins 42
files per endpoint. The probe copies only the listed files after matching
their SHA-256 hashes. The temporary project's relative paths preserve module
and release detection. It checks the resulting snapshots against the version
registry and discards all copies and private state on exit.

| Series | Community revision | Source bytes | Indexed declarations |
| --- | --- | ---: | ---: |
| 16.0 | `02572729553986a67a54c6e2f2da1afaf45347c7` | 1,593,403 | 3,576 |
| 20.0 | `3cd2912ec1fd23193316157c1fa0001226b5cda0` | 2,148,022 | 4,126 |

The seven assessment roots are `purchase`, `sale`, `stock`, `account`,
`mrp`, `hr` and `project`. The samples also cover `hr_holidays` and `web`.
Coverage is partial. The full comparison includes unchanged rows and scoped
compatibility facts. Each filter runs after that comparison to preserve
cross-module caller and rename evidence. The exact model, field and method
queries each returned one row.

## Measurements

Times are elapsed milliseconds. The first invocation of each operation uses
the same Python process. The median uses three further invocations. The
first capture starts with an empty index. Refreshes reuse existing indexes.
Cached reads also verify project identities and current source fingerprints.
Import time, source copying, garbage collection between samples, saving
rendered output and browser rendering are outside these intervals.

| Operation | First (ms) | Warm median (ms) |
| --- | ---: | ---: |
| Capture both snapshots | 1360.96 | 721.35 |
| Read and verify cached pair | 88.46 | 90.91 |
| Purchase module (416 rows) | 58.14 | 54.50 |
| Purchase order model | 54.45 | 54.62 |
| Total amount field | 54.79 | 54.57 |
| Order confirmation method | 54.67 | 54.57 |
| Full selected comparison (5,251 rows) | 52.00 | 54.34 |
| Dependency analysis | 0.42 | 0.39 |
| Full assessment from snapshots | 108.85 | 90.11 |
| Risk register | 1.87 | 1.72 |
| Work packages | 0.12 | 0.11 |
| Technical HTML | 1742.80 | 1736.81 |
| Management HTML | 21.22 | 21.20 |

Operations overlap. The full assessment includes comparison, review leads,
graph analysis, risk, estimation and planning. Individual graph, risk and
plan measurements reuse prerequisites already computed. HTML generation
includes report redaction. The technical report was
9,534,192 bytes and management report 128,566 bytes.

- Private SQLite index files totalled 10,190,848 bytes.
- Private immutable snapshots and JSON pointers totalled 9,936,620 bytes.
- The separate `tracemalloc` probe peaked at 106,190,462 bytes while
  capturing a fresh pair, analyzing it and rendering technical HTML.
  This measures Python allocations. Process RSS and native SQLite memory
  are outside that measurement.

## Reproduction

Use a parent directory containing `16.0/` and `20.0/` with the reviewed
Community file paths. Supply those trees locally. The benchmark never
downloads source.

```sh
python3 -I -B scripts/benchmark_phase_11b.py --sources "$SOURCES" --repeat 3
```

The recorded timing run used a source checkout. To inspect a matching
wheel, add `--wheel "$WHEEL"`. This optional check reports the compressed
artifact and uncompressed `eoc/` payload. Installed package size is measured
separately during clean final distribution verification. It depends on the
actual packaged resources and interpreter environment.
