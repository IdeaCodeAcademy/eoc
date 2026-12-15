# Configurations

The root [eoc.yaml](../eoc.yaml) describes the framework version, Odoo target,
language defaults, Phase 0 scope and documentation paths. It uses the
JSON-compatible subset of YAML, so the validator can read it with the Python
standard library.

[eoc.schema.json](eoc.schema.json) defines the required keys and fixed Phase 0
values. The validator supports the JSON Schema keywords used in this file and
fails on other keywords. The schema performs data validation and the validator
also checks that documentation paths resolve to files inside the repository.

This descriptor records the target and the authorization policy. Source access
has to be established independently for each project. Personal paths and
credentials belong outside this file.

Phase 3 source discovery uses a separate [project configuration](../docs/source-engine.md)
with [discovery.schema.json](discovery.schema.json). Use the ignored
`eoc.local.yaml` for absolute authorized source directories. Pass
`--config eoc.local.yaml` explicitly before reading those roots, and keep
index files local to the project.

The Phase 4 [skill schema](skills.schema.json) describes registration and
explicit extension configuration. `python -m eoc skills validate` also checks
graph links, target conflicts and portable files. A project's extensions are
opt-in through [project-scoped configuration](../docs/skill-extensions.md).

Phase 5 adds the [agent](agents.schema.json), [handoff](handoff.schema.json) and
[task status](task-status.schema.json) schemas. Role and status validation use
the standard library. See the [agent specifications](../docs/agent-architecture.md).

Phase 6 defines [workflows](workflow.schema.json), [commands](workflow-commands.schema.json),
[workflow registration](workflow-registry.schema.json), [extensions](workflow-extension.schema.json),
and [portable stage results and artifact metadata](workflow-protocol.schema.json).
