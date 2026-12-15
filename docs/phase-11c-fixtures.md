# Asset register fixtures and runtime oracles

The [fixture builder](../eoc/runtime_fixture.py) writes an original test addon named
`eoc_matrix_asset` into a new private staging directory. Both revisions use only
`base`. The previously approved Phase 6.1 addon remains separate. Generation,
static checks, executed addon tests and persisted observations carry separate
evidence.

## Reproduce an example without starting Odoo

Run this snippet with EOC installed, inside a fresh working directory. It creates
two sets of English-language addon examples. Each path must be unused.

```python
from pathlib import Path
from eoc.runtime_fixture import SERIES, build

for version in SERIES:
    for revision in (1, 2):
        path = build(Path("examples") / version / str(revision), version, revision)
        print(path)
```

Inspect the generated model, manifest, groups, CSV, views and test module.
Applications and approval evidence must stay in different workspaces. Use the
controlled matrix for actual execution. A hand-edited addon is outside this
fixture contract.

## Reproduce the offline guidance

From a repository checkout run the [guidance script](../scripts/demonstrate_phase_11c_guidance.py).

```sh
python3 -B scripts/demonstrate_phase_11c_guidance.py --check
```

Omit `--check` to print a fresh JSON report. Compare it with the
[saved guidance](../evaluations/phase-11c-guidance.json). The script creates ten
temporary projects, one for each pair of series and addon revision. Minimal
synthetic release and base markers let the EOC CLI resolve the project series.
The observed upstream revision stays empty. The separate reference revision
identifies the Phase 11A Community facts. Each revision's SHA-256 uses the same
file inventory as the Phase 7 runner. Compare these hashes with the runtime
staging receipts before relating static and runtime findings.

For each project the script detects the series and source roots, scans files,
checks index freshness and inspects the asset matches. It verifies the
selected security and development rules, knowledge and default architecture
skill and agent. Explicit access-rights and security-review selections also
have to resolve for each series. Selection produces guidance only. The
backend context includes source and skills within 12,000 estimated units.
The recorded range was 7,214 to 8,982 units. Older targets use supplemental
facts for access, company scope and the row view. The 20.0 baseline guidance
is carried by its own rules and skills.

The saved FAST result covers 124 checks in QG-03, QG-05, QG-06 and QG-07.
The static compatibility comparator also checked manifest, security, ORM and
view conventions. It reported `MISSING_EVIDENCE` on each revision. Four helper
calls per revision lack individual catalog entries. Examples include
`default_get`, `invalidate_recordset` and the selected access check. The receipt
preserves their exact names. A runtime observation can support the exercised
behavior without silently expanding the catalog.

For manual follow-up, the reviewed Community files matched the
[source hashes](../versions/sources.json). Each row links to the exact
revision and lists the declaration lines for the four uncatalogued symbols
from the comparator. The final column uses `flush_recordset` through 18.0
and `sorted` on 19.0 and 20.0.

