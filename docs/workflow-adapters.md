# Workflow execution adapters

| Adapter | Scope | Recorded result |
| --- | --- | --- |
| Local deterministic | Allowlisted Phase 1–5 reads and EOC artifact generation | `DETERMINISTIC`. Source checks use a current authorized index. |
| Manual ChatGPT | Export phase-specific role context and accept a portable operator-supplied result | `MANUAL_PACKAGE` while waiting. `MANUAL_PROVIDED` after validating stage identity and output shape. |
| Synthetic | Run fixture scenarios in `DRY_RUN` | `SIMULATED`. Model and runtime verification remain `NOT RUN`. |
| Native Codex | Inspect installed CLI version and authentication metadata in an isolated directory | `BLOCKED` in this workflow. Hosted invocation and applied changes remain `NOT RUN`. |

The deterministic registry dispatches rule selection, knowledge search, source indexing and discovery, static model tracing, gap evidence, impact analysis, skills and role selection, context generation, handoff validation, and an evidence summary. Source indexing requires an explicit project source configuration and both source reading and discovery capabilities. It updates the private Phase 3 index. The engine separately checks permissions, approvals, prerequisites, retry policy, and run boundaries.

## Manual ChatGPT

Export the waiting stage package and share the redacted context in an authorized ChatGPT session. The format returned to EOC is an object with `schema_version`, the four identity fields supplied in the package, `outputs`, and `evidence`. The identity binds the exact project, run, stage, and input hash. The `outputs` keys must match the package's output contract. Each evidence entry identifies a portable artifact with `reference` and can add a short `description`.

```json
{
  "schema_version": 1,
  "project_id": "example-project",
  "run_id": "run-example",
  "stage_id": "analyze",
  "input_hash": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "outputs": {
    "requirements": "Record buyer and manager behavior below, at and above the threshold."
  },
  "evidence": [
    {
      "reference": "criteria/approval.md",
      "description": "Proposed synthetic acceptance criteria"
    }
  ]
}
```

Use the actual package identity and output keys. The operator validates the evidence independently before treating a test, approval, or deployment claim as observed. Predecessor references carry artifact hashes. When an admitted predecessor handoff is available, the next package includes its context as untrusted data. Phase 5 retains mandatory rules and skills within the stage budget. If required content exceeds the budget, the adapter returns `CONTEXT_OVERFLOW` without a partial prompt.

## Native Codex metadata

The isolated metadata probe observed Codex CLI `0.166.0`. Its help advertised non-interactive execution with read-only sandbox configuration, JSONL, an output schema, ephemeral sessions and a user-configuration override. The local authentication check reported ChatGPT login. The probe ran three fixed metadata commands and recorded no credential material. [Official Codex non-interactive guide](https://learn.chatgpt.com/docs/non-interactive-mode) · [Authentication documentation](https://learn.chatgpt.com/docs/auth) · [CLI reference](https://learn.chatgpt.com/docs/developer-commands?surface=cli)

The workflow has no separately authorized native model invocation capability. A native adapter request is recorded as blocked, with no model turn, returned agent response, validated provider result, or applied workspace changes.
