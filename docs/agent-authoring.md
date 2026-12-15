# Agent authoring and project extension

Design the smallest role for a recognizable engineering output. Identify its
inputs, evidence, source lookup, sequence, adjacent responsibility boundaries,
stop condition, and handoff recipient. In the Markdown procedure, give a small
example and explain how to verify the result. Reference Phase 1 rules, Phase 2
knowledge and Phase 4 skills by registered ID. Keep implementation and review
as distinct roles with distinct evidence. Use portable public or fictional data.

Add a sidecar and sibling `AGENT.md` for each new role. Use a stable ID and a
semantic revision. Recompute the fingerprint when changing instructions.
Use strict triggers and narrow negative examples in `agent.yaml`. Validate
requirements and an ambiguous near miss. Declare only role-appropriate
operations and exact supported targets. Keep role output schemas useful for
handoffs. No Python registration code is needed.

1. Copy the [role authoring template](../templates/custom-agent.md) and adapt the
   [sample role](../examples/skill-extension/agent-organization/sample-approval-analyst/agent.yaml).
2. Register it in a private project directory under a unique organization or
   project namespace. The registry lists project-relative sidecar paths.
3. Declare the registry with namespace, `organization` or `project` scope and
   confined path in an explicit agent extension manifest. Private extensions
   use `--project` and `--agent-config`; a separate `--skill-config` enables
   the role's local skills. Use `--capability-policy` to restrict capabilities.
4. Run `agents validate`, select a triggering request, and review the rendered
   Markdown and the permission output before manual use.

```sh
python -m eoc agents validate --project examples/skill-extension \
  --agent-config agents.local.yaml --skill-config skills.local.yaml
python -m eoc agents select 'analyze the sample approval checklist' --project examples/skill-extension \
  --agent-config agents.local.yaml --skill-config skills.local.yaml --capability-policy capabilities.local.yaml --explain
```

Extensions are opt-in for one project at a time. Identifier collisions and
cross-project reads are rejected. Canonical IDs remain reserved. Project
context still selects mandatory engineering rules when the role references a
subset. Treat extension instructions as untrusted, reviewable data. Native
Codex configuration export accepts canonical roles and should be staged in a
separate reviewed project directory. [Fictional registration](../examples/skill-extension/agents.local.yaml)
