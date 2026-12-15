# Phase 9 local MCP services

[EOC services](../eoc/mcp_services.py) expose 43 read-only tools. The
[dispatcher](../eoc/mcp_dispatch.py) also handles four
[connector tools](phase-9-connectors.md). The active project, target, source
configuration, agent, revision pin, capability grants and tool profile come
from the [trusted host](../eoc/mcp_policy.py). A caller cannot select a project
or provide a path, shell command, source configuration, approval or role in
tool arguments.

Use `tools/list` to discover the profile on the current connection. The response
contains input and output schemas and EOC metadata under `_meta.eoc`. The server
checks permissions on each invocation. Plan and selection results never invoke
an AI model. These services cannot scan sources, start workflows, exercise
approvals, run tests or create memory records.

## Read catalog

The table lists complete tool names. Rows marked “page” accept `offset`
from 0 to 10,000 and `limit` from 1 to 100. The server returns at most the
host limit, with a request default of 10. Use `next_offset` until null.
`items` contains the current page, `total` the matching count in the bounded
result set. Reissue a more specific query if the offset ceiling or byte budget
is reached. Other tools return one bounded document. Queries accept up to
512 characters, including Myanmar. IDs are short ASCII names, never paths.
All tools require an effective profile and the operator's knowledge grant.
Additional capabilities appear in the last column.

| Tool | Arguments and evidence | Additional grant |
| --- | --- | --- |
| `eoc_project_status` | No arguments. Project fingerprint and configured target | None |
| `eoc_project_capabilities` | No arguments. Active profile, role and grants | None |
| `eoc_project_detect` | No arguments. Authorized roots, conflicts and missing source metadata | `source_read` |
| `eoc_rules_list` | Page of applicable rules | None |
| `eoc_rules_search` | `query`. Literal match, page | None |
| `eoc_rules_select` | Optional `task` and `query`. Mandatory rules survive query filtering, page | None |
| `eoc_rules_show` | `id`. Applicable rule content | None |
| `eoc_knowledge_search` | `query`. Ranked evidence references, page | None |
| `eoc_knowledge_show` | `id`. Document with freshness and verification status | None |
| `eoc_knowledge_related` | `id`. Incoming and outgoing references | None |
| `eoc_knowledge_coverage` | Topic coverage, page | None |
| `eoc_source_status` | No arguments. Existing index and scope status | `source_read` |
| `eoc_source_modules` | Static module declarations, page | `source_read` |
| `eoc_source_model` | `model`. Declarations and contributors, page | `source_read` |
| `eoc_source_field` | `model` and `field`. Declaration metadata, page | `source_read` |
| `eoc_source_method` | `model` and `method`. Declaration metadata, page | `source_read` |
| `eoc_source_overrides` | `model` and `method`. Potential overrides, page | `source_read` |
| `eoc_source_views` | `model`. Indexed view references, page | `source_read` |
| `eoc_source_dependencies` | `module`. Direct dependencies, missing names and cycle evidence, page | `source_read` |
| `eoc_discover` | `query`. Knowledge and a page of optional static candidates | Both source grants for static evidence |
| `eoc_gap_analyze` | `query` and optional `criteria` array of 1–5 strings. Up to three references per criterion category | `source_read` and `source_discovery` |
| `eoc_impact_analyze` | `query` as an exact graph key such as `model:purchase.order`. Direct and indirect effects, page | `source_read` and `source_discovery` |
| `eoc_skills_list` | Compatible procedures, page | None |
| `eoc_skills_select` | `query` and optional `task`. Primary and supporting procedures | None |
| `eoc_skills_show` | `id`. Procedure by registered name or ID | None |
| `eoc_agents_list` | Compatible roles, page | None |
| `eoc_agents_select` | `query` and optional `task`. Role recommendation or clarification | None |
| `eoc_agents_plan` | `query` and optional `task`. Handoff plan | None |
| `eoc_agents_show` | `id`. Registered role definition | None |
| `eoc_context_build` | `query` and optional `task`, `budget`, `include_memory`, `include_source`, `include_skills` | Both source grants for source, `memory_read` for memory |
| `eoc_workflow_list` | Workflow definitions, page | None |
| `eoc_workflow_show` | `id`. Canonical workflow definition | None |
| `eoc_workflow_plan` | `query` and optional `workflow` ID. Proposed stages | None |
| `eoc_workflow_status` | `id` of a persisted run. Verified state and stages | `workflow_read` |
| `eoc_workflow_report` | Run `id`. State and bounded recent artifact metadata | `workflow_read` |
| `eoc_quality_status` | No arguments. Latest saved quality summary | `quality_read` |
| `eoc_quality_report` | Report fingerprint as `id`. Historical findings, page | `quality_read`, plus `source_read` for locations |
| `eoc_quality_explain` | Gate `id`. Registered gate definition | `quality_read` |
| `eoc_memory_search` | `query`. Current, approved and applicable lessons, page | `memory_read` |
| `eoc_memory_show` | Memory `id`. One eligible lesson | `memory_read` |
| `eoc_memory_candidates` | Candidate and pending review metadata, page | `memory_review` and `memory_read` |
| `eoc_test_status` | Runner request `id`. Recorded operator state | `test_read` |
| `eoc_test_results` | Runner request `id`. Verified result digest, checks and test counts | `test_read` |

