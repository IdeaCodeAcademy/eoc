# Reviewing a migration plan

Phase 11B compares two static snapshots from the same authorized project. It
proposes review work. It never installs an addon, calls a service, changes a
database or authorizes retirement, cutover or production access.

## Define the scope

Add `options` under `migration` in the project's `migration.yaml`. This
synthetic fragment uses fictional symbols and illustrative rates. Keep the
file and reports private. Use business labels only, without credentials,
service URLs, personal details, source text or production records.

```json
{
  "options": {
    "modules": ["example_review"],
    "features": [
      {
        "module": "example_review",
        "name": "Second approval",
        "purpose": "Review a high-value order",
        "model": "example.order",
        "method": "check_second_review",
        "target_module": "example_core",
        "target_model": "example.order",
        "target_method": "request_review",
        "oca_module": "example_community_review",
        "enterprise_module": "example_private_review",
        "stored": true
      },
      {
        "module": "example_review",
        "name": "Review threshold",
        "configuration": "example_threshold"
      }
    ],
    "services": {"example_review": ["Example notification service"]},
    "criticality": {"example_review": "HIGH"},
    "risk_policy": {"security": "CRITICAL"},
    "effort": {
      "unit": "person_days",
      "hours_per_day": 8,
      "hours_per_point": 4,
      "team_capacity": 32,
      "rates": {"backend": [2, 6, 16]}
    }
  }
}
```

All six option keys are optional. Unknown keys fail validation. Each feature
needs a technical module and a unique name inside it. Up to 500 are accepted.
Use `model` with either `field` or `method` to scope a source member. Choose
a single `target_field` or `target_method` with `target_model`, defaulting to
`model`. A `configuration` search targets a settings field instead. The
optional `service` label adds one external review item. Setting `retire` to
`true` requests a retirement review. A missing source member leaves the
classification unverified.

## Dependency order

`dependencies.roots` contains the selected modules plus modules named by
features. With no module list, the default is source custom addons, falling
back to the source inventory. These are candidates for assessment. Review
the installed module inventory and narrow the list before estimating a real
project. Snapshot comparisons can still contain rows outside this work scope.

The graph keeps source and target manifests separate. For a carried custom
addon it follows the source manifest. For other nodes it uses the target
manifest where available. `direct` points to prerequisites and `reverse`
to dependants. `transitive` gives each root's closure. `impact` also checks
source dependants outside the selection before a retirement decision.
`origins` records Community, Enterprise, OCA and custom providers where
observed. `external` lists declared Python and binary packages and supplied
service names. Their availability stays unverified.

A missing manifest, ambiguous declaration, conflicting edition, name
collision, disabled installation or cycle blocks affected nodes. Incomplete
coverage cannot prove a dependency was removed. Traversal tracks visited
nodes and reports cycle paths. A blocker propagates to dependants. The
remaining dependency-ready groups form `parallel` and the flattened
`order`. Check data, staffing and operational constraints independently.
The same JSON graph includes a Mermaid rendering with sanitized node labels.

## Feature decisions and edition changes

The module inventory groups models, fields, overrides, views, security
declarations, cron and report references, possible stored data and frontend
symbols where present. Describe each business feature explicitly. Without
that input the analyzer uses the module label as a provisional search term.
Source declarations alone cannot establish purpose or business criticality.

The source engine searches indexed Community, OCA and authorized Enterprise
rows separately. Knowledge leads and revision-matched compatibility facts
supplement these references when available. A matching name offers a lead.
An explicit Community member match supports `STANDARD_REPLACEMENT` or
`CONFIGURE_INSTEAD` as a candidate. A model match, selected OCA manifest
or mixed feature decisions can suggest `PARTIAL_REPLACEMENT`. The remaining
port labels depend on changes, coverage and possible private dependencies.
Fallback port labels summarize module-level changes. Every functional fit
remains `UNVERIFIED` pending workflow, security, configuration and data tests.

Edition review considers declared prerequisites and possible references
to private models, inherited members and views. Operator-supplied private
module names are leads. When private source is unavailable, review missing
coverage separately and obtain an authorized inventory. For each affected
workflow, assess configuration, Community and OCA candidates, potential
replacement engineering, business process changes and data retention. No
result sets `retirement_allowed`. Require owner approval, preservation review,
dependency closure and a reconciled isolated rehearsal.

When both version and edition change, A compares version first, B compares
edition first and C considers a direct change. Otherwise there is one direct
proposal. Each stage identifies data review, custom work and acceptance
needs. Compare freeze windows, recovery points, intermediate checks and tool
availability. The report's vendor note is distinct from Community tooling
and custom engineering. Eligibility and intermediate environments remain
unverified until confirmed for that exact route.

## Data review

Each mapping links declarations with transformation and validation checks.
Null source or target symbols indicate missing evidence. A proposed rename
can still be ambiguous. Confirm required backfills, selection distribution,
relation remapping, company-specific values, currency precision and stored
recomputation against authorized samples. Reconcile external identifiers,
archived populations, attachment ownership and document integrity. A loss
flag marks possible exposure, including an unresolved source declaration in
a partial comparison. It cannot establish that records were lost. Obtain
separate accounting and business approval for actual reconciliation.

## Risk and effort

Risk is the highest applicable factor. The report lists reasons, snapshot
identifiers, change counts and up to eight example differences per root.
`LOW`, `MEDIUM`, `HIGH` and `CRITICAL` are ordered categories. An empty
inventory without selected modules yields `UNKNOWN`. Incomplete coverage,
unverified differences or unsupported versions reduce confidence. Static
test declarations do not establish execution coverage. Runtime checks
remain `NOT RUN`.

| Default | Risk policy factors |
| --- | --- |
| CRITICAL | `loss` |
| HIGH | `coverage`, `dependency`, `api`, `edition`, `stored`, `security`, `integration`, `unsupported` |
| MEDIUM | `complexity`, `models`, `fields`, `tests`, `runtime`, `frontend` |
| Operator input | `criticality` per module |

Use `risk_policy` to override factor levels. Floors preserve loss, coverage,
blocking dependency, unsupported version and business criticality concerns.
Record organization-specific rationale separately.

Effort uses one unit of work per root and applicable category. `rates` takes
ascending optimistic, expected and pessimistic engineering hours. The engine
shows all assumptions and flags each supplied or illustrative rate. Replace
illustrations with reviewed organizational history. Discovery, functional
analysis, backend, testing, UAT preparation, documentation and deployment
preparation apply to every root. Frontend, security, integration and data
preparation apply to flagged work or uncertain coverage. Category keys and
default rates appear in `estimate.categories`.

The default unit is `points` at four hours per point. Alternatives are
`hours` and `person_days` at eight hours per day by default. The report
preserves effective weekly `team_capacity` in hours. Calendar duration
remains unknown. Team size cannot establish throughput. No scoped modules
means unknown effort. All other ranges are conditional planning assumptions
and cannot serve as quotations.

## Work packages

The fourteen stages run from inventory through post-migration verification.
Stage seven has one package per scoped module with its feature labels and
dependency links. Blockers remain visible on affected work. The next stage
depends on all adaptation packages. Category budgets are split across stages
using the documented allocation table in `eoc/migration_plan.py`. Rounding
can cause a small difference from overall totals. Do not add stage and
project totals together.

Each proposed package includes a responsible review role, evidence needed,
acceptance criteria and mandatory human approval. The regression checklist
includes isolated installation and upgrade review, plus applicable security,
browser, API, data, edition, dependency and integration checks. No stage or
test runs automatically.
