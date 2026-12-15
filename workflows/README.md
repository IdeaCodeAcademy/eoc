# Ticket workflow

The default path is `INIT → SPEC → DISCOVER → PLAN → BUILD → REVIEW → TEST → HANDOFF`. After a failure, `FIX → REVIEW → TEST` closes the verification loop. The caller selects the stage. A checkpoint can supply the evidence needed to resume at a later stage.

| Transition | Evidence to carry forward |
| --- | --- |
| `INIT` to `SPEC` | Project and ticket identity, provisional target, and known source limits. |
| `SPEC` to `DISCOVER` | Business rules, criterion IDs, and open decisions. |
| `DISCOVER` to `PLAN` | Revision, evidence for each criterion, and gaps or limits in coverage. |
| `PLAN` to `BUILD` | Selected approach, affected settings or files, criteria coverage, test plan, and rollback. |
| `BUILD` to `REVIEW` | Proposed or applied diff or verified configuration steps. |
| `REVIEW` to `TEST` | Review findings, reviewed revision, and checks tied to the criteria. |
| `TEST` to `FIX` or `HANDOFF` | Actual results, evidence, and remaining blockers. |

If essential evidence is missing, finish the requested stage with a gap and the smallest useful input to request. A settings-only plan can proceed through configuration instructions and verification. Runtime execution requires an identified, authorized disposable target. `HANDOFF` records work and any outstanding verification at the current stage.

The stage record carries a project and ticket ID, stage, observed target, input evidence references, result references, and a completed or blocked outcome. A blocked stage keeps its dependencies visible. Continuing requires an explicit stage request and current evidence. Test results retain their own check-level status.

`DRYRUN` walks `SPEC`, `DISCOVER`, and `PLAN` using its supplied fictional fixture. Keep fixture evidence separate from ticket evidence. Runtime tests are `NOT RUN` in a dry run.

See [stage commands](../commands/README.md), [source discovery](../docs/source-discovery.md), and [ticket checkpoints](../memory/README.md).

Phase 5 can generate an [ordered role plan](../docs/agent-cli.md) and portable
handoff data. The [task status validator](../docs/task-status.md) checks a
proposed transition using criterion, test and approval evidence. The caller
keeps control over dispatch, completion and release actions.

Phase 6 adds the [canonical local workflow registry](registry.yaml) and an
executor with isolated runtime state. Inspect definitions and generate plans
before starting a run. See [workflow architecture](../docs/workflow-architecture.md),
[workflow CLI](../docs/workflow-cli.md), [state and recovery](../docs/workflow-state.md),
and [authoring](../docs/workflow-authoring.md).
