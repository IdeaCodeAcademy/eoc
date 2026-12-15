# Phase 7 hook engine and incremental validation

## Execution model

```mermaid
flowchart LR
    Caller["EOC CLI, workflow or platform adapter"] --> Event["EOC event v1"]
    Change["Git index, worktree or snapshots"] --> Event
    Catalog["Canonical and additive hook definitions"] --> Selector
    Event --> Selector["Deterministic selection"]
    Selector --> Dispatcher["Dispatcher and deadline"]
    Dispatcher --> Gate["Registered read-only quality operation"]
    Gate --> History["Project-local SQLite history and eligible cache"]
    History --> Caller
    Source["Current Phase 3 index"] --> Gate
    Runner["Verified local runner results"] --> Gate
```

The dispatcher validates event identity and computes matching hook definitions.
It orders them by increasing priority and then hook ID. Filters limit
execution to the relevant edition, Odoo series, profile, execution mode and
changed files. The dispatcher passes each trusted validator the matching
file records, the hook definition, and its timeout. For rename and copy
records, either the current or previous path can satisfy file filters.

Each event carries an event ID, schema version, project identity, workflow
and stage IDs when applicable, actor label, effective capability names,
execution mode, timestamp with a timezone, selected Odoo series, edition
and revision when known, and staged or worktree file scope. A file record
carries its project-relative path, change kind, observed hashes, origin and
previous path where applicable. The actor label and capabilities describe
the caller's context. Authorization is resolved by the caller before any
separate controlled operation.

Results distinguish `PASS`, `FAIL`, `WARNING`, `BLOCKED`, `NOT_RUN` and
`NOT_APPLICABLE`. A blocking hook failure or blocked check vetoes a caller
that enforces that checkpoint. A required hook returning `NOT_RUN` causes
the overall outcome to be `BLOCKED`. An advisory hook can elevate the
aggregate to `WARNING` and its original finding remains visible in history.
A lifecycle observation is recorded evidence. Use the applicable workflow
or Git enforcement path to gate a downstream action.

## Event reference

These stable identifiers belong to EOC's internal schema. A platform
integration can translate an observed platform event to its EOC equivalent.

| Internal event | Intended checkpoint |
| --- | --- |
| `session_start` | EOC session becomes available |
| `session_end` | EOC session is ending |
| `before_task` | A scoped task or workflow stage is about to run |
| `after_task` | A task or stage has an outcome |
| `before_discovery` | Source investigation is about to start |
| `after_discovery` | Source investigation has candidate evidence |
| `before_design` | Design review is about to start |
| `after_design` | Design has an outcome or evidence |
| `before_implementation` | An implementation stage is about to start |
| `before_file_edit` | A workspace operation has identified its intended write scope |
| `after_file_edit` | A workspace operation has observed the result of an edit |
| `after_python_edit` | Selected Python files have changed |
| `after_xml_edit` | Selected XML files have changed |
| `after_csv_edit` | Selected CSV files have changed |
| `after_javascript_edit` | Selected JavaScript or TypeScript files have changed |
| `after_manifest_edit` | Selected addon manifests or initialization files have changed |
| `after_security_edit` | Selected access or security declarations have changed |
| `before_test` | A test stage is about to start and may have runner evidence |
| `after_test` | A test stage has reportable evidence or a failure |
| `before_commit` | The Git index is available for commit validation |
| `after_commit` | A commit has been observed |
| `before_merge` | A proposed merge has reached its review checkpoint |
| `before_release` | A proposed release has reached its readiness checkpoint |
| `task_completion` | Acceptance and completion evidence can be assessed |
| `workflow_failure` | The workflow recorded a blocked or failed operation |

## Authoring and extensions

The [canonical catalog](../hooks/registry.yaml) uses JSON-compatible YAML.
The registry schema takes `schema_version: 1` and a `hooks` array of
definitions or relative file references. Each definition declares its
stable `id`, `name`, `description`, `events`, `priority`, `conditions`,
`versions`, `editions`, required `capabilities`, timeout in seconds,
`failure_policy`, registered `operation`, `output_contract`,
`related_rules`, `related_gates`, applicable `profiles` and cache eligibility.

Use exact `major.minor` series or `*`. The latter delegates target-specific
decisions to the validator. Use file globs under `paths` and `exclude_paths`,
lowercase `suffixes`, observed change `kinds`, execution `modes`, or boolean
`staged` and `has_changes`. The engine accepts the operations `quality:QG-01`
through `quality:QG-12` and the `quality-result/v1` output contract.

