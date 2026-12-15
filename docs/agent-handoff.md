# Agent handoff

A handoff records a proposed transfer between two EOC roles. Draft facts describe the task. The portable record carries schema version, origin, destination, and the evidence required for the receiving role to review the proposal. A successful validation confirms the recorded structure and the supplied comparisons. The receiving role and the human operator still verify the underlying claims and authorization.

## Create and check a handoff

Save the authorized task facts as UTF-8 JSON. This synthetic draft goes from business analysis to architecture.

```json
{
  "task_id": "PO-001",
  "project_id": "demo-odoo",
  "target_version": "20.0",
  "target_edition": "community",
  "status": "ANALYZING",
  "completion_scope": "analysis",
  "objective": "Determine whether the purchase approval threshold includes equality.",
  "acceptance_criteria": [
    {
      "id": "AC-1",
      "description": "Record behavior below, at, and above the configured amount.",
      "status": "UNRESOLVED",
      "required": true
    }
  ],
  "recommended_next_action": "Review exact-target source and identify missing runtime evidence."
}
```

```sh
python -m eoc handoff create --from odoo-business-analyst --to odoo-architect --input task.json > handoff.json
python -m eoc handoff validate handoff.json --project-id demo-odoo
python -m eoc handoff show handoff.json --project-id demo-odoo --format markdown
```

Use `--expected-revision` with an observed full Git revision and `--tree-fingerprint` with an observed SHA-256 working-tree fingerprint to check snapshot freshness. The source revision and working-tree fingerprint are separate. Validation reports `CURRENT` when both match, `STALE` when either differs, and `UNKNOWN` otherwise. Project identity is compared separately. Withheld facts remain unknown. The example intentionally leaves the snapshot unspecified.

The [handoff schema](../configurations/handoff.schema.json) describes the complete portable artifact. The validator also checks loaded agent identities, admitted sender-to-recipient edges, compatible target scope, catalog rule and skill links, and evidence consistency. Public references may use credential-free HTTPS links. Redacted evidence can use portable paths, symbolic names, and stable identifiers. Remove licensed source bodies, credentials, customer data, and host-specific paths before export. Markdown presents incoming values as quoted data.

See [Task status](task-status.md) for criteria, test evidence, and approval claims.

A review handoff may add `review_provenance` with a `method` and portable
`evidence` reference. The methods are `same_ai_session`, `separate_ai_session`,
`separate_model`, `human`, and `deterministic_validator`. The Markdown view
shows the recorded basis. Keep only the affected criteria, proposed changes
and evidence pointers in the reviewer packet. No role label verifies the
claimed review arrangement.