| Community source | `default_get` | Access check | `invalidate_recordset` | Flush or sort |
| --- | --- | --- | --- | --- |
| [16.0](https://github.com/odoo/odoo/blob/02572729553986a67a54c6e2f2da1afaf45347c7/odoo/models.py) | 1376 | `check_access_rule` 3534 | 6106 | 5696 |
| [17.0](https://github.com/odoo/odoo/blob/f7ff0230cc4a126350bc4dbd57cf41a5405ed529/odoo/models.py) | 1471 | `check_access_rule` 4167 | 6764 | 6384 |
| [18.0](https://github.com/odoo/odoo/blob/f89a2778cd3c94da29fcee732ab82eaf2f09a91e/odoo/models.py) | 1639 | `check_access` 4442 | 7148 | 6790 |
| [19.0](https://github.com/odoo/odoo/blob/dceed838e08cffe12ff944f9188afe8ac15a83d5/odoo/orm/models.py) | 1271 | `check_access` 4106 | 6743 | 6282 |
| [20.0](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py) | 1317 | `check_access` 3445 | 6242 | 5746 |

## Reviewed differences

The builder reads the Phase 11A Community [facts](../versions/facts.json) for
the list root, action mode, modifiers, CSV format and user group field. The
reviewed model APIs come from the corresponding revision in the
[version registry](../versions/registry.yaml). The comparisons use
`odoo/models.py` through 18.0 and `odoo/orm/models.py` for 19.0 and 20.0.
`odoo/tests/common.py` defines `TransactionCase` and `tagged` on these pins.

| Odoo | View root and modifiers | Company restriction and grants | User membership | Write guard and locking |
| --- | --- | --- | --- | --- |
| 16.0 | `tree`, `attrs` | `ir.rule`, `ir.model.access.csv` | `groups_id` | rights and rule checks, parameterized row lock |
| 17.0 | `tree`, expressions | `ir.rule`, `ir.model.access.csv` | `groups_id` | rights and rule checks, parameterized row lock |
| 18.0 | `list`, expressions | `ir.rule`, `ir.model.access.csv` | `groups_id` | `check_access`, parameterized row lock |
| 19.0 | `list`, expressions | `ir.rule`, `ir.model.access.csv` | `group_ids` | `check_access`, `lock_for_update` |
| 20.0 | `list`, expressions | `ir.access.csv` with group grant and global scope | `group_ids` | `check_access`, `lock_for_update` |

The older SQL query only locks the selected IDs after access checks. Writes use
the ORM. Each lifecycle transition validates a fresh state under the lock.
Through 18.0 the model uses `_sql_constraints`. The later versions use
`models.Constraint`. Both declarations enforce unique (company, reference)
pairs and nonnegative purchase amounts. Mutation checks also reject a negative
value before currency rounding. Operators can create, read and update their
allowed assets. The operator grant omits deletion. Other internal users receive
no grant through this addon.

The shared model uses `res.partner.category` for category,
`res.users` for the responsible person, and explicit company and currency
relations. Amounts use `fields.Monetary`. The second release changes the manifest
from `<series>.1.0.0` to `<series>.1.1.0`, adds the optional `review_note` field
and renders it in the form. The same twelve named post-install cases run on
both revisions. The revision case independently tests the absence or usability
of the new field.

## Execution evidence

The [closed programs](../eoc/runtime_probes.py) expect a unique matrix database
and the selected release. The parent must first verify ownership and runtime
source identity. Database naming alone cannot establish authorization. Input
programs travel over private stdin, never through a public endpoint. Store only
the validated result. Keep generated login credentials, raw stdin and raw
database diagnostics out of exported evidence.

| Stage | Assertions |
| --- | --- |
| Seed | Check installed and on-disk versions, model, fields, views, action and menu. Persist three assets with distinct states, one archived row and a shared reference in two fictional companies. |
| Upgrade | Compare all three records including primary keys, relation IDs, names, user, currency, amounts, company, archival flags and state. Repeat access and mutation checks and write the new field. |
| Concurrency | Use separate database connections, transactions, a two-worker barrier and a fresh verification cursor. Measure transaction overlap and compare the final values after both workers finish. |
| Transfer | Use an independently initialized target. Resolve relations by controlled business keys, prefix references per rehearsal, replay allowed transitions, check required inputs and reconcile company and currency totals including the archived record. |
| Purchase | Exercise eight price, role, configuration, company and currency cases under ordinary purchase users. |
| Browser | Provision a synthetic operator and separate denied user for the local browser adapter. Passwords stay out of the observation payload. Login and UI behavior require separate browser results. |

The setup uses the disposable database administrator to provision test users,
companies, product metadata and rates. Asset and purchase operations use normal
business users. Permission checks include a denied create, read and write, an
operator delete attempt, company switching and an immutable company. Trial
operations run inside rollback savepoints. The preserved population is checked
again after the denial cases.

Browser setup creates an additional active Matrix Gauge in Matrix West after
the upgrade checks. The probe verifies that the ordinary browser user can find
it in Matrix West and cannot find it with only Matrix East selected. The
browser adapter separately observes the visible result of a company switch.
Each probe reports elapsed milliseconds. Where the container exposes
`/sys/fs/cgroup/memory.peak`, it also records the cgroup peak in bytes at the
end of that probe. A missing reading is null. This value includes container
startup and any processes sharing the cgroup. It excludes the separate
database service.

### Application-level mapping

The [mapping adapter](../eoc/runtime_mapping.py) calls Phase 11B snapshot,
comparison and assessment functions on temporary generated trees. Run
`mapping_plan(Path.cwd(), "19.0")` after importing it from
`eoc.runtime_mapping` and importing `Path` from `pathlib`. Provide an existing
scratch directory. Only the fresh nested workspace is removed. The default
destination is 20.0. Older Community series each use the baseline revision
as the source and the upgraded revision as the target.

The static proposals flag asset retention for review. They also flag the
target-only field `review_note` as unverified. The adapter requires nine
matching field declarations and that single additive field. It records
the exact transformation and check for each member. It rejects additional
fields or a changed source contract until a reviewer updates the mapping.
The transfer probe checks the new field is empty on freshly imported rows.
It accepts only the three expected synthetic assets, including the archived
retired asset. It checks consistent source keys, allocates new target IDs,
re-resolves related records and records an ID map. A per-import reference
prefix isolates repeated rehearsals. Compare references after removing
only that prefix. Reconcile USD 326.00 in Matrix East and USD 0.50 in
Matrix West. Require every named check, empty unmapped fields and no
reconciliation exceptions. Attachments and customer-specific retention
decisions remain outside this dataset.

### Concurrent outcomes

The four cases are simultaneous activation, duplicate creation, activation
against premature retirement and a competing two-field update. The receipt
records both backend IDs, transaction IDs, prior observations, overlap and
outcomes. Successful duplicate prevention requires a unique violation and one
committed row. Competing value updates must leave a matching name and amount
from the same committed writer.

The initial 20.0 lifecycle trial exposed one legitimate contention pattern.
A premature retirement acquired the row first and failed validation. In the
same interval the valid activation received `LockError`. Neither transaction
committed, and the final state remained draft. For exactly those outcomes the
oracle checks that the draft and original data survived, then attempts the
valid activation once in a new transaction. The receipt retains both rejected
attempts and the separate recovery outcome. An unexpected exception, missing
overlap, partial update or failed recovery is not accepted.

### Purchase approval

The purchase probe requires `purchase`. When `purchase_stock` adds a mandatory
receipt operation, resolve or create a warehouse belonging to each fictional
purchase company and pass its incoming operation explicitly. The first 20.0
pilot without that setup encountered a missing `picking_type_id`. Service lines
use the registered unit and tax fields, a quantity of one and an explicit
tax-free price. Confirm the recorded amount before interpreting the outcome.

A buyer places a single-step order above MMK 5,000,000. A two-step company
then tests MMK 4,999,999, 5,000,000 and 5,000,001 for a buyer, and the upper
amount for a manager. A second company uses MMK 10,000,000 as its threshold.
A synthetic EUR rate of 0.5 tests the converted equality boundary and the
amount immediately below it. Waiting orders also exercise an ordinary buyer
approval attempt, a refused direct state change and a manager approval.
These expectations derive from the reviewed `purchase.order._approval_allowed`,
`button_confirm` and `button_approve` declarations. Actual cases and results
must come from the per-run receipt.

The five purchase model files matched the
[Phase 11B hashes](../versions/migration-samples.json). Odoo 16.0 uses
`addons/purchase/models/purchase.py`. The later versions use
`addons/purchase/models/purchase_order.py`. The group lookup changes from
`user_has_groups` to `env.user.has_group` at 18.0 in this sample. The
comparison uses the order date directly at 20.0. The earlier declarations
include a fallback to the current date.

| Series | `write` | `button_approve` | `button_confirm` | `_approval_allowed` | `_check_approval_allowed` |
| --- | --- | --- | --- | --- | --- |
| 16.0 | 233 | 490 | 500 | 868 | 879 |
| 17.0 | 235 | 494 | 504 | 963 | 974 |
| 18.0 | 267 | 531 | 541 | 1132 | 1143 |
| 19.0 | 409 | 621 | 631 | 1258 | 1269 |
| 20.0 | 470 | 704 | 714 | 1339 | 1350 |

### Scope

This fixture covers only a controlled addon and synthetic ORM data. A successful
in-series module update cannot establish major-version database upgrade safety.
Static source inspection does not establish registration, permissions or UI
behavior. The [offline contract tests](../tests/test_phase_11c_fixtures.py)
compile both generated revisions and check the dialect and program interfaces
without instantiating an Odoo registry.
