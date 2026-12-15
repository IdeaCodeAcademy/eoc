# Controlled local Odoo runner

Phase 7 supports offline request and result exchange through the local CLI. An
eligible QA stage proposes a bounded test operation. A local operator reviews
the candidate, checks the request, and records one authorization by request ID
and addon SHA-256. The operator runs the approved operation on a local Docker
daemon. EOC reads the authoritative result from the private runner ledger
before attaching its evidence to quality gates.

```mermaid
flowchart LR
    A[QA stage] --> B[Structured test request]
    W[Active scoped workflow approvals] --> B
    B --> C[Local operator review and authorization]
    C --> D[Private project runner ledger]
    D --> E[Verified immutable addon and source snapshots]
    E --> F[Owned Docker project and temporary PostgreSQL database]
    F --> G[Verified result and redacted log hashes]
    G --> D
    D --> H[Native QA review and quality gates]
```

## Configure the test scope

- Select an existing workflow in manual or supervised mode. The QA stage must
  be waiting for input, use the pinned `odoo-qa-engineer` role, and follow an
  active human approval gate. The workflow must declare the disposable scope
  and explicitly make and authorize `test_execution`. EOC checks both the
  role capability policy and each upstream approval again when invoking the
  runner.
- Set the task to Odoo 20.0 Community and public source revision
  `3cd2912ec1fd23193316157c1fa0001226b5cda0`. Place the reviewed addon at
  `<project>/addons/<module>` or `<project>/<module>`. Resolve any duplicate
  paths before requesting validation.
- Prepare an authorized local source checkout containing the pinned commit
  and an extracted tree containing `addons`, `odoo`, and `odoo-bin`.
  The runner copies only the files listed by the pinned Git inventory and
  checks each file's Git blob hash and mode. Record reviewed files in the
  workflow's relevant file scope before obtaining approval.
- For Docker, cache the two exact image references declared in
  [runner_runtime.py](../eoc/runner_runtime.py) before running. The CLI's
  standalone preflight probes the daemon, Compose implementation, and cache.
  A successful preflight is infrastructure evidence.

```bash
python3 -m eoc runner preflight
python3 -m eoc runner request --project "$project" --module eoc_demo_asset_register \
  --run "$run_id" --stage qa --profile strict > request.json
python3 -m eoc runner authorize "$request_id" --project "$project" \
  --expected-digest "$reviewed_addon_sha256" --source-root "$public_tree" --source-git "$public_git_cache"
python3 -m eoc runner execute "$request_id" --project "$project"
python3 -m eoc runner results "$request_id" --project "$project" > result.json
python3 -m eoc runner verify-result "$request_id" result.json --project "$project"
python3 -m eoc runner cleanup "$request_id" --project "$project"
```

The request receipt includes the request ID and exact addon SHA-256. Read
both and check the operation, target, profile, and approval reference before
authorizing. When a native QA proposal has been recorded in the stage,
include `--proposal-artifact PROPOSAL_ID` on the request command. EOC
verifies the proposal against the current stage package, candidate, revision,
and permitted operation, then records the bound request in the workflow
ledger. For portable exchange, send request JSON from the QA surface to
the local operator. `runner register FILE --project PROJECT` validates the
request and records it as pending. The operator must independently select the
project and inspect the existing workflow approval and candidate source.

The preflight command can run independently. The registered preflight
operation gives workflow-bound evidence. Local authorization supplies source
paths only for native Odoo operations. Their path and directory identity are
recorded privately. The request cannot select paths, shell commands, image
references, scripts, database names, or Docker flags.

| Operation | Minimum profile | Evidence |
| --- | --- | --- |
| `environment_preflight` | fast | Local Unix Docker daemon, Compose version, cached pinned images |
| `validate_module` | fast | Exact staged addon, installable literal manifest, Python AST validation |
| `clean_install` | standard | Fresh database, exact candidate loaded by verified Odoo |
| `run_module_tests` | standard | Clean installation and actual named candidate tests |
| `module_upgrade` | strict | Install, native tests, same-database update, repeated native tests |
| `run_concurrency_tests` | strict | Install, native tests, reviewed addon-specific transaction scenarios |
| `verify_data_persistence` | strict | Full suite, ordinary-user multi-company assertions, concurrency, a nonempty synthetic snapshot, upgrade and comparison |
| `collect_test_results` | Any issued request | Verified local evidence through `runner results` |
| `cleanup_owned_resources` | Any executed request | Ownership and reconciliation outcome through `runner cleanup` |

Each runtime request owns a new database and temporary storage. The default
fast request runs module validation. The default standard request installs
and tests the candidate. The default strict request runs the full native
persistence suite. The business, concurrency, and persistence oracles are
registered for the exact accepted synthetic asset-register addon digest.
Other reviewed addons can run standard tests and strict install/update
operations. A strict persistence or concurrency request for a candidate
without the registered oracle reports `BLOCKED`.

## Request schema

Schema 1 admits the exact keys below. Unknown fields and JSON duplicate keys
are rejected.

| Field | Contract |
| --- | --- |
| `schema_version` | Integer `1` |
| `request_id` | `runner-` followed by 32 lowercase hexadecimal characters |
| `project_id` | SHA-256 of the resolved local project path |
| `workflow_run_id`, `stage_id` | Stable workflow and eligible QA stage IDs |
| `module` | Odoo technical addon name matched to the explicit project |
| `module_sha256` | SHA-256 of sorted rows with file SHA-256, two spaces, relative path, and newline |
| `source_revision`, `target_version`, `edition` | Approved public commit, `20.0`, and `community` |
| `operation`, `test_profile`, `expected_output` | An allowed operation and its fixed scope and evidence contract |
| `authorization_ref` | The last required workflow approval record ID |
| `approval_digest` | SHA-256 of the canonical JSON sequence of required approval record digests |
| `stage_input_hash` | Scoped task, stage definition, source, file, and prerequisite evidence fingerprint |
| `created_at`, `expires_at` | Timezone-aware timestamps. Maximum request life is one hour |
| `proposal_artifact_id`, `proposal_artifact_digest` | Optional pair identifying the recorded native QA proposal and its SHA-256 |
| `request_digest` | SHA-256 of canonical JSON for remaining fields |

