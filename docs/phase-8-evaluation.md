# Phase 8 offline evaluation

The [evaluator](../scripts/evaluate_phase_8.py) ran 26 distinct unittest methods. The [recorded results](../evaluations/phase-8-results.json) identify each method and its outcome. Run the evaluator from the repository root with Python 3.11 or later.

```sh
python3 -B scripts/evaluate_phase_8.py
```

The command prints JSON. Exit 0 requires every scenario to pass and each labeled probe to match its expected result. Exit 1 indicates a failure. Exit 3 indicates incomplete coverage. A skipped, missing or unconfirmed assertion cannot earn a pass. Each scenario counts once regardless of how many subcases it checks. The same assertions are part of the automated test suite.

## Scenario coverage

| Area | Cases | Passed / required |
| --- | --- | --- |
| All acceptance scenarios | A–Z | 26/26 |
| Lesson, decision, error, solution and Myanmar alias retrieval | A, B, C, D, L | 5/5 |
| Duplicate prevention | I | 1/1 |
| Stale evidence detection | F | 1/1 |
| Conflict detection | G | 1/1 |
| Project and organization access isolation | H, W | 2/2 |
| Prevention of unauthorized promotion | J, W, Z | 3/3 |
| Mandatory context and budget preservation | M | 1/1 |

These groups overlap. The remaining named cases in the machine report check target compatibility, sensitive input handling, irrelevant memory, revalidation, supersession and archival, deletion, export, import, checkpoint restoration, interrupted writes, invalid references, workflow approvals and verified QA evidence. Case M exercises Markdown, text and JSON. Case Y uses real local ledgers with synthetic runtime results. No Odoo process or AI agent is required.

## Separate retrieval measurements

The test uses [six incident inputs](../examples/phase-8-incidents/README.md) in a disposable project with fixture-only review decisions. After setup and six untimed positive checks, the evaluator alternates one related query and one unrelated query per incident using the same agent for each pair. Search runs with a limit of one on the recorded Community pin. Each related query has one expected first result. An unrelated query should have none. The report retains the query, role, expected label and observed label.

| Measure | Observation |
| --- | --- |
| Relevant first match | 6/6 related queries |
| Irrelevant inclusion | 0/6 unrelated queries returned any result |
| Median search latency | 4.207 ms over 12 calls |
| p95 search latency | 9.6697 ms over 12 calls |

Timing uses the monotonic performance counter around each warmed search, including scope and evidence checks. The median uses the middle pair. The nearest-rank 95th percentile is the maximum for this sample size. These are small local regression probes with vocabulary overlap. They cannot establish performance on general tasks, improvements to AI accuracy or behavior at larger scale. The [design workflow and separate native assessment](phase-8-demonstration.md) have distinct evidence and scope.
