# Phase 7 workflow verification and rework

Opt into an enforced profile at a named, included stage. Choose an addon inside the project and authorize the existing stage capabilities. Pass an explicit Phase 3 discovery configuration when the selected profile requires verified source.

```sh
python -m eoc workflows run WORKFLOW_ID --project "$PROJECT" --input task.json \
  --mode manual --scope disposable --available test_execution --authorize test_execution \
  --quality-profile strict --quality-module MODULE --quality-stage qa
python -m eoc workflows quality-evidence RUN_ID --project "$PROJECT" --stage qa --request REQUEST_ID
python -m eoc workflows resume RUN_ID --project "$PROJECT"
```

The local runner first checks the workflow and current approval. Follow the [runner authorization and execution guide](phase-7-runner.md), bind the verified result to the QA package, and give the verified report to the reviewer. Import or recover the reviewer result through the existing workflow entry points. The quality profile runs before a local or manual stage outcome becomes completed. The audit retains the quality report and its blocking findings. A pending manual package accepts a corrected submission after its blockers clear. A blocked local stage uses the existing workflow retry policy.

Strict technical QA checks current indexed source, mandatory static checks, positive-count runtime tests, multi-company and concurrency checks, install, upgrade and persistence. Release readiness has a separate scope and remains blocked without admitted acceptance, review, approval and rollback evidence.

For manual review, `--quality-rework-target STAGE_ID` connects a required deterministic failure to an existing downstream reviewer and its scoped implementation stage. The engine preserves the failure, links the gate and rule IDs to a correction package, and invalidates downstream evidence. Earlier approval is reused only while its existing file and design binding is current. A new rework cycle changes affected result identities even if resubmitted text is identical. The workflow attempt limit applies, capped at three cycles. Missing evidence leaves the manual package waiting. Hooks leave edits to the assigned role and its existing permissions.

```sh
python -m unittest discover -s tests -p 'test_phase_7_workflow.py' -v
```

The test injects invalid Python, observes QG-03 and a rework request, restores valid Python, rejects the obsolete review package and admits a fresh successful review. It also attempts STRICT completion without runtime evidence and verifies that dependent QA remains planned.

Lifecycle observations are written to hook history for opted-in workflows. CLI, Git and native Codex callbacks have their own scopes. Workflow completion uses the selected quality profile and verified evidence binding at admission.
