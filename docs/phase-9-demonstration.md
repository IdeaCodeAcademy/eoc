# Phase 9 purchase approval ticket demonstration

**Decision pending.** Evaluate standard per-company purchase approval for fictional
ticket `EOC-MCP-DEMO-001`, “Purchase approval based on company threshold”.
Company A requires manager approval at or above 5,000,000 MMK. Company B must
retain its current behavior. No business system was changed.

## Reproduce

Use an isolated Python environment with the optional MCP dependencies pinned in
[pyproject.toml](../pyproject.toml). From the repository root, run the first
command for a synthetic parser fixture or the second for a separately authorized,
clean local Community checkout at the reviewed revision.

```sh
python -B scripts/demonstrate_phase_9.py
python -B scripts/demonstrate_phase_9.py --community "$ODOO_COMMUNITY"
python -B -m unittest -v integration.test_phase_9_ticket
python -B -m unittest discover -s tests -p 'test_phase_9_proposals.py' -v
```

The [driver](../scripts/demonstrate_phase_9.py) starts local fixture peers over
STDIO and prints JSON. It takes no endpoint or credential parameters. Each run
creates and reopens its own temporary project. The source index, workflow,
quality reports and memory are deleted with the project at exit. Repeated runs
have different project and run IDs, timestamps and hashes. The
[observed report](../evaluations/phase-9-demonstration.json) is a historical
summary from the public source run. Its proposed changes cannot be replayed.

| Evidence | Public source run | Default run |
| --- | --- | --- |
| Odoo ticket and model metadata | Local fictional peer | Same fixture |
| GitLab project and revision | Local fictional peer | Same fixture |
| Community source | Clean, sparse public 20.0 checkout at `3cd2912ec1fd23193316157c1fa0001226b5cda0` | Minimal declaration fixture with no revision |
| Workflow, quality, memory | EOC ledgers inside a disposable project | Same isolation |
| Customer runtime, live connectors, human review, AI invocation | NOT RUN | NOT RUN |

The GitLab fixture returns the same revision value as the reviewed Community
pin for this example. Only the public source run checks that revision against
a checkout. Fixture metadata has no authority over local source identity.

## Trace of the public source run

| Step | Observed behavior | Report field |
| --- | --- | --- |
| 1. Initialize | Negotiate MCP and inspect the Odoo peer for ticket and model support. | `initialized` |
| 2. Retrieve | Read the fictional ticket, model sample and GitLab metadata. Fingerprint each untrusted result. | `ticket`, `references` |
| 3. Extract | Match the reviewed ticket shape and split Company A equality and above-threshold behavior from Company B preservation. Flag the lower boundary for clarification. | `criteria` |
| 4. Select analyst | Export the Phase 6 analysis stage for `odoo-business-analyst`. | `workflow.analyst` |
| 5. Select skill | Check `odoo-requirement-analysis` in the exported context. | `workflow.skill` |
| 6. Select rules | Query the Phase 1 catalog for Community 20.0 discovery. | `workflow.rule_ids` |
| 7. Retrieve knowledge | Retrieve purchase approval references from the Phase 2 catalog. | `workflow.knowledge_ids` |
| 8. Discover | Index the authorized source and resolve the purchase setting and approval method. The workflow found 15 candidates. | `discovery`, `workflow.source_candidates` |
| 9. Compare metadata | The Odoo fixture reports three fields also seen in source. Effective permissions and company settings remain unknown. | `runtime_metadata_comparison` |
| 10. Analyze gaps | Persist discovery, gap and impact outputs. All four criteria remain `UNVERIFIED`. | `workflow.gap` |
| 11. Recall | Include one eligible project lesson about the equality case in the design context, consuming 212 estimated units. | `workflow.historical_lesson`, `workflow.design_memory_units` |
| 12. Recommend | Import the fixture architect’s recommendation and pause for a human design decision. | `workflow.recommendation`, `workflow.states` |
| 13. Propose implementation | Check Company A currency, rights and threshold before any configuration. Preserve Company B. | `implementation_proposal` |
| 14. Validate and plan | Read back two saved Phase 7 reports. Source freshness passed. Discovery warned that reuse candidates need review. Runtime tests remain planned. | `quality`, `verification_plan` |
| 15. Draft MR proposal | Describe a possible verification plan for `demo/approval`. No branch or MR exists. | `proposals[0]` |
| 16. Ticket proposal | Draft a review status and summary for the fictional ticket. No ticket update or notification was sent. | `proposals[1]` |

The Phase 6 `feature-development` workflow uses `MANUAL` mode with synthetic
operator outputs for analysis and design. Resubmitting the same intake key
reused the original run. Reopening the store verified seven artifacts and showed
`WAITING_APPROVAL` at design review. The configuration-only plan skipped
implementation. The targeted `STANDARD` quality checks cover source freshness
and reuse only. The sparse checkout yielded 34 index diagnostics. The synthetic
run records `NOT_RUN` for exact source freshness. Neither run qualifies a release.

## What the reviewed source supports

The Community purchase addon exposes a company-specific amount and approval
mode in [company fields](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_company.py#L33-L39)
and [settings](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L12-L45).
The [confirmation path](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L726)
uses an [approval check](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1352)
whose two-step amount comparison is strictly below the converted minimum.
Equality falls outside that exception. Purchase managers have a separate
authorization path. Confirm whether a manager placing an order may also
approve it, and whether the active company, order company and currencies agree.

Before acceptance, obtain an authorized baseline for both companies and verify
ordinary buyers and managers at 4,999,999, 5,000,000 and 5,000,001 MMK. Repeat
with active company changes, both companies selected, foreign currency orders,
rounding, alternate confirmation paths and direct approval attempts. Compare
Company B against its baseline. Consider an extension only for verified gaps.

## Data and approval boundaries

The [proposal schema](../configurations/mcp-proposal.schema.json) covers branch
creation, draft merge requests, review comments, issue status updates and
ticket updates. [Local proposal functions](../eoc/mcp_proposals.py) check exact
change fields, bounded text, source revision, evidence digests, expiry and the
workflow approval stage. The default lifetime is 30 minutes, with a one-day
maximum. The content hash covers the proposal body before the hash and binding
are added. The Phase 6 binding includes the project, run, stage, action,
requirements, plan, revision, tree fingerprint, evidence and target scope.
Assessment rebuilds the binding from local state, compares the supplied current
revision and reads the local approval ledger. These objects carry no execution
authority. Both assessments were pending. Phase 9 always disables external
writes, including after a matching local decision.

Only the reviewed ticket fields drive the fixture mapping. Extra instructions,
changed permissions and altered business text invalidate it. An independently
seeded synthetic lesson exercises the Phase 8 review lifecycle in the temporary
project. A separate, explicitly confirmed fixture capture stores a project
`CANDIDATE` with a fixed summary, a fingerprint of the external reference and
a matching local quality record. Raw ticket text stays out of that memory.
An external observation cannot grant approval or change the knowledge catalog.
