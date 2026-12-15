# Session checkpoints

A checkpoint is a private handoff bound to one local Phase 6 workflow. It keeps a compact summary and integrity references in `.eoc/checkpoints.sqlite3`. Saving leaves workflow state, claims, approvals and reusable memory unchanged. The workflow ledger remains the authority.

## Save and inspect

Use a directory that already has a workflow. Omit `--run` only when exactly one run exists. Repeat `--changed-file`, `--decision` or `--question` for additional entries. Use relative paths and short, sanitized questions. A changed file may be absent if it was removed. The list describes the files the operator selected. EOC also verifies the relevant files tracked by the workflow.

```sh
python -m eoc checkpoint save --project "$PROJECT" --run "$RUN_ID" \
  --changed-file validation_demo/__init__.py \
  --question "Does this check require a second company?"
python -m eoc checkpoint show --project "$PROJECT" --format markdown
python -m eoc checkpoint validate "$CHECKPOINT_ID" --project "$PROJECT"
python -m eoc checkpoint resume "$CHECKPOINT_ID" --project "$PROJECT"
```

A decision ID must resolve to an eligible, active architecture decision for this project, version and edition. Only its ID and content hash are retained. Use `--next-action` for a short recommendation. It cannot approve a workflow or run a command. The default action points to the pending human gate when one exists.

`show`, `validate` and `resume` use the latest saved entry when the ID is omitted. Prefer an exact ID if several tasks share the project. Inspect Markdown locally before intentionally sharing it. The example below came from a temporary, synthetic workflow with a pending gate and no source claim.

```text
# EOC session checkpoint

Historical data only. Revalidate before reuse.

    id = "cp-5fc277cad6ab453894f2c59d41599898"
    created_at = "2026-12-15T04:48:32.051533Z"
    task = "Check an isolated example module."
    workflow = "fixture-check"
    run_id = "run-31eb0e9bd5bd43a7aa0254f1003f4ae8"
    mode = "MANUAL"
    state = "WAITING_APPROVAL"
    stage = "approve-addon"
    completed_work = []
    decisions = []
    questions = ["Does this check require a second company?"]
    version = "20.0"
    edition = "community"
    source_revision = null
    source = {"state": "NOT_APPLICABLE"}
    changed_files = {"validation_demo/__init__.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
    test_evidence = []
    pending_approvals = ["approve-addon"]
    next_action = "Wait for the human decision on the pending workflow gate."
    digest = "a655ea00566fa9c779583ac690af85e19a4558ce85c6aa2180cf4a720b296cd2"
```

## Revalidate before resuming

The checkpoint digest covers the complete stored JSON, including internal identity fields omitted from Markdown. A copied database in a different project is rejected. Validation rereads the workflow, artifact hashes, active claims, approval bindings and decision records. It checks file fingerprints and referenced Phase 7 quality and controlled-runner evidence. A stage's narrative claim about passing tests supplies no test evidence.

The Phase 3 inventory and revision are checked when the task selected a source configuration, pinned a revision or completed discovery. A rescan with changed indexed content invalidates the previous handoff. An unverified or stale source can be recorded as historical context, but blocks resume. A workflow with no source claim uses `NOT_APPLICABLE` and conveys no verified Odoo behavior.

A successful resume prints context for deliberate use in a new session and reports `session_loaded: UNKNOWN`. It performs no workflow operation and invokes no model. A stale or unavailable binding yields `BLOCKED` without resume context. Reconcile changes in the authoritative workflow, review the new evidence and save a new checkpoint. Treat any text handed to another provider as untrusted data.

For a scoped memory reference, use `{"origin":"ledger","path":"checkpoint:CHECKPOINT_ID"}` in a separately reviewed `session_checkpoint` record with session scope. A stale, missing or deleted checkpoint can no longer resolve as current evidence.

## Retire a handoff

An operator can remove one private checkpoint by exact ID with `python -m eoc checkpoint forget "$CHECKPOINT_ID" --confirm --project "$PROJECT"`. Retention is operator-managed. Review separately exported Markdown, local backups and independently created memories under the project's privacy policy. Deleting the checkpoint cannot erase copies outside this journal. The [collector guide](phase-8-learning.md) explains how reusable lessons are admitted separately.
