# Phase 8 performance and purchase context

The [offline measurements](../evaluations/phase-8-performance.json) used an Apple M5 with 16 GiB RAM, Python 3.14.8 and SQLite 3.53.4. Both backends returned the same ranked titles for the test query at each population. At 10,000 records the median context build took about 6 ms longer with retrieval. The small sample and local cache effects do not establish a general speed advantage for either backend.

## Indexed retrieval

Elapsed times are milliseconds unless stated otherwise. The search cells show median / p95 across 100 runs per backend and size. The exact search uses a unique token. The topic search uses `purchase approval`, matching 1% of the corpus and returning at most ten results. The CLI and agent context apply the [same scorer](phase-8-retrieval.md).

| Active records | Backend | Initialize | Inserts/s | Exact search | Topic search | Rebuild | Lexical index MiB | Database MiB |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | fts5 | 5.205 | 3964.23 | 0.354 / 0.435 | 0.358 / 0.420 | 8.87 | 0.46 | 1.76 |
| 100 | fallback | 0.712 | 4336.5 | 0.311 / 0.428 | 0.304 / 0.399 | 6.923 | 0.34 | 1.64 |
| 1,000 | fts5 | 0.713 | 4359.02 | 0.804 / 1.147 | 1.246 / 1.474 | 92.411 | 4.32 | 16.81 |
| 1,000 | fallback | 0.699 | 4626.94 | 0.724 / 0.801 | 1.124 / 1.159 | 90.591 | 3.35 | 15.85 |
| 10,000 | fts5 | 0.742 | 3482.85 | 7.706 / 9.180 | 12.506 / 13.122 | 1380.156 | 42.79 | 167.50 |
| 10,000 | fallback | 0.687 | 3632.47 | 5.884 / 6.186 | 10.555 / 11.013 | 1231.078 | 33.36 | 158.10 |

## Scope, conflicts and context

All times below are medians in milliseconds. The last two columns are separately traced peak Python allocations in MiB during a topic search and a context build with memory. The Phase 7 baseline runs the same context request with memory disabled. Each context uses the backend developer role, loaded skills, Odoo 20.0 Community and a 24,000-unit ceiling.

| Active records | Backend | Scope allowed / denied | Duplicate | Conflict | Startup delta | Context off / on | Search peak | Context peak |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | fts5 | 0.287 / 0.165 | 0.389 | 0.193 | 39.057 | 59.878 / 62.633 | 0.40 | 2.54 |
| 100 | fallback | 0.246 / 0.141 | 0.350 | 0.176 | 35.916 | 57.368 / 52.948 | 0.40 | 2.54 |
| 1,000 | fts5 | 0.703 / 0.168 | 0.344 | 0.183 | 32.996 | 57.325 / 53.841 | 0.40 | 2.54 |
| 1,000 | fallback | 0.613 / 0.141 | 0.348 | 0.175 | 33.516 | 52.026 / 53.385 | 0.40 | 2.56 |
| 10,000 | fts5 | 4.476 / 0.223 | 0.352 | 0.183 | 34.555 | 51.809 / 58.103 | 0.86 | 2.89 |
| 10,000 | fallback | 4.307 / 0.210 | 0.339 | 0.178 | 34.597 | 51.540 / 57.427 | 0.86 | 2.89 |

The baseline rendered 8,219 units. With memory, the same request used 8,395, 8,711 and 8,712 units respectively at 100, 1,000 and 10,000 records. These measurements include canonical context construction. The [JSON results](../evaluations/phase-8-performance.json) also retain p95 values, authorized and denied counts, insertion and activation times and per-operation allocation estimates.

## Method

Run the [benchmark script](../scripts/benchmark_phase_8.py) from the repository root. It writes JSON to standard output. It creates disposable project roots with no existing memories, credentials or external services.

```sh
python3 -B scripts/benchmark_phase_8.py
```

Each corpus has 80% project and 20% task records. A single public catalog reference supplies a stable file fingerprint for synthetic records. Every fixture is inserted and passes through review, approval and activation using an isolated fixture reviewer. Only this setup loop shares a transaction across lifecycle calls. Measurements use ordinary store operations.

- Each setup, batch insertion and rebuild runs once. Throughput excludes data generation and lifecycle setup. SQLite `dbstat` supplies allocated bytes for the token index, its owner index and any FTS5 shadow tables. The FTS5 database retains the token index for fallback.
- Each scope and conflict lookup runs 100 times. The task query targets 1% of the corpus and returns zero records to an unscoped reader. The conflict probe adds one extra pending candidate with a different resolution after the other measurements. It checks the indexed relation against the previous record.
- Each exact duplicate insertion, context build and fresh interpreter startup runs seven times. Startup delta subtracts the median empty interpreter time from the median time to launch Python, import the store and load local statistics. The duplicate probe checks that the total count remains constant.
- p95 uses nearest rank. One additional traced run per measured operation uses `tracemalloc` outside timed samples. It excludes native SQLite allocations and process RSS. OS disk caches remain enabled. Generated record sizes, term frequencies, authority boundaries and shared evidence affect cost. Broad matches and many distinct source files may cost more.

## Phase 6.1 purchase design

The [purchase replay](../evaluations/phase-8-purchase-context.json) built a fresh static index of 11 modules from the authorized sparse Community checkout at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. It used the recorded criteria and predecessor references with the minimal design stage of `feature-development`. A synthetic purchase lesson exercised the review lifecycle in an isolated temporary project.

| Context budget | Recall | Outcome | Total units | Memory units | Remaining |
| ---: | --- | --- | ---: | ---: | ---: |
| 7,983 | Enabled | CONTEXT_OVERFLOW | 7,984 required | 0 | Insufficient |
| 7,984 | Enabled | OK, omitted lesson | 7,984 | 0 | 0 |
| 8,000 | Disabled | OK | 7,984 | 0 | 16 |
| 8,000 | Enabled | OK, omitted lesson | 7,984 | 0 | 16 |
| 16,000 | Enabled | OK, one lesson | 10,438 | 181 | 5,562 |

At 8,000 units the rendered packet hash matched the disabled baseline exactly. The separate workflow report recorded the excluded lesson. With more room, existing optional source and knowledge layers also expand. Only 181 additional units at 16,000 came from memory. Each row is one offline build. The replay did not invoke an agent or run Odoo.

To reproduce, point the [replay script](../scripts/measure_memory_context.py) at an authorized, clean checkout with the same pin and sparse module set. Index size and packet measurements may differ with another source inventory.

```sh
python3 -B scripts/measure_memory_context.py --community "$COMMUNITY"
```

## Independent Phase 7 comparison

The accepted Phase 7 archive with SHA-256 `45d1b7947b7ed559b576081ed8e0210c41a6906a9f7a2484a106c3cccba63e37` was also extracted separately. Its unmodified `build_context` ran the same backend request for `purchase approval` with skills, Odoo 20.0 Community and a 24,000-unit limit. Seven builds and one separate traced sample on Python 3.14.8 produced 8,219 units, a median of 51.571 ms, p95 of 77.643 ms and peak Python allocation of 2,663,505 bytes. The Phase 8 no-recall control above reproduced the same unit count. The two baseline timings were taken in separate processes.
