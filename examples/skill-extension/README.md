# Fictional skill extension project

The `sample` organization shares a checklist-review procedure. The `demo`
project adds an approval notes procedure that refers to that checklist. These
are fictional local registration examples with no customer source or data.

```sh
python -m eoc skills validate --project examples/skill-extension --skill-config skills.local.yaml
python -m eoc skills select 'review sample approval checklist' --task review \
    --project examples/skill-extension --skill-config skills.local.yaml --explain
python -m eoc skills dependencies demo-approval-notes --project examples/skill-extension \
    --skill-config skills.local.yaml
```

The [extension guide](../../docs/skill-extensions.md) explains registration,
namespace boundaries and overrides. Skill procedures are still subordinate
to applicable engineering rules and project permissions.

## Fictional agent extension

The same project can register [two Phase 5 roles](agents.local.yaml). The
organization analyst uses `sample-review-checklist` and can hand its
criterion table to `demo-approval-reviewer`, which uses `demo-approval-notes`.
These roles inherit engineering constraints and use a restrictive capability
configuration. The [authoring guide](../../docs/agent-authoring.md) gives
commands, the namespace contract and the safe sharing boundary.
