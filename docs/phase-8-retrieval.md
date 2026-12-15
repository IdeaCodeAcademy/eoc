# Retrieving project memory

Use the [memory store](../memory/README.md) in an authorized project. Confirm the target and inspect source evidence before acting on a historical claim. Search uses local lexical indexes and curated aliases. It runs offline without a provider account or semantic model.

## Find evidence

```sh
python -m eoc memory search "purchase approval" --project "$PROJECT" --version 20.0 --edition community --explain
python -m eoc memory search "ဝယ်ယူမှု အတည်ပြုချက်" --project "$PROJECT" --version 20.0 --edition community
python -m eoc memory search "ir.access.csv" --project "$PROJECT" --model ir.access --explain
python -m eoc memory search --project "$PROJECT" --id "$MEMORY_ID" --explain
python -m eoc memory search --project "$PROJECT" --agent odoo-architect --task backend --stage design
```

The authenticated operator supplies the project root and applicable role, task ID or session ID. The CLI relies on the local operating system and operator to establish identity. A record cannot grant membership. The store restricts the accessible scopes before ranking. An explicit ID still requires an active, verified, current and compatible record. A request for an inaccessible ID reveals no result or exclusion. Use the review queues to inspect an authorized candidate.

Each match includes the ID, summary, reasons, evidence, freshness and supported targets. `MATCH` requires both a requested series and edition. `TARGET_INCOMPLETE` warns that at least one dimension remains unconstrained. The context builder always supplies both. Use `--explain` for the reasons scoped candidates were rejected or fell outside the result count. It does not inventory unrelated history.

- `--type` and `--scope` narrow record identity. `--module`, `--model`, `--field`, `--method`, `--skill`, `--gate`, `--rule`, `--path`, `--source` and `--error-signature` apply exact filters. Source filters accept an evidence origin, source name, revision or reference path.
- `--agent` establishes the role scope. Agent, task type and stage tags affect ranking. `--task-id` and `--session-id` select private namespaces. Task type and stage names cannot authorize access.
- Supply `--source-config` for source-bound records and `--revision` when an operator has observed a specific pin. A changed reference or missing required proof prevents reuse.
- Use the stable diagnostic digest for an error lookup. Agent context also normalizes `--error` input such as `ValueError: Invalid manifest record id 72`. Check the returned evidence, module and exception against current source before testing any correction. Do not paste raw logs or credentials.

The [retriever](../eoc/memory_search.py) applies Unicode normalization, case folding and token matching. It expands aliases such as `PO approval` and `ဝယ်ယူမှု အတည်ပြုချက်` to `purchase approval`. This is a limited vocabulary. A term can match a component of a qualified name. For example, use `--model purchase.order` to require the exact model. Search for either access filename retrieves possible historical references. Only verified source can establish a valid filename for the chosen pin.

Exact memory IDs and error signatures carry the greatest weight. Identifier, record alias, phrase and term overlap determine topical relevance. Applicability, role, selected skill, task, stage, locality and verified evidence refine ordering. A role preference alone cannot admit an unrelated text result. Ties go to the most recently updated record, then to the lexicographically first ID. FTS5 and the fallback index feed the same scorer. An occurrence count does not prove that a resolution worked.

## Agent mapping

These preferences apply to relevant, eligible records in the [18 registered roles](../agents/registry.yaml). Every role can also receive a permitted, topic-matched engineering lesson. The mapping changes ranking only. Local extensions receive no default type preference.

