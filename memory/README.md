# Project memory

Phase 8 stores short, reviewable lessons under an authorized project's private `.eoc/` directory. Keep actual memories, backups, policies and checkpoint journals out of the EOC checkout and version control. Use only the [sanitized incident examples](../examples/phase-8-incidents/README.md) or disposable fixtures for demonstrations.

1. Read the [architecture, schema and lifecycle](../docs/phase-8-architecture.md). Distinguish current requirements and canonical evidence from historical experience.
2. Use the [operator guide](../docs/phase-8-operations.md) for initialization, approval, isolation, conflicts, exchange and retention. Check the [collector guide](../docs/phase-8-learning.md) before enabling any observer.
3. Select relevant records with the [agent mapping and retrieval guide](../docs/phase-8-retrieval.md). Recheck source evidence and current requirements before acting.
4. Carry a task across sessions with a [workflow checkpoint](../docs/phase-8-checkpoints.md). Keep the task ID, target, stage, accepted criteria, unresolved questions, changed files, test evidence, approvals and next action explicit. Verify that the receiving session actually loaded and validated the handoff.

For an offline demonstration, run `python scripts/demonstrate_memory_lifecycle.py`. For measured limits and coverage, see the [Phase 8 acceptance matrix](../docs/phase-8-acceptance.md).
