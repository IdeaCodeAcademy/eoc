# Reading the cold pilot telemetry

The [operator analysis](../benchmarks/nativepilot/analysis.py) compares Standard
Codex (A) and Codex with EOC (B) on the ten validation tasks fixed by the
[preflight schedule](../benchmarks/preflight/controller.py). It accepts one
list of controller rows from a single study. Each task has one cold execution
per condition. The caller is responsible for authenticating the receipts
and checking the model, environment and budget controls.

## Reading a report

- `completion` counts both completed, only A, only B and neither. A task with
  no submitted row still occupies its original place in the schedule as
  `NOT_RUN`. The report is `COMPLETE` only for ten completed pairs. It is
  `NOT_RUN` with no reported activity and `PARTIAL` otherwise.
- `tasks` lists both statuses, observed measurements and paired differences.
  Correctness remains `UNKNOWN`. Completion, file counts and token usage
  provide no independent evidence of solution quality. Successful task rate,
  winner, actual billing and subscription consumption stay unavailable.
- `conditions` summarizes all observed measurements outside `NOT_RUN`,
  including partial spending on failed, blocked or interrupted attempts.
  Read each total and median alongside its observed count. Missing values
  stay `NOT_AVAILABLE`. A measured zero is valid.
- `paired` uses only tasks with two `COMPLETED` receipts and both values
  present for the measurement. Each field has its own denominator.
  A positive delta means B used more. The reported median is computed
  **after** subtracting A from B within each task. The two marginal medians
  and totals use exactly that same subset.

Setup and execution times are separate, in seconds. Tool operations, external
invocations, generated file and byte counts are separate measures. The
estimated `total_tokens` is input plus output when both are available.
Cached input is already included in input, and reasoning output in output.
Neither subset is added again. A missing subset remains unknown even if
the combined total can be calculated.

## Limits and reproducibility

The interval resamples entire paired differences with replacement 2,000
times in fixed schedule order with seed 42. It reports the nearest-rank
2.5th and 97.5th percentiles of the resampled medians. Fewer than two
comparable tasks leave the interval unavailable. Constant observations
can give identical endpoints. A small validation sample and selective
completion can skew these summaries. Treat intervals as exploratory.
No significance, causal advantage or held-out performance follows.

The reader rejects duplicate and unscheduled observations, conflicting
supplied schedule metadata, invalid statuses, nonfinite measurements and
inconsistent token subsets. It exports only the known fields and fixed
report labels. Keep source submissions, identity, transcripts and private
review packets separate.

Run the synthetic arithmetic tests without a provider.

```sh
python3 -B -m unittest discover -s tests -p 'test_nativepilot_analysis.py' -q
```