| Role | Preferred memory types |
| --- | --- |
| `odoo-architect` | `architecture_decision`, `rejected_approach`, `migration_lesson` |
| `odoo-backend-developer` | `verified_solution`, `error_pattern`, `project_memory`, `architecture_decision` |
| `odoo-business-analyst` | `business_rule`, `architecture_decision`, `project_memory` |
| `odoo-code-reviewer` | `review_finding`, `regression_case`, `architecture_decision` |
| `odoo-debugger` | `error_pattern`, `verified_solution`, `regression_case` |
| `odoo-devops-engineer` | `engineering_lesson`, `error_pattern`, `performance_finding` |
| `odoo-documentation-writer` | `project_memory`, `developer_preference`, `business_rule` |
| `odoo-frontend-developer` | `verified_solution`, `project_memory`, `error_pattern` |
| `odoo-functional-consultant` | `business_rule`, `architecture_decision`, `project_memory` |
| `odoo-gap-analyst` | `architecture_decision`, `business_rule`, `rejected_approach` |
| `odoo-integration-engineer` | `architecture_decision`, `error_pattern`, `verified_solution` |
| `odoo-migration-engineer` | `migration_lesson`, `error_pattern`, `architecture_decision` |
| `odoo-performance-engineer` | `performance_finding`, `verified_solution`, `regression_case` |
| `odoo-qa-engineer` | `regression_case`, `error_pattern`, `review_finding` |
| `odoo-release-manager` | `regression_case`, `review_finding`, `migration_lesson` |
| `odoo-report-developer` | `verified_solution`, `business_rule`, `error_pattern` |
| `odoo-security-reviewer` | `review_finding`, `regression_case`, `rejected_approach` |
| `odoo-source-researcher` | `migration_lesson`, `engineering_lesson`, `architecture_decision` |

## Build a bounded context

```sh
python -m eoc context build --project "$PROJECT" --agent odoo-backend-developer --task backend --query "Create a purchase approval extension" --version 20.0 --edition community --include-source --include-skills --include-memory --memory-limit 3 --memory-budget 1000 --budget 8000
```

Add `--config eoc.local.yaml` when that file defines authorized source roots. The context CLI defaults to 20.0 Community. Confirm both values for the project. Use repeatable `--memory-id` to restrict recall to specified records. `--include-memory` enables automatic relevance selection for one invocation. With either flag, the CLI uses the current directory when no project is given.

For persistent opt-in, a local operator can place the following JSON in the project's private `.eoc/recall.json`. It applies to contexts with an explicit project, including the [workflow adapter](../eoc/workflow_adapters.py). Keep the file owner-controlled, outside version control and free of symbolic links.

```json
{"enabled": true, "limit": 3, "budget": 1000}
```

The defaults are three entries and 1,000 supplementary units. Accepted ranges are 1–20 entries and 0–100,000 units. CLI options override those defaults. Setting `enabled` to false disables automatic lookup. A trusted operator can still ask explicitly. A workflow task cannot turn retrieval on. For an agent, `knowledge_read` must be effective and the host must authorize it. Project and source file verification require effective `source_read`. Only a matching project and target can contribute a linked Phase 7 quality result. Its status is historical. It cannot satisfy a new quality gate.

The builder completes the existing context first. It checks each optional summary and exclusion against the remaining capacity and supplementary limit, deduplicates equal summaries of the same type, and measures the full rendered packet after counter changes. Memory is indented JSON data in text and Markdown and a separate object in JSON. Keep that data separate from instructions. The workflow stage contract stays last. Mandatory rules, source evidence and approval requirements retain their existing priority.

The `memory` panel reports reasons, references, selected and excluded items, omitted exclusion count, incremental units and remaining context budget. A small context may fit the summary of exclusions only. When the entire panel is omitted, the CLI writes a bounded diagnostic to standard error and the workflow returns `memory_report` alongside the context. Python callers may pass an empty `memory_report` dictionary to `build_context` to collect the same diagnostics. The model-facing budget excludes this side report.

A genuine mandatory overflow returns `OVERFLOW` before retrieval and becomes `CONTEXT_OVERFLOW` in a workflow. A missing index yields `UNINITIALIZED`. An unreadable store yields `UNAVAILABLE`. Neither supplies remembered evidence. The [purchase replay and cost measurements](phase-8-performance.md) show how these budget rules affect the 7,984-unit design packet.
