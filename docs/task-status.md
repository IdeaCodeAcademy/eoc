# Task status

A transition check evaluates a proposed change against the offline workflow and the declared evidence. The JSON result reports `PASS` or `FAIL`, individual findings, and `execution: NOT RUN`. This command leaves the task and all artifacts in their existing states.

```sh
python -m eoc task transition NEW ANALYZING
python -m eoc task transition READY_FOR_APPROVAL COMPLETED --input completion.json
```

The [task status schema](../configurations/task-status.schema.json) describes the evidence object. Use explicit criterion IDs and portable evidence references. A test with `PASS` or `FAIL` needs a recorded execution and evidence reference. Use `BLOCKED` or `NOT RUN` when execution is pending.

## Allowed transitions

| Current status | Next status |
| --- | --- |
| `NEW` | `ANALYZING`, `NEEDS_INFORMATION`, `BLOCKED` |
| `ANALYZING` | `NEEDS_INFORMATION`, `READY_FOR_DESIGN`, `BLOCKED` |
| `NEEDS_INFORMATION` | `ANALYZING`, `BLOCKED` |
| `READY_FOR_DESIGN` | `ANALYZING`, `READY_FOR_IMPLEMENTATION`, `NEEDS_INFORMATION`, `BLOCKED` |
| `READY_FOR_IMPLEMENTATION` | `IMPLEMENTING`, `ANALYZING`, `NEEDS_INFORMATION`, `BLOCKED` |
| `IMPLEMENTING` | `READY_FOR_REVIEW`, `NEEDS_INFORMATION`, `BLOCKED` |
| `READY_FOR_REVIEW` | `CHANGES_REQUESTED`, `READY_FOR_TESTING`, `READY_FOR_APPROVAL`, `BLOCKED` |
| `CHANGES_REQUESTED` | `ANALYZING`, `IMPLEMENTING`, `NEEDS_INFORMATION`, `BLOCKED` |
| `READY_FOR_TESTING` | `TESTING`, `CHANGES_REQUESTED`, `BLOCKED` |
| `TESTING` | `READY_FOR_APPROVAL`, `CHANGES_REQUESTED`, `BLOCKED` |
| `BLOCKED` | `ANALYZING`, `NEEDS_INFORMATION` |
| `READY_FOR_APPROVAL` | `COMPLETED`, `CHANGES_REQUESTED`, `NEEDS_INFORMATION`, `BLOCKED` |
| `COMPLETED` | Terminal |

A task scoped to `analysis` or `documentation` can also complete from `ANALYZING` or `READY_FOR_REVIEW`. The same completion checks apply to its declared deliverables. Analysis and documentation can define source or review evidence without requiring runtime tests.

## Completion

Completion requires a defined acceptance basis, evidence-backed mandatory criteria, passing required tests when listed, available required evidence, resolved critical findings, and an evidence-backed approval when required. A recorded rejection blocks completion. Evidence references point to artifacts for independent review. The transition check leaves production release readiness `UNVERIFIED`. Production authorization requires a separate human decision and a current release evidence package.

```mermaid
flowchart LR
    NEW --> ANALYZING --> READY_FOR_DESIGN --> READY_FOR_IMPLEMENTATION
    READY_FOR_IMPLEMENTATION --> IMPLEMENTING --> READY_FOR_REVIEW
    READY_FOR_REVIEW --> READY_FOR_TESTING --> TESTING --> READY_FOR_APPROVAL --> COMPLETED
    READY_FOR_REVIEW --> CHANGES_REQUESTED --> IMPLEMENTING
    TESTING --> CHANGES_REQUESTED
    ANALYZING <--> NEEDS_INFORMATION
    READY_FOR_APPROVAL --> BLOCKED --> ANALYZING
    ANALYZING -. verified analysis or documentation only .-> COMPLETED
```

The diagram shows the principal path and common returns. The transition table
above includes all admission and blocking edges.