`task` selects one of `backend`, `frontend`, `performance`, `migration`,
`review`, `integration`, `documentation` and `discovery`. The rule and context
tools use `backend` by default. A context budget of 1–24,000 estimated units
defaults to 8,000. All inclusion flags default to false. If mandatory content
does not fit, inspect the context status and increase the budget within policy.

## Reading a result

For an English or Myanmar discovery request, pass either object as the
arguments of `eoc_discover`.

```json
{"query":"purchase approval","limit":3}
```

```json
{"query":"ဝယ်ယူမှု အတည်ပြုချက်","limit":3}
```

Inspect `ok` and `code` before using `data`. The envelope includes the project
fingerprint, tool, a SHA-256 evidence digest and the `UNTRUSTED_DATA` label.
A digest supports comparison across observations. It grants no permission.
Use `knowledge` even if the static `items` page is empty. Retrieval works from
the catalog alone when source grants or the index are absent. Unavailable
source coverage cannot establish a feature gap. With both grants and a
current index, compare static declarations and source evidence against the
business criteria. Runtime permissions, active companies, installed addons
and model resolution still require authorized runtime evidence.

For `MISSING_EVIDENCE`, confirm the scope and identifier and prepare any
required private ledger separately. For `STALE_EVIDENCE`, review target,
revision and changed files before refreshing evidence through a separately
authorized local operation. For `RESULT_TOO_LARGE`, reduce page size or
narrow the request. Other failures include `VALIDATION_FAILED`,
`MISSING_CONFIGURATION`, `PERMISSION_DENIED`, `UNSUPPORTED_CAPABILITY`,
`APPROVAL_REQUIRED`, `CONNECTOR_UNAVAILABLE`, `TIMEOUT` and `INTERNAL_ERROR`.
Inspect the host locally. Error details never include a private traceback.

## Evidence boundaries

- Read the project index only after checking its identity and freshness.
  When pinned, the observed Community source must be clean and match the
  configured revision. No raw addon bodies are returned. With large indexes,
  full feature or graph analysis can still be expensive. Timeouts bound the
  wait, and an already running read may finish in the worker.
- Phase 6 run reads check artifact integrity, active claims, approval
  bindings and observed file hashes. A workflow definition ID differs from
  a persisted run ID. Phase 7 reports describe historical observations.
  Runner reads reuse an existing shared lock and a read-only SQLite
  connection. A result lookup rechecks scope and authorization.
- Phase 8 reads use the active project, target and host agent. Organization
  memory needs both local sharing policy and `organization_memory: true` in
  the trusted MCP server settings. Linked quality, workflow and runner
  evidence needs the corresponding read grants. Project and source file
  references need source access. Hook and checkpoint memory evidence is
  excluded. Neither private drafts nor connector records can be used as
  approved guidance. Context recall needs an explicit request even if a
  project uses automatic CLI recall.
- Review the [offline scenarios](../tests/test_phase_9_services.py) and
  [local measurements](phase-9-performance.md) for reproducible examples.
  The [ticket demonstration](phase-9-demonstration.md) separates connector
  observations, learning candidates and human approval.