An organization or project extension adds its own ID starting with
`organization-` or `project-` respectively. Extension files and references
must stay within the selected project. Extensions cannot overwrite a
canonical entry. Definitions reference allowlisted operations whose Python
handlers are owned by EOC. A custom quality profile adds selection on top of its verified
canonical parent.

This inline project registry adds an advisory Python check for changes in
`models/`.

```json
{
  "schema_version": 1,
  "hooks": [{
    "id": "project-model-guidance",
    "name": "Review scoped model style",
    "description": "Observe Python quality in project model files.",
    "events": ["after_python_edit"],
    "priority": 55,
    "conditions": {"paths": ["**/models/**/*.py"]},
    "versions": ["20.0"],
    "editions": ["community", "enterprise"],
    "capabilities": [],
    "timeout": 5,
    "failure_policy": "advisory",
    "operation": "quality:QG-03",
    "output_contract": "quality-result/v1",
    "related_rules": ["EOC-COM-002"],
    "related_gates": ["QG-03"],
    "profiles": ["STANDARD", "STRICT"],
    "cache": false
  }]
}
```

```console
python -m eoc hooks validate --project /path/to/project --project-hooks validation/hooks.yaml
python -m eoc hooks show python-quality
python -m eoc hooks run after_python_edit --project /path/to/project --file models/asset.py
python -m eoc hooks run before_commit --project /path/to/project --staged
python -m eoc hooks history --project /path/to/project
```

## Incremental validation

Git mode compares HEAD against the index, then the index against the
working tree. Untracked files are observed separately. Staged checks hash
and read Git blobs, even when a file has different worktree content.
Deletions retain their path and previous hash when supported. Git identifies
staged renames, and the detector identifies an unstaged or snapshot rename
when exactly one deletion and one addition share a hash. More ambiguous
changes remain individual records.

For a workspace without Git, record a baseline with
`eoc.change_detection.snapshot(project)` and call
`detect_changes(project, baseline=baseline)` on a subsequent observation.
The first observation without a baseline treats eligible files as additions.
Local EOC state, common credentials, symlinks and Git submodule content
are excluded. A file must be regular and at most 64 MiB to be read using
the hook detector.

Nearest manifests identify changed addons. When the authorized Phase 3
index is current, reverse module dependencies are followed to depth two
and model, view and test candidates are obtained only for that scope.
These are static candidate relationships. Stale or missing indexes and a
staged index with worktree-only content produce unverified relationship
evidence. The primary staged file checks still read the index.

Project-local SQLite state binds an event ID to one validated set of inputs.
A repeated ID with changed inputs is rejected. Concurrent or interrupted
claims remain visibly blocked, and a new ID represents a new observation.
Event replay is refused if observed file hashes are now stale. In-process
recursive dispatch is rejected.

Optional cross-event hook caching is limited to the source-local Python
gate and uses exact relevant file hashes, scope, target revision, profile,
registry and rule digest, and Python version. The trusted caller additionally
supplies a SHA-256 digest covering applicable configuration, dependency
inputs and any external-tool or adapter versions. With no such digest the
dispatcher executes the operation. Runtime and release evidence is assessed
through the trusted evidence boundary.

A hook deadline bounds how long the dispatcher waits. A timed-out trusted
Python worker may finish in the background and its result is discarded.
Operations requiring process cancellation or disposable resources use the
separate trusted local runner and its own timeouts.

## Performance evidence

Run `python scripts/benchmark_phase_7.py` for an isolated measurement of
hook selection, scoped quality execution, caching, and local request
registration. Supplying `--trusted-project` and `--trusted-request` measures
the verification of a previously executed result through the runner's
authority boundary. Interpreter startup, Python allocations and elapsed
runtime appear separately in the [recorded report](../evaluations/phase-7-benchmark.json).

## Troubleshooting

| Observation | Action |
| --- | --- |
| Hook is absent from a run | Check event, profile, series, edition and file filters using `hooks show`. Use `--staged` for a Git index observation. |
| Required adapter or capability is unavailable | Inspect the result and supply the appropriate local evidence or authorized capability. |
| Event content went stale | Capture a new event after reviewing the selected files and index. |
| Dependency impact is unverified | Refresh the authorized Phase 3 index and reconcile the worktree with the selected input before using those relationships. |
| A hook timed out | Inspect the observation in history and run a fresh scoped validation after resolving the cause. |
