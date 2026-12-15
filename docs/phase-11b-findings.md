# Migration evidence and decision brief

**Recommendation.** Start with an inventory and a feature review. Every measured
Community pair has partial coverage. Each fictional edition route has material
unknowns. Approve no cutover, module removal or transformation from these reports.

## Public scope

The [directional evidence](../evaluations/phase-11b-community.json) records every
reviewed path, one purchase access declaration per release, changes by module,
examples with source lines, graph and review scope. The accompanying
`community-inventory.json` includes each file digest and an ordered symbol inventory.
The receipt binds it by SHA-256. The public source is [Odoo Community](https://github.com/odoo/odoo).
Source files are excluded from the distribution.

| Series | Exact revision | Files | Indexed declarations |
| --- | --- | ---: | ---: |
| 16.0 | `02572729553986a67a54c6e2f2da1afaf45347c7` | 42 | 3,576 |
| 17.0 | `f7ff0230cc4a126350bc4dbd57cf41a5405ed529` | 42 | 3,043 |
| 18.0 | `f89a2778cd3c94da29fcee732ab82eaf2f09a91e` | 42 | 3,482 |
| 19.0 | `dceed838e08cffe12ff944f9188afe8ac15a83d5` | 42 | 3,742 |
| 20.0 | `3cd2912ec1fd23193316157c1fa0001226b5cda0` | 42 | 4,126 |

The following counts cover the seven requested modules. Report totals also include
`web`, `hr_holidays` and eligible Phase 11A facts. A row without a corresponding
declaration in the other sample remains unresolved. No removal is established.

| From → to | Modified | Unchanged | Rename candidates | Unverified | Coverage |
| --- | ---: | ---: | ---: | ---: | --- |
| 19.0 → 20.0 | 763 | 1,547 | 2 | 1,015 | Partial |
| 18.0 → 20.0 | 901 | 1,060 | 2 | 1,539 | Partial |
| 16.0 → 20.0 | 859 | 505 | 1 | 2,632 | Partial |
| 16.0 → 19.0 | 627 | 958 | 0 | 1,952 | Partial |

### 19.0 → 20.0 modified declarations only

| Addon | Manifest | Model | Field | Method | XML | Security |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| purchase | 1 | 0 | 2 | 20 | 17 | 17 |
| sale | 1 | 1 | 4 | 56 | 19 | 22 |
| stock | 1 | 0 | 4 | 35 | 4 | 64 |
| account | 1 | 0 | 12 | 83 | 23 | 88 |
| mrp | 1 | 0 | 8 | 61 | 10 | 44 |
| hr | 1 | 1 | 14 | 50 | 12 | 22 |
| project | 1 | 0 | 6 | 14 | 16 | 27 |

A zero indicates no paired modification in this scope. Review unresolved rows too.
For example, the model inheritance on `sale.order` and the architecture of
`purchase.purchase_order_form` changed. Revalidate custom extensions, parent views,
XPath locations and user-visible actions in an isolated target registry.

In `addons/purchase/models/purchase_order.py` the sampled `purchase.order.amount_total`
declaration at lines 140 → 144 has no recorded change. For `incoterm_id`, lines
154 → 169, the target explicitly declares `_compute_incoterm_id`, stored values
and writable behavior. Check pre-existing terms, manual overrides, missing values
and recomputation on an isolated copy. An omitted source keyword does not prove
a previous effective default. The `button_confirm` body and referenced calls changed
at lines 631 → 714. Review overriding modules and the buyer/manager boundary.
Test the amount immediately below the threshold, exactly at it and immediately
above it, with two companies, different currencies and denied users. No behavior
claim follows from the AST comparison.

### Security incident regression

At line 2 of each sampled Purchase access file, releases 16–19 use
`security/ir.model.access.csv` with `model_id:id`, `group_id:id` and four
`perm_*` columns. The 20.0 sample uses `security/ir.access.csv` with a technical
`model_id`, `group_id/id`, `operation` and `domain`. The sampled row uses `crud`.
The external IDs also differ. Review group grants, company restrictions, file ordering
and the effective domains per operation. The older asset-register fixture triggers a
confirmed static filename incompatibility against the pinned 20.0 loader. Renaming
a file alone cannot validate permissions. Use the [defensive checks](phase-11a-quality.md)
and reproduce grants and denials independently.

## Synthetic Enterprise transition

The [fictional scenarios](../evaluations/phase-11b-transition.json) cover 16E → 20C,
16E → 19C and 19E → 20C. All use the same eight workloads. The private dependencies
`fiction_review`, `fiction_statements`, `fiction_bridge` and `fiction_theme` are invented.
No Enterprise source was available. Matching a public declaration creates a lead for review.
Neither parity nor licensing is inferred.

| 16E → 20C feature | Evidence or gap | Required decision |
| --- | --- | --- |
| Purchase threshold | `res.config.settings.po_double_validation_amount` matched | Verify workflow, equality, conversion date, company and approver scope |
| Second purchase review | `purchase.order.button_confirm` matched | Verify segregation, delegated authority and retained history. Investigate `purchase_tier_validation` separately |
| Leave approval | `hr.leave.action_approve` matched | Validate delegation, calendars and balances |
| Inventory printout | Retirement requested for review | Inventory users, archive PDFs and confirm downstream replacements before any retirement |
| Accounting statements | Partial `account.move` match | Reconcile openings, movements and balances per company and currency. Investigate `account_financial_report` separately |
| External integration | Unverified bridge and external client | Define contract, retry, duplicate, replay and external key tests |
| Asset register | Historical controlled fixture | Preserve state transitions and company ownership. Resolve the static access blocker first |
| Custom access | Unverified | Demonstrate grants and denials under every company combination |
| Website | Private theme assumption | Review templates, translations, assets and visual regressions |

Both OCA names remain unverified leads. Retirement is disabled for every row.
No verified custom implementation is available to replace a missing private component.

### Dependency and data decisions

The graph has 15 unresolved manifest dependencies including the four fictional
names and 11 unsampled dependencies such as `base`. None is a proven removal.
All eight scoped modules are blocked directly or transitively. No dependency-ready
parallel port wave is justified. Functional interviews and inventory review can proceed.
The full Mermaid and JSON exports include reverse impact, blockers and external requirements.

```mermaid
flowchart LR
  demo_access --> example_asset --> base
  demo_buy --> purchase --> account
  demo_buy --> fiction_review
  demo_leave --> fiction_review
  demo_leave --> hr_holidays
  demo_stock --> stock
  demo_ledger --> account
  demo_ledger --> fiction_statements
  demo_sync --> fiction_bridge
  demo_sync --> base
  demo_site --> web
  demo_site --> fiction_theme
```

The 16E → 20C report contains 691 mapping proposals across the sampled declarations
and customizations. Review uncertain matches, stored computed values, selection
keys, related records, XML IDs, archived documents and attachments before defining
transformations. The synthetic controls have three rows on each side. Duplicate A
and missing archived B result in East MMK 10,000,000 instead of 5,000,000 and
a missing West MMK 200,000. West USD 200 still agrees. Reject the comparison and
require finance and process-owner reconciliation. No database writes were attempted.

All eight modules have **critical preservation review risk with low confidence**.
Potentially stored fields without verified destinations activate the loss floor.
This is a precaution, and no observed data loss is claimed. The illustrative effort
range is **15 / 41 / 102 person-days** at eight hours per person-day. All three
scenarios have identical illustrative ranges because incomplete evidence keeps
every effort category under review for the same eight modules. The estimates do
not rank routes or predict elapsed time. Collect company rates, real volumes,
test coverage and rehearsal results before budgeting.

### Path comparison and work sequence

| Path | 16E → 20C example | Decision gate |
| --- | --- | --- |
| A | 16E → 20E → 20C | Establish entitlement, intermediate target and version tests before the edition change |
| B | 16E → 16C → 20C | Establish earlier replacement and data parity, then repeat target compatibility checks |
| C | 16E → 20C | Prove all mappings and complete restoration together before accepting combined outage risk |

The same two staged approaches and one combined proposal are evaluated for each
pair. Investigate A and B first for separable testing and restore points. C remains
unverified. The [vendor scope](phase-11b-guide.md#release-boundary) excludes the
edition switch. No path has verified service eligibility or end-to-end tooling.

The 21 work packages span 14 stages, including one adaptation package for each
custom module. Begin with inventory, functional review, classification and
dependency resolution. Require a prepared target and baseline checks before any
adaptation. Plan mappings, integration checks, regression, UAT, cutover and restore
criteria, followed by verification. Work packages and handoffs are proposals.
No agent, service or runtime was instructed to execute them.
