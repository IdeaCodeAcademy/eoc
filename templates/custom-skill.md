# Custom skill authoring template

Copy this structure into `<skill-name>/SKILL.md`. Replace the synthetic names
and inputs, then register the result in an explicit project extension. Keep
this template separate from the canonical catalog.

```markdown
---
name: sample-review-approval
description: "Compare a fictional team's approval checklist against an agreed project requirement."
---

# Review a sample approval checklist

## Purpose and inputs

Use when reviewing an approval checklist. Obtain the target Odoo series and
edition, the approved checklist revision, actors, and the user's authorized
source scope. Refer a new workflow design to `odoo-functional-analysis`.

## Procedure

1. Write one testable criterion per checklist row and record actor and state.
2. Record the relevant source identifier and revision for each verified row.
3. Check below, equal and above threshold for a buyer and a manager in a
   disposable fixture. Treat missing test access as an open limitation.

## Output and verification

Return a criterion table with the observed state and evidence. Use `EOC-AI-001`
for source review. Keep proposed and executed tests distinct. Stop a row when
its prerequisite evidence is missing and describe what would resolve it.
```

Put compatibility,
triggers, references and capabilities in the [registry](../skills/README.md).