An operator authorization is stored separately. It binds the exact request
and module digests to the local runner, local operator UID, runtime namespace,
approved paths, and time of review. The process claims it once. Interrupted
execution remains consumed and can be reconciled using `runner cleanup`.

## Result schema

An authoritative result binds `request_id`, `request_digest`, `project_id`,
`workflow_run_id`, `stage_id`, `module`, `module_sha256`,
`source_revision`, `test_profile`, `operation`, and `expected_output`
to their request values. It also carries the following fields.

| Field | Contract |
| --- | --- |
| `schema_version` | Integer `1` |
| `authorization_digest` | SHA-256 of the exact separately recorded operator authorization |
| `execution` | `TRUSTED_LOCAL_RUNNER` |
| `status`, `checks` | `PASS`, `FAIL`, `BLOCKED`, or `NOT_RUN`, with the individual observed check states |
| `test_counts` | Install and upgrade counts when attempted, including named methods, failures, errors and captured failed method details |
| `steps` | Fixed operation IDs, exit codes, start times, execution durations and log hashes |
| `environment` | Runner, Docker, pinned image, Compose project, database, network, and PostgreSQL observations as applicable |
| `evidence` | Verified source digest, applied oracle digests and observations, and cleanup outcome as applicable |
| `started_at`, `ended_at` | Timezone-aware execution timestamps |
| `content_fingerprint` | Exact reviewed addon SHA-256 |
| `result_digest` | SHA-256 of canonical JSON for remaining fields |

A zero-exit process must show named target tests and test counts to satisfy
test checks. The ledger matches result fields to the active project, stage,
requirements, approval, current files, and addon snapshot before admitting
evidence. A portable result comparison also requires the authoritative local
record. Read operations can retrieve the same evidence for inspection.
Workflow consumption is stage-bound and used for its designated completion.
Canonical JSON uses sorted keys, compact separators and UTF-8.

## Docker and local trust

The private state directory defaults to `~/.local/state/eoc/runner-v1`, with
one ledger per canonical project path. The active process owns an exclusive
local lock. A second execution, explicit cleanup during an active execution,
and replay of a consumed request are rejected. After interruption, the
operator can reconcile that request, review its record, and issue a fresh
request for a new attempt.

The local CLI uses a Unix Docker socket, a unique operator-minted Compose
namespace, an internal network, and freshly provisioned named PostgreSQL and
filestore volumes. There are no published ports. The Odoo container runs
without elevated capabilities, with a read-only root filesystem, writable
temporary storage and a bounded process count. Services have memory limits.
Fixed subprocess calls have deadlines. The candidate addon and the verified
public source are mounted read-only. A disposable database password is used
only in the scoped configuration and scrubbed from runner logs. Staged
snapshots and temporary credentials are disposed when local cleanup succeeds.
A runtime log records at most four MiB of sanitized output, and the result
records its digest. Avoid adding secrets to an addon or its test output.
See the [Compose internal network and labeling reference](https://docs.docker.com/reference/compose-file/networks/).

Cleanup checks both Compose project and EOC ownership labels and looks for
pre-existing names before dispatch. It reconciles only the runner's claimed
resources, then checks that the daemon reports zero resources for the
namespace. A conflicting owner or unavailable daemon blocks reconciliation.
The operator may re-run `runner cleanup` when the daemon returns. Never
substitute a daemon-wide prune for scoped reconciliation.

Treat the operating system account, installed commands, Docker daemon,
operator file permissions and vetted EOC distribution as the trust boundary.
A host process with the same unrestricted account or daemon privileges can
access state and resources. Run native agent stages with an enforced
read-only sandbox and keep their operating environment separate from
operator authorization and execution. Host OS and Docker updates can change
available local features. Container isolation reduces exposure; reviewed
code is required before execution.

## Verification and troubleshooting

- `BLOCKED` before Docker startup can mean absent source, invalid source
  identity, stale approval, changed candidate bytes, an unavailable local
  socket, missing cached images, or an unregistered synthetic oracle.
- `FAIL` after startup can mean failed test or assertions, a nonzero process
  exit code, a zero-test log, a timeout, or an unsuccessful reconciliation.
  Check the responsible operation ID and local log digest in the result.
- Supply the public Community pin supported by Phase 7. Other commits,
  Enterprise sources, browser tours, and authorization across separate hosts
  are outside this backend's implemented scope.
- A successfully reproduced Phase 7 runtime used the 51,140 verified source
  files at the pinned commit and the exact accepted addon bytes. The
  operator-started demonstration observed nine named addon test methods on
  install and nine on upgrade, zero test failures and errors, four concurrent
  operation scenarios, and six synthetic asset records preserved after the
  upgrade. It cleaned up one container, one network, and two volumes.
  These results describe the observed local runtime.

The [redacted evaluation record](../evaluations/phase-7-runner-evidence.json)
also records the fresh run linked to an actual native QA proposal. It includes
the observed operation sequence and exit codes, source inventory digest, run
timing, checks, native test counts, and cleanup result. The exported record
is for evaluation review. The local runner ledger is the authority when
applying quality gates.
