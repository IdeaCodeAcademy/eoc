# Agent CLI and routing

Run from the EOC checkout. Agent routing uses offline bounded lexical ranking
with curated English and Myanmar phrases. Exact role selection still checks the
scope, permissions and compatible required skills. Scores, supporting roles,
next role candidates, exclusions, missing evidence and a clarification are
available in JSON, or in text with `--explain`. A route never means an agent ran.

```sh
python -m eoc agents list
python -m eoc agents validate
python -m eoc agents show odoo-business-analyst
python -m eoc agents search 'review'
python -m eoc agents select 'Create a purchase approval requirement' --explain
python -m eoc agents select 'Investigate a slow inventory report' --task performance --format json
python -m eoc agents skills odoo-backend-developer
python -m eoc agents capabilities odoo-backend-developer
python -m eoc agents coverage
python -m eoc agents export --format json
```

`--agent` selects an exact role. `--team`, `--task`, `--stage`, `--version`,
`--edition`, `--model`, `--module`, `--file`, `--changed-file`, `--error`, and
`--skill` add applicable signals. Keep file paths repository-relative and
sanitize errors in advance. Add `--include-source --project ... --config ...`
for current, authorized static declarations. For agents with missing evidence
or tools, the output can be `GUIDE_ONLY`. Ambiguous input has no primary.

## Team plan and handoff data

```sh
python -m eoc agents plan 'Implement multi-level purchase approval' \
  --input examples/phase-5-task.yaml --format json
python -m eoc handoff create --from odoo-business-analyst --to odoo-architect \
  --input examples/phase-5-task.yaml > /tmp/eoc-handoff.json
python -m eoc handoff validate /tmp/eoc-handoff.json --project-id sample-approval
python -m eoc handoff show /tmp/eoc-handoff.json --format markdown
python -m eoc task transition NEW ANALYZING --input examples/phase-5-task.yaml
```

A team plan includes compatible roles and explicit dependency stages. When a
transition is outside the declared handoff targets it remains an operator
handoff. With task data, compatible edges carry draft handoff objects. No role
has executed or approved a stage. `--project-id`, `--expected-revision`, and
`--tree-fingerprint` compare explicit observations during handoff validation.
See [task statuses](task-status.md) and [handoffs](agent-handoff.md).

## Single-role context

```sh
python -m eoc context build --agent odoo-backend-developer --task backend \
  --query 'Add a computed field to purchase.order' --version 20.0 --edition community \
  --include-source --project "$PROJECT" --config eoc.local.yaml --include-skills --budget 8000
```

Use `--agent auto` for recommendations and `--profile minimal|balanced|comprehensive`
for an explicit context profile. Without an override the selected role supplies
its default. `--objective` and repeatable `--criterion ID=DESCRIPTION` add scoped
facts. Use `--handoff` for a project-relative reviewed artifact with observed
`--project-id` and any recorded provenance checks. Use a matching recipient.

Exit 0 means the read or plan result was produced, including a clarification
where needed. Exit 1 indicates catalog, handoff or task validation failure.
Exit 2 indicates invalid CLI arguments. Exit 3 indicates `OVERFLOW`. Exit 4
means a proposed capability operation was rejected. No exit code implies a
host executed the role. Choose the [ChatGPT](../adapters/chatgpt/README.md) or
[Codex](../adapters/codex/README.md) guide for manual use.
