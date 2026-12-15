# Phase 12A operator guide

EOC 0.2.0a4 is an unsigned local alpha. The evaluation asks whether the same
Codex system under identical external limits solves more assigned Odoo tasks
with EOC available. Improvements, regressions and ambiguous effects are all
possible. No model execution, paid service, customer repository, real
credential or native comparison is needed for this phase.

## Operator architecture

```mermaid
flowchart TD
  R[Private registry and pinned source manifest] --> V[Task and snapshot validation]
  V --> P[Seeded paired schedule and equal budgets]
  P --> A[Fresh A workspace with ordinary tools]
  P --> B[Fresh B workspace with EOC resources]
  A --> D[Fixed isolation probe]
  B --> D
  D --> J[(Private SQLite journal)]
  C[Synthetic controls] --> G[Independent grading and hidden probes]
  O[Disposable Community matrix] --> I[Reference receipt verification]
  I --> J
  G --> J
  G --> H[Blinded review package]
  J --> Q[Replay and evidence selection]
  Q --> T[Offline HTML, JSON and CSV]
  P --> N[Native pairs pending authorization]
  N -. future adjudication .-> M[Paired task analysis]
  M --> T
```

Keep the private repository and all results on the operator side. The
installation includes the controller and reporting code. It omits the operator
registry, case corpus, grading contracts, calibration suite and starter files.
From an installed CLI add `--registry /absolute/path/to/benchmarks` **after**
the action for commands using that corpus. In a private checkout use the
following commands. No network or API key is needed.

```sh
python -m eoc benchmark validate
python -m eoc benchmark datasets
python -m eoc benchmark list --dataset development --difficulty medium
python -m eoc benchmark inspect OD-002
python -m eoc benchmark plan --seed 42 --repetitions 3 --explain
python -m eoc benchmark plan --mode pilot
python -m eoc benchmark plan --mode pilot --limit 20
python -m eoc benchmark plan --mode full
python -m eoc benchmark dry-run --limit 2
python -m eoc benchmark dry-run --project-mode warm --limit 2
python -m eoc benchmark calibrate --version 20.0
python -m eoc benchmark calibrate
python -m eoc benchmark status
python -m eoc benchmark results --run-id RUN_ID
python -m eoc benchmark replay RUN_ID
python -m eoc benchmark compare
python -m eoc benchmark report --format html > dashboard.html
python -m eoc benchmark export --format json > report.json
python -m eoc benchmark export --format csv > report.csv
```

Use `--store /private/operator/run-directory` consistently or use the checkout
default `.eoc/benchmark-runs`. Keep reports outside the dataset. Restrict the
journal to the owner. Use `python -m eoc benchmark clean --run-id RUN_ID`
only for a record intended for removal. Other records, exported copies, and
runtime projects remain untouched. Replay reconstructs the schedule and checks
the stored isolation observations or regrades the collected evidence. It
does not rerun processes. Retain independent digests outside the journal.
A checksum detects changes but does not identify an authorized operator.

## Controls and interpretation

- A pilot plan defaults to ten validation tasks. Full selects the held-out
  partition. Both require A and B together. For an exploratory plan filter by
  `--dataset`, `--version`, `--category`, `--difficulty` or `--condition`.
  A single arm is useful only for diagnosing provisioning. Supply `--model`,
  `--snapshot` and `--effort` at the plan level. Missing identifiers remain
  unknown. Bind them before any later native trial.
- Use `--budget '{"seconds":1800,"tools":100}'` for identical overrides.
  The task defaults limit seconds, model invocations, tools, retries,
  interventions, estimated token usage and workspace MiB. The reservation
  API rejects negative and exhausted counters. Native supervision has not
  been exercised. The resource plan accepts a JSON `--usage` object with
  per-execution `input_tokens`, `cached_input_tokens`, `output_tokens`,
  `invocations`, `tools`, `model_s`, `tool_s` and `docker_s`. Optional
  `input_rate`, `cached_rate` and `output_rate` are in the same currency
  per million tokens. Omitted measurements and costs stay unavailable.
- Dry runs stage a single brief, byte-verified snapshot and condition resources.
  To verify source access supply `--sources /absolute/community-archives`,
  with `SERIES/community.tar.gz` for each required pin, including migration
  origins. Without archives the public-source check is explicitly unexecuted.
  An isolated Python process checks the materialized inputs. A macOS sandbox
  denies network, writes and reads of the tested operator and sibling paths.
  Other hosts report that boundary as unexecuted. SQLite sentinels stand in
  for separate databases during provisioning. This is a fixed probe only.
- Calibration runs 24 synthetic evaluator controls per series. For a separate
  authorized live reference use `benchmark calibrate --runtime
  --authorize-disposable --sources /absolute/community-archives` with the
  existing Phase 11C.1 local Docker images, reviewed dependencies and Chrome
  prerequisites. The runner creates disposable databases serially and checks
  clean installation, populated upgrade, permissions, concurrency, purchase
  thresholds, synchronized forms and teardown. Keep 17.0 and 18.0 rapid-action
  timing risk open. Count worker messages separately. Use `--observations
  /private/reference.json --sha256 DIGEST` only for a trusted detached output
  of `benchmark_runtime.collect`. Never accept a participant's receipt.
- Reports use the latest matching protocol, exact requested calibration
  version scope and exact dry-run schedule. Runtime and synthetic cohorts
  can come from different collections. Results with a different protocol
  are retained but excluded. Exported HTML includes task briefs and is private.
  The browser CSV exports the filtered task inventory. CLI CSV adds controls,
  reference rows and isolation evidence. A missing measurement is
  `NOT_AVAILABLE`. Native outcomes and independent human review are `NOT_RUN`.

## Later study gates

The operator repository contains the detailed rubric, blinded review API,
KPI denominators, paired statistics and dataset freeze in `benchmarks/`.
The unit of inference is the task. Analyze cold and warm projects separately.
Keep a missing pair visible. Repeated probes cannot increase the number of
tasks. Do not infer statistical power, savings, better engineering or readiness
from control accuracy. Freeze the primary endpoint, pairing, retry policy,
stopping rule and exclusions before inspecting results.

A real pilot needs explicit authorization, a verified clean Codex host per
session, a complete treatment launch test, preregistered costs and caps,
independent task-specific observers and a review roster. Recheck that no
evaluator assets, prior runs, developer memory or global instructions are
reachable. The controller provides no native launch action. The previous
cross-platform, Enterprise and production gates remain blocked.
