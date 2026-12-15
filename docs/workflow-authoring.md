# Author a project workflow

The workflow registry points at versioned JSON-compatible YAML definitions.
The workflow and command catalogs are checked against the canonical agent and
skill names. The [workflow schema](../configurations/workflow.schema.json)
records the stage structure, the [command schema](../configurations/workflow-commands.schema.json)
records command aliases, and the [extension schema](../configurations/workflow-extension.schema.json)
describes the project-local manifest.

1. Select a concise objective and terminal outcomes. Start from the
   [workflow template](../templates/custom-workflow.md).
2. Define each stage as `agent`, `local` or `approval`. Name explicit
   prerequisites, output keys, required capabilities and bounded retry behavior.
   Use registered Odoo agents and skills. Put a human approval between an
   accepted design and a downstream change proposal where the task requires it.
3. Use a `when` object containing supported boolean branch conditions. Explicitly
   reviewed standard fit and configuration-only flags may skip code proposal
   stages. Keep QA and release evidence where applicable. Conditions are data
   predicates evaluated at planning time.
4. Register a namespaced custom ID in a project extension manifest with
   `--workflow-config`. A project extension can reference its explicitly
   enabled agent and skill extensions. It cannot replace canonical names.
5. Validate, plan a small fixture, and run the admitted stages in a temporary
   project. Check expected good and denied paths before using a real project.

```sh
python -m eoc workflows validate --project examples/workflow-extension --workflow-config workflows.local.yaml
python -m eoc workflows plan 'review the fictional configuration decision' --workflow sample-configuration-review \
  --project examples/workflow-extension --workflow-config workflows.local.yaml
```

Keep input facts and approvals separate. Record `relevant_files` for
approved project-relative evidence. An optional `file_scopes` object can
associate known local files with a stage, allowing the engine to invalidate
only that stage and its dependents. Paths outside project scope and external
side effects are excluded from this mechanism.
