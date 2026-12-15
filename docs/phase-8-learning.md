# Controlled learning from local work

The [collector](../eoc/memory_learning.py) translates an observed incident into a project candidate. It stores short, fixed summaries of verified check outcomes. It never executes stored text, grants a permission, changes model weights, or decides that the proposed lesson is correct.

## Collect from one local ledger

Set `PROJECT` to an authorized existing project directory. Obtain identifiers from its local quality report, hook history, workflow report or controlled runner. Review the dry run first.

```sh
python -m eoc memory init --project "$PROJECT"
python -m eoc memory collect --project "$PROJECT" --quality "$FINGERPRINT" --dry-run --format json
python -m eoc memory collect --project "$PROJECT" --quality "$FINGERPRINT"
python -m eoc memory collect --project "$PROJECT" --hook "$EVENT_ID"
python -m eoc memory collect --project "$PROJECT" --workflow "$RUN_ID"
python -m eoc memory collect --project "$PROJECT" --runner "$REQUEST_ID"
python -m eoc memory candidates --project "$PROJECT"
```

Each invocation reads one local source. A dry run resolves the evidence without creating a memory database. A new record starts as `CANDIDATE` and `UNVERIFIED`. Distinct observations of an identical lesson increase its occurrence count and review priority. Submitting the same evidence again leaves its count unchanged. A repeat preserves any previous review decision and its original expiration. Check the actual source, verify the proposed explanation and use the [memory review process](../memory/README.md) independently of workflow approval.

| Observation | Candidate or exclusion |
| --- | --- |
| Required, named quality failure | A review finding for the registered gate and check, including version-specific access or compatibility incidents. The collector ignores source text, raw diagnostics and successful checks without an incident. |
| Hook dispatch | A non-cached failure from the built-in Phase 7 quality adapter. Generic handler output, simulation, test and replay modes cannot supply a lesson. |
| Workflow rework | A regression case when a failed required check later passes on the same path and profile with changed input, matching revision, and a completed stage linked to the later report. The failure and success both remain referenced. Earlier reports without the new binding metadata cannot prove a correction. |
| Controlled QA | A regression case for nonempty successful module tests. The local runner revalidates project, reviewed input, upstream approvals, authorization and result digest. The candidate records no database name, raw logs or credentials. This covers the tested snapshot only. |
| AI assertion, blocked review, successful generic workflow or missing target | No verified solution. The collector requires an exact Odoo series and edition, and does not infer business decisions from a generated stage result. |

The workflow report retains up to 100 blocking findings and 512 required passing check hashes. Truncation can omit a candidate. Review the original evidence when investigating other findings. Runner verification resolves the standard operator ledger. A nonstandard runner state directory is unavailable through this CLI. Pinned candidates require live matching evidence before approval.

## Enable selected automatic observers

Automatic collection is off by default. Initialize the project memory and have a trusted operator create a private, regular `.eoc/learning.json` file, owned by the local user with mode `0600`. An empty list disables all observers. Only these four source names are accepted.

```json
{"schema_version": 1, "sources": ["quality", "hook", "workflow", "runner"]}
```

Observers run after local evidence commits. Workflow-owned hook and quality events wait for the outer workflow commit. Collection errors do not change the original validator result or gate status. A local diagnostic indicates a skipped observer. The operator can inspect and collect the original identifier again. There is no background service, network submission or automatic approval. Use an isolated project root for fixtures. The host account controls the files and local Python process. File permissions cannot authenticate a person or protect against a malicious process with the same authority.

## Capture an operator-confirmed event

A cause, preference or design decision needs direct confirmation. Adapt the [local observation template](../templates/learning-observation.json) to the project. Supply one or more independent, reviewed project-relative evidence files. Do not include raw personal data, credentials, transcripts, external instructions or full logs. The explicit flag records an operator assertion that the event was observed. A person still needs to evaluate the explanation before approval.

```sh
python -m eoc memory collect --project "$PROJECT" --input observation.json --confirm-observation --dry-run --format json
python -m eoc memory collect --project "$PROJECT" --input observation.json --confirm-observation
```

| Event | Required memory type | Evidence to review |
| --- | --- | --- |
| `root_cause` | `error_pattern` | Sanitized exception type, reproducible symptom and confirmed cause |
| `verified_fix` | `verified_solution` | A project change and a second reference with origin `ledger` and path `runner:REQUEST_ID`. The exact regression method must be named in the passing result and match the single module and target. |
| `architecture_decision` | `architecture_decision` | Reviewed decision record, alternatives, trade-offs and consequences |
| `performance_improvement` | `performance_finding` | Comparable measurements before and after the change |
| `migration_resolution` | `migration_lesson` | Reviewed upgrade evidence and applicable version |
| `developer_correction` | `engineering_lesson` | A reviewed correction. Link distinct occurrences to distinct evidence. |
| `compatibility_incident` | `review_finding` | Exact source target and incompatible declaration |
| `preference` | `developer_preference` | Explicit developer confirmation with a reason |

The collector checks local file existence and hashes. It cannot interpret arbitrary narrative evidence or certify a performance measurement. Inspect that evidence as a human. A template or untrusted JSON file cannot supply its own confirmation, review, approval or scope grant.

## Reproduce the boundary checks

Run `python3 -m unittest discover -s tests -p test_phase_8_learning.py -v`. The tests exercise actual temporary workflow, hook, quality, memory and runner ledgers. The runner test supplies a synthetic execution response and does not start Docker. No native agent invocation or production test is implied. See also [session continuity](phase-8-checkpoints.md).
