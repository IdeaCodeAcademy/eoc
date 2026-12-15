# Workflow CLI reference

Run from an EOC checkout with Python 3.11 or newer. `--project` selects the
existing directory whose local `.eoc/workflows.sqlite3` holds state. `--root`
selects the EOC repository and must precede the command group if used.

```sh
python -m eoc commands list
python -m eoc commands validate
python -m eoc commands show eoc-discover
python -m eoc workflows list
python -m eoc workflows validate
python -m eoc workflows show feature-development
python -m eoc workflows plan 'Implement purchase approval by amount' --explain
python -m eoc workflows run feature-development --input requirement.yaml --project "$PROJECT" --mode supervised
```

`commands invoke COMMAND` uses the registered action. For task starters use
`--input` or a query. For status, approval, rejection, resume, cancellation and
report commands pass `--run-id RUN_ID`. Approval commands also select the
pending stage. Use `commands show` to inspect input, export, approval and
error contracts. These are CLI aliases under `python -m eoc commands invoke`.

```sh
python -m eoc workflows status RUN_ID --project "$PROJECT"
python -m eoc workflows stages RUN_ID --project "$PROJECT"
python -m eoc workflows approve RUN_ID --stage design-approval --actor operator --project "$PROJECT"
python -m eoc workflows reject RUN_ID --stage design-approval --reason 'Revise the business requirements' --project "$PROJECT"
python -m eoc workflows request-changes RUN_ID --stage design-approval --reason 'Record the equality decision' --project "$PROJECT"
python -m eoc workflows resume RUN_ID --project "$PROJECT"
python -m eoc workflows pause RUN_ID --project "$PROJECT"
python -m eoc workflows retry RUN_ID --stage discover --reason 'Reconciled the interrupted read' --project "$PROJECT"
python -m eoc workflows cancel RUN_ID --reason 'Work was withdrawn' --project "$PROJECT"
```

For a revised source-validated security design, add `--artifact-sha256 SHA256`
to the approval command with the exact corrected ledger artifact hash. A modified
revision input or a different pending artifact requires a new verification.

`--steps` bounds how many stages can execute on each run or resume callback.
`resume --input task.yaml` records an operator amendment and keeps previous
evidence. `retry` only admits another explicit attempt. Follow it with `resume`
to dispatch. Scoped source options and extension paths remain local. An
explicit `--source-config eoc.local.yaml` authorizes Phase 3 to read the
configured scoped roots. Keep absolute paths and credentials in private
project configuration. `--budget` and `--profile` tune agent package context.
A repeated start with the same `--idempotency-key` and input returns its run
instead of executing again.

## Portable stage data and reports

```sh
python -m eoc workflows export-stage RUN_ID --stage analyze --project "$PROJECT" > stage-package.json
python -m eoc workflows import-stage RUN_ID --stage analyze --input stage-result.json --project "$PROJECT"
python -m eoc workflows history RUN_ID --project "$PROJECT"
python -m eoc workflows artifacts RUN_ID --project "$PROJECT"
python -m eoc workflows report RUN_ID --project "$PROJECT" --format markdown
python -m eoc workflows export RUN_ID --project "$PROJECT" --format json
```

`export-stage` returns the portable input package only while the stage awaits a
manual response. `import-stage` validates the exact project/run/stage/hash tuple
and expected output fields. Reports default to metadata, and `export
--include-content` adds redacted artifact payloads for operator review.
Independent audit histories need separate trusted storage and the actual
actor's permission system.

| Exit | Meaning |
| ---: | --- |
| `0` | Read, plan, completion or successful transition without a waiting or terminal failure state. |
| `1` | Registry or catalog validation error. |
| `2` | Invalid arguments or rejected operation/state change. |
| `10` | Waits for an approval, manual input, backoff, rework or another admitted operation. |
| `11` | Blocked by an evidence, capability, context or recovery condition. |
| `12` | Failed stage or run. |
| `13` | Rejected or cancelled workflow. |

Status and report reads return exit 0 for a successfully read blocked or
terminal run. Use their structured `state` field when monitoring a run.
See [approval](workflow-approval.md), [workflow authoring](workflow-authoring.md)
and [Community example](phase-6-community.md).
