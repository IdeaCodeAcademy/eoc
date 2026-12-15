# Phase 11C.1 asset lifecycle review

The five Community profiles share one lifecycle implementation. The reviewed
addon code provides no confirmed explanation for the historical 19.0 draft
observation or the 17.0 and 18.0 status delays. No change to the addon,
historical Phase 6.1 inputs or upstream source was warranted. This is a
source and fixture identity review. It grants no runtime pass.

## Reproducible scope

Using the [generator](../eoc/runtime_fixture.py) and
[offline procedure](phase-11c-fixtures.md#reproduce-an-example-without-starting-odoo),
both revisions for every series were generated in fresh directories.
All ten inventory SHA-256 values matched the corresponding
[guidance entries](../evaluations/phase-11c-guidance.json). All 80 generated
addon files matched the same relative paths in `eoc-phase-11c-addons.zip`
byte for byte. The ZIP's README and guidance are separate metadata.

The five Community archives used for source review matched the SHA-256 pins
in [versions/runtime.json](../versions/runtime.json). The short revisions
below identify those full pins. [Model source references](phase-11c-fixtures.md#reproduce-the-offline-guidance)
and the [version facts](../versions/facts.json) explain the chosen APIs.

| Series | Revision | List root and button modifiers | Access declarations and user groups | Write guard, row lock and constraints |
| --- | --- | --- | --- | --- |
| 16.0 | `025727295539` | `tree` and `attrs` | ACL + rule, `groups_id` | Rights and rule, SQL, `_sql_constraints` |
| 17.0 | `f7ff0230cc4a` | `tree` and expression | ACL + rule, `groups_id` | Rights and rule, SQL, `_sql_constraints` |
| 18.0 | `f89a2778cd3c` | `list` and expression | ACL + rule, `groups_id` | `check_access`, SQL, `_sql_constraints` |
| 19.0 | `dceed838e08c` | `list` and expression | ACL + rule, `group_ids` | `check_access`, `lock_for_update`, `models.Constraint` |
| 20.0 | `3cd2912ec1fd` | `list` and expression | `ir.access`, `group_ids` | `check_access`, `lock_for_update`, `models.Constraint` |

The action's first mode matches its list root. The model source changes
from `odoo/models.py` to `odoo/orm/models.py` at 19.0. The latter declares
`lock_for_update` at lines 5583 and 5067 on the 19.0 and 20.0 pins,
respectively. These compatibility differences are justified. No separate
19.0 transition, browser-only state update or unnecessary business-rule
branch was found. Revision 2 adds an optional `review_note` and updates the
manifest, form and revision assertion. Both revisions declare the same
twelve named addon cases. Runtime receipts must establish execution counts.

## Business behavior and boundaries

- **Creation.** `MatrixAsset.create` checks every input against the effective
  draft, allowed company and nonnegative amount defaults before delegating the
  whole batch to the ORM. The mutation checks reject negative amounts before
  currency rounding. SQL also enforces nonnegative amounts and unique
  `(company_id, reference)` pairs.
- **Authorization.** The operator receives create, read and write access.
  Deletion is absent from that grant. Through 19.0, `ir.model.access.csv` and
  a global `ir.rule` apply company visibility. On 20.0, `ir.access.csv` carries
  the operator grant and a separate global company domain. The menu is group
  restricted. A direct state or company write checks user access before
  reading protected row values. Ordinary writes follow ORM access checks.
- **Company and visibility.** The company is immutable. Automatic company
  checking covers the responsible user. Currency defaults from the active
  company. Both seed companies use USD, so the seed cannot establish currency
  defaults when a different allowed company with a different currency is
  supplied explicitly. The archive flag `active` is independent of lifecycle
  `state`. The upgrade snapshot includes archived rows and uses the same
  `MAT-01` reference in two companies to exercise uniqueness scope.
- **Transitions.** `action_activate` and `action_retire` call `write`. A state
  change locks a nonempty recordset in ID order, invalidates cached state and
  checks each predecessor before the single ORM write. The only edges are
  `draft → active` and `active → retired`. A mixed batch with any invalid
  predecessor raises before writing. The older SQL path flushes state and
  binds row IDs as parameters. The newer path locks sorted records. There
  are no explicit addon commits, computed lifecycle fields or onchange
  dependencies. The form has two object buttons gated by predecessor state
  and a read-only statusbar.
- **Transaction evidence.** The [probe programs](../eoc/runtime_probes.py)
  use savepoints for expected denials, compare seeded rows across the
  upgrade and check ordinary users in explicit company contexts. Concurrent
  activation, duplicate creation, lifecycle and update pairs use a barrier,
  independent backend and transaction identifiers, and a fresh final cursor.
  Overlapping worker intervals alone cannot demonstrate lock wait duration.
  Only the lifecycle pair with both `LockError` and `ValidationError` and no
  commit can trigger a single reconciled activation on an unchanged draft
  in a fresh transaction. Both original outcomes remain visible. This
  exception applies solely to the concurrency probe.

## Browser implications

The table gives source line numbers under `addons/web/static/src/views/` at
the same pins. The columns refer to `form/form_controller.js`,
`view_button/view_button_hook.js` and the `fields/statusbar/statusbar_field`
JavaScript and XML files.

| Series | `beforeExecuteActionButton` | Action and conditional refresh | Selection comparison | Selected radio |
| --- | ---: | ---: | ---: | ---: |
| 16.0 | 374 | 88–98 | 118 | 31 |
| 17.0 | 514 | 83–96 | 267 | 42 |
| 18.0 | 634 | 89–101 | 266 | 44 |
| 19.0 | 637 | 89–101 | 293 | 44 |
| 20.0 | 740 | 123–131 | 325 | 43 |

For these object buttons, the form awaits the record save. The button hook
dispatches the action and supplies a conditional reload callback. The
statusbar derives selection from the value in the client. Every inline
option can have `data-value`. A rendered-state assertion must also check
the selected option, such as `aria-checked="true"`, on the intended form.

The probe's browser operator and West visibility control are database setup
fixtures. Provision them once per database. Use a distinct reference and
exact saved ID per browser iteration. Correlate save, action RPC, fresh
ordinary-user ORM read, selected badge, reload and reopen with that same
record and company. The source shows why these observations can diverge.
It cannot identify which request, transaction or render was in progress
during the original failure. Preserve those observations independently of
any subsequent successful run.
