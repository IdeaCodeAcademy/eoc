# Phase 4 deterministic skill evaluation

The workload is [scenarios A–O](phase-4-scenarios.json). It describes the input,
expected primary, admissible supporting skills, scope and evidence constraints
before invoking a selector. `python3 scripts/evaluate_skills.py` reports the
actual primary, optional recommendations, required order, rule or knowledge
checks, context results and relevant limitations.

The metrics count scenario matches rather than making claims about natural
language understanding. Candidate suggestions and executable behavior are
separate outcomes. No hosted model evaluation was run.

## Local results

| Measure | Observed | Denominator |
| --- | ---: | --- |
| Scenario requirements met | 15/15 | All A–O scenarios |
| Primary result matched | 14/14 | All valid selection scenarios, including unresolved K |
| Required skills covered | 13/13 | Explicitly expected skill occurrences |
| Irrelevant skill selected | 0/14 | Valid selection scenarios; required order and supporting procedures |
| Dependency resolution | 15/15 | Ordered prerequisites and rejection of missing dependency N |
| Budget behavior | 5/5 | Four usable contexts and one required overflow |
| Mandatory rule preservation | 5/5 | Human authorization retained in usable context and no partial procedure in overflow |

| Scenario | Observed |
| --- | --- |
| A | Computed fields, 6,309 estimated units without local source; linked field evidence and mandatory compute constraints included |
| B | Functional analysis via required source discovery; amount approval knowledge included |
| C | View inheritance |
| D | Standard-first investigation |
| E | Multi-company |
| F | Traceback analysis |
| G | Performance analysis with computed fields as support |
| H | Source discovery, with authorized Enterprise evidence still required |
| I | Version migration via source discovery |
| J | Technical documentation only |
| K | No primary; focused clarification |
| L | `OVERFLOW`; critical warnings and required budget reported; procedures and rules withheld |
| M | Computed fields by curated Myanmar phrase |
| N | Synthetic missing required dependency rejected |
| O | `STALE` fixture reported; no stale source declarations promoted |

See the [machine-readable results](phase-4-results.json). Metrics measure
the fixed offline fixtures. They cover selector decisions, rule and evidence
links, and packet behavior. They do not evaluate behavior from an actual Odoo
database, arbitrary natural-language requests, or a hosted AI model.

## Performance on an Apple Silicon laptop

Run `python3 scripts/benchmark_skills.py --samples 40`. The recorded run used
macOS 27.2.1, 16 GiB RAM and CPython 3.14.8. Each latency row reports 40
measurements from a single process. p95 uses nearest rank. Memory is peak
Python allocation in a separate traced call, excluding native and process RSS.

| Measurement | Exhaustive | Progressive |
| --- | ---: | ---: |
| Level 2 bodies loaded | 48 | 1 |
| Level 3 resources loaded | 3 | 0 |
| Body text estimated units | 22,273 | 641 |
| Whole packet estimated units | 31,455 | 6,309 |
| Materialize skill content median / p95 | 2.800 / 2.905 ms | 0.060 / 0.062 ms |
| Generate whole context median / p95 | 35.144 / 35.618 ms | 35.148 / 35.728 ms |
| Peak traced Python allocation | 1,411,976 bytes | 2,266,468 bytes |

The shared catalog initializes in 3.610 / 3.761 ms median / p95. Materializing
the Level 1 records from that catalog takes 0.008 / 0.008 ms. Dynamic selection
takes 0.932 / 1.035 ms. Dependency resolution takes 0.005 / 0.006 ms for the
selected primary and its applicable dependencies on this request.

The same computed-field request was used for both modes. Exhaustive mode
adds all reviewed bodies and resources to the Phase 3 packet and deliberately
omits a final budget gate. Progressive mode admits the required procedure
and budgeted evidence. Body comparison uses identical plain text joining.
Body text fell by 97.12% and the measured whole-packet size fell by 79.94%.
The full build took similar time and progressive mode allocated more traced
Python memory. These values are UTF-8 estimates for this fixture and machine.
[Raw measurements](phase-4-benchmark.json)
