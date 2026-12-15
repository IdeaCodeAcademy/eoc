# Phase 5 offline performance

Measured on 14 December 2026 on an Apple M5 arm64 Mac with 16 GiB of memory,
macOS 27.2.1, and Python 3.14.8. The fixed task was “Add a computed monetary
field to purchase.order” on Odoo 20.0 Community. It uses the backend role's
minimal context profile and the public EOC catalog. The handoff is a synthetic
fixture. No source index, Odoo runtime, native agent invocation, network
request, or model call was used in this benchmark.

```sh
python3 scripts/benchmark_agents.py --samples 40 --memory-samples 5
```

The script reports 40 in-process wall-clock samples per operation and
nearest-rank p95. The five memory samples per operation run separately with
`tracemalloc` and garbage collection before each sample. Memory is traced
Python allocations. Operating-system RSS, SQLite native allocations, and
filesystem caches are outside that measurement. Percentile timing has no
tracing instrumentation. The [raw results](phase-5-benchmark.json) include
measured peak ranges, completed-operation allocation locations, and hardware
details.

## Latency and Python allocation peaks

| Operation | Median ms | p95 ms | Median peak bytes |
|---|---:|---:|---:|
| Initialize agent and skill metadata | 6.968 | 7.251 | 1,515,845 |
| Route against initialized metadata | 0.438 | 0.514 | 17,314 |
| Generate the six-stage team plan | 0.010 | 0.013 | 8,966 |
| Generate a proposed handoff | 0.034 | 0.041 | 14,120 |
| Validate handoff shape and scope | 0.026 | 0.029 | 11,376 |
| Read the selected procedures | 0.177 | 0.192 | 270,969 |
| Read every agent, skill, and resource | 4.021 | 4.303 | 423,794 |
| Build the selected agent context | 52.336 | 55.850 | 2,664,273 |
| Build an equivalent packet with the full library overlay | 56.719 | 57.580 | 2,663,620 |

The direct read timings use the same file loaders for both procedure sets.
The full packet control generates the selected packet and then substitutes
all procedures using a common comparison wrapper. Its timing includes
generating the selected packet. This models the additional full library load
and serialization, while the direct read timings isolate the procedure loads.

## Progressive loading and budget

| Comparison | Full library | Selected |
|---|---:|---:|
| Agent instruction bodies | 18 | 1 |
| Skill instruction bodies | 48 | 2 |
| Supporting resource bodies | 3 | 0 |
| Procedure body estimated units | 33,782 | 1,566 |
| Comparable packet estimated units | 42,533 | 9,114 |

Procedure body volume fell 95.36% in measured units. Comparable packet volume
fell 78.57%. Comparable packets share the same selected rules, knowledge,
planning metadata, and compact JSON wrapper. Only procedure bodies differ.
The exhaustive overlay has no budget gate. Estimates use the ceiling of
UTF-8 bytes divided by four. Provider token use and cost were unmeasured.

The normal Markdown packet emitted 8,015 units at a 16,000-unit comparison
budget and 7,515 units at the 8,000-unit example budget. A request with
35 units returned `OVERFLOW` and reported a 7,214-unit requirement for the
essential packet. The reported 677 units are the overflow diagnostic.

## Memory investigation

The [Phase 4 benchmark](phase-4-benchmark.json) reported a 2,266,468-byte
traced peak for progressive context and 1,411,976 bytes for its exhaustive
control. Its exhaustive path reused a skill catalog initialized outside the
traced call. Its progressive path opened the registry inside context
construction. The two paths also serialized different wrappers.

The Phase 4 controls below repeat the fixed 8,000-unit task through the
existing skill-only code path. They change one aspect at a time. The script
checks that catalog reuse and full layer-estimate recalculation produce
identical packets for the measured task. The Phase 5 duplicate-catalog
control also produces an identical packet.

| Controlled run | Median ms | p95 ms | Median peak bytes |
|---|---:|---:|---:|
| Phase 4 path with skill context disabled | 34.818 | 35.693 | 1,371,629 |
| Phase 4 path with skill context enabled | 37.384 | 38.033 | 2,336,517 |
| Phase 4 enabled, reuse already-loaded skill metadata | 33.432 | 34.808 | 1,531,013 |
| Phase 4 enabled, force all layer costs to be recomputed | 38.512 | 39.828 | 2,337,315 |
| Phase 5 agent context, reuse agent-loaded skill catalog | 52.336 | 55.850 | 2,664,273 |
| Phase 5 agent context, force a second skill metadata load | 55.888 | 60.243 | 3,172,909 |

Moving the Phase 4 skill metadata load outside the measured operation lowered
the median in-call peak by 805,504 bytes. The catalog still occupies memory
in its owner. Allocation snapshots attribute retained bytes to selector
metadata assembly, JSON decoding, and regular expression caches. The reload
control isolates the in-call cost of reparsing metadata more directly than
the aggregate Phase 4 comparison.

Recomputing all layer sizes increased the observed median latency by 1.128 ms.
The measured peak ranges overlap, so this experiment leaves peak savings
from incremental layer estimates unconfirmed. Reusing the agent's existing
skill catalog avoided 508,636 median peak bytes in the Phase 5 control.

The selected whole-context and full-overlay peak ranges overlap. Progressive
loading reduced procedure volume and direct file load cost for this task.
Shared context construction still dominates the observed memory peak.
These are local benchmark results for one catalog and task.
