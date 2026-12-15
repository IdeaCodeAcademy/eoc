# Model Context Protocol

Start with the [quick start and CLI](../docs/phase-9-operations.md). EOC includes a local [server and client](../docs/phase-9-architecture.md), [provider mappings](../docs/phase-9-connectors.md) and [platform guidance](../docs/phase-9-platforms.md). The local SDK dependency is optional. All external connections start disabled.

## Tool catalog

The [complete JSON catalog](catalog.json) contains the descriptions, input and output schemas, annotations and EOC access metadata for 47 tools under a reference profile with fixture mappings. The [local service table](../docs/phase-9-services.md) covers 43 tools, arguments, pagination and evidence requirements. Four additional tools use the connector manager.

| Tool | Inputs | Required grant and result |
| --- | --- | --- |
| `eoc_connector_list` | Empty object | `connector_read` returns local registrations |
| `eoc_connector_status` | `name` | `connector_read` returns configuration status |
| `eoc_connector_capabilities` | `name` | `external_read` opens an enabled peer and filters advertised operations |
| `eoc_ticket_read` | `name`, `ticket_id` | `external_read` retrieves selected fields of an explicitly permitted Odoo ticket |

Use `python -B scripts/mcp_catalog.py --check` to compare the snapshot with code. Regenerate through `python -B scripts/mcp_catalog.py > mcp/catalog.json` after review. No live connection is opened. For the active view use `python -m eoc mcp tools list --explain`. A client sees only the intersection of its host grants, profile and connector prerequisites.

## Resource catalog

| Resource or template | Resolution |
| --- | --- |
| `eoc://project/status` | Project fingerprint, target and configured pin |
| `eoc://rules/{id}` | Rule ID |
| `eoc://knowledge/{id}` | Knowledge document ID |
| `eoc://skills/{id}` | Registered skill name or ID |
| `eoc://agents/{id}` | Registered role name or ID |
| `eoc://workflows/{id}` | Workflow definition ID |
| `eoc://quality/{id}` | Report fingerprint, first bounded page of historical findings |
| `eoc://memory/{id}` | Current eligible memory ID in the granted project and sharing scope |

`resources/list` returns the fixed URI when permitted. `resources/templates/list` returns the enabled patterns. `resources/read` supplies an application/json envelope. IDs are 1–128 characters, start with an ASCII letter, digit or underscore and otherwise allow those characters, dots and hyphens. File paths, arbitrary queries and alternate project selectors are rejected. For later quality pages use `eoc_quality_report`.

## Prompt catalog

`prompts/list` requires the context tool. `prompts/get` takes the exact name and a single required `query` string of up to 512 characters. For example, use `{"query":"Does purchase approval apply at equality?"}` or `{"query":"ဝယ်ယူမှု အတည်ပြုချက်ကို ငွေပမာဏအလိုက် စစ်ဆေးပါ"}`. Each response separates the task instruction from untrusted input and scoped context. No model is invoked. The context builder selects relevant skills, observes the operator's agent binding and uses a 16,000-unit budget. Use the role tools first for explicit role selection.

| Name | Intended review |
| --- | --- |
| `requirement_analysis` | Confirmed criteria, assumptions and open questions |
| `feature_discovery` | Standard features and configuration |
| `gap_analysis` | Criteria, evidence and gaps |
| `module_design` | Extension points and design approval |
| `backend_development` | ORM plan and tests |
| `frontend_development` | View, accessibility and browser checks |
| `code_review` | Regressions, permissions and test gaps |
| `bug_investigation` | Reproduction and diagnostic plan |
| `performance_analysis` | Baseline and regression workload |
| `migration_planning` | Revisions, data risks and rollback |
| `test_planning` | Boundaries, ordinary users and multiple companies |
| `release_readiness` | Missing evidence and human review |
| `lesson_retrieval` | Historical lessons, requires `memory_read` and current scoped evidence |

Use the [manual context fallback](../docs/phase-9-platforms.md) where the host does not surface prompts or resources.
