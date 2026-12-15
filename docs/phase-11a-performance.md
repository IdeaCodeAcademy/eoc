# Phase 11A performance

## Measurement

An Apple M5 with 16 GiB RAM running macOS 27.2.1 arm64 and CPython 3.14.8 ran the [benchmark](../scripts/benchmark_phase_11a.py) against an accepted Phase 10 wheel and the Phase 11A distribution wheel on 2026-12-15. The [raw measurements](../evaluations/phase-11a-performance.json) identify the exact two inputs by SHA-256. The timed Phase 11A wheel matches the local distribution SHA-256.

Each wheel was installed with pip in a fresh private virtual environment, with network denied, no package index, no dependency installation and bytecode compilation disabled. Every run used five temporary Community projects, one per configured series from 20.0 through 16.0. Each had a synthetic two-file register addon, a current local source index and an initialized empty memory store. No Odoo runtime, real developer project, hosted model or remote connector was involved.

The shared requirement was “Create a company-specific asset register with access control and lifecycle validation.” Shared selections used 20.0 Community. The skill benchmark let the selector decide. Phase 10 requested clarification while Phase 11A selected `odoo-module-architecture`. To measure two successfully built contexts, both context commands requested `odoo-access-rights` explicitly with source, skills and memory enabled. Their estimates were 7,464 and 7,464 units out of 8,000 respectively. The stores had no approved memories to recall.

## Elapsed milliseconds

Each cold measurement covers the first invocation in a new isolated worker, including EOC imports, excluding interpreter start, environment creation and fixture preparation. Each warm value is the median of 5 consecutive additional invocations in that worker. CLI cases include parsing, dispatch and JSON output decoding. API cases call `detect` and `explain` directly. Each switch measurement visits five prebuilt project indexes, including the checks that each is current. It excludes index construction. File system caches were left in place. Phase 10 lacked the dedicated version and fact interfaces.

| Operation | Phase 10 cold | Phase 10 warm | Phase 11A cold | Phase 11A warm |
| --- | ---: | ---: | ---: | ---: |
| Existing source detector CLI | 145.4777 | 8.0578 | 155.7680 | 8.8396 |
| Rule selection CLI | 152.8786 | 16.0865 | 165.3778 | 17.7514 |
| Knowledge search CLI | 176.9072 | 34.9724 | 184.3126 | 37.3390 |
| Skill selection CLI | 155.5645 | 13.7220 | 170.3427 | 15.0602 |
| Context generation CLI | 226.8898 | 83.6364 | 242.8840 | 90.8889 |
| Five-project index status loop | 186.6618 | 44.7205 | 198.2960 | 49.6050 |
| Version detection CLI | NOT RUN | NOT RUN | 158.7115 | 9.2292 |
| Fact lookup CLI | NOT RUN | NOT RUN | 150.3249 | 8.0041 |
| Version detection API | NOT RUN | NOT RUN | 30.6500 | 1.0944 |
| Fact lookup API | NOT RUN | NOT RUN | 7.1845 | 0.0371 |

## Package and multi-project memory

| Measurement in bytes | Phase 10 | Phase 11A | Change |
| --- | ---: | ---: | ---: |
| Compressed wheel | 806,387 | 869,742 | +63,355 |
| Installed EOC package tree | 2,510,580 | 2,879,793 | +369,213 |
| Peak traced Python memory | 27,604,973 | 29,806,351 | +2,201,378 |
| Traced Python memory at end | 20,957,644 | 23,021,069 | +2,063,425 |

The package tree sums files within `site-packages/eoc`, excluding the Python environment, console launcher and distribution metadata. The heap worker starts `tracemalloc` before importing EOC, then performs 5 rounds of index checks and memory statistics across all five projects. This is a separate process from the timing cases. Native allocations and SQLite disk space are excluded.

These are descriptive single-host samples. Startup variation, CPU load and differing selection results limit comparisons. The data do not demonstrate general performance gains or predict latency on large repositories.

## Reproduction

Prepare trusted local wheel paths in `BASELINE_WHEEL` and `CANDIDATE_WHEEL`. For the observed macOS run the shell used the following network-denial wrapper.

```sh
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  python3 -I -B scripts/benchmark_phase_11a.py \
  --baseline-wheel "$BASELINE_WHEEL" --wheel "$CANDIDATE_WHEEL" --repeat 5
```

On other POSIX systems, apply equivalent network isolation outside Python. Use only reviewed wheels. The benchmark executes the supplied CLI code in local subprocesses.
