# Phase 11C.1 Community source and reconciliation evidence

## P11C1-13 · What actually loaded

Each disposable run verifies the archive digest and independent source samples
against the [runtime pins](../versions/runtime.json) and
[Community file hashes](../versions/sources.json). The container executes the
mounted `/opt/community/odoo-bin`. Its base image can supply Python dependencies
for a different Odoo series. The image name alone cannot establish the series.

The `standard` probe runs inside the installed Odoo shell. It checks the selected
database, the seven installed business applications and their models, and the
loaded release series. It scans the file locations of already imported `odoo`
and `odoo.*` modules. A location outside the mounted Community core, Community
addons and evaluation addon fails verification. Namespace packages may lack
a file. In particular the 19.0 and 20.0 roots are checked via concrete children.

The receipt records 14 resolved paths and SHA-256 values in `module_paths` and
`module_sha256`. They cover the release, ORM, base, action model, web, purchase
model, the seven application packages and the generated asset model. Each
required file must already be loaded. Digest checks use the published sample
pins where available and the staged read-only source or generated fixture for
the remaining files. Review `outside_mounts`, `imports_verified` and the
separate `identity` and `source` entries in the same run. The scan covers the
registry shell at probe time. It cannot attest every process or authenticate
local evidence after export.

## P11C1-19 · Five partial findings

Replaying the original five 11C receipts yielded **37 confirmed, five partially
confirmed and one not applicable** across 43 findings. The excluded comparison
is the 17.0 purchase boundary because none of the four 11B directions includes
17.0. Its purchase test result is reported separately.

The old addon explicitly configured `ir.actions.act_window.view_mode`. Reading
that value after install and upgrade established that the configuration
survived. It left the default for a new action untested. Each row below links
the field declaration and the ORM implementation at the reviewed Community
commit. These are source predictions.

| Finding | Declared default | ORM `default_get` at the same pin |
| --- | --- | --- |
| `views.action.16` | [`tree,form`](https://github.com/odoo/odoo/blob/02572729553986a67a54c6e2f2da1afaf45347c7/odoo/addons/base/models/ir_actions.py#L256) | [`025727295539`](https://github.com/odoo/odoo/blob/02572729553986a67a54c6e2f2da1afaf45347c7/odoo/models.py#L1376-L1413) |
| `views.action.17` | [`tree,form`](https://github.com/odoo/odoo/blob/f7ff0230cc4a126350bc4dbd57cf41a5405ed529/odoo/addons/base/models/ir_actions.py#L280) | [`f7ff0230cc4a`](https://github.com/odoo/odoo/blob/f7ff0230cc4a126350bc4dbd57cf41a5405ed529/odoo/models.py#L1471-L1508) |
| `views.action.18` | [`list,form`](https://github.com/odoo/odoo/blob/f89a2778cd3c94da29fcee732ab82eaf2f09a91e/odoo/addons/base/models/ir_actions.py#L312) | [`f89a2778cd3c`](https://github.com/odoo/odoo/blob/f89a2778cd3c94da29fcee732ab82eaf2f09a91e/odoo/models.py#L1639-L1678) |
| `views.action.19` | [`list,form`](https://github.com/odoo/odoo/blob/dceed838e08cffe12ff944f9188afe8ac15a83d5/odoo/addons/base/models/ir_actions.py#L318) | [`dceed838e08c`](https://github.com/odoo/odoo/blob/dceed838e08cffe12ff944f9188afe8ac15a83d5/odoo/orm/models.py#L1271-L1307) |
| `views.action.20` | [`list,form`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_actions.py#L301) | [`3cd2912ec1fd`](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1317-L1354) |

The new read-only shell probe clears the caller context so a supplied
`default_view_mode` cannot determine the result. It requests the effective
default from `default_get(['view_mode'])` and separately evaluates the loaded
field's default callable. These observations share the Odoo registry and
exercise different aspects of the same default. No new action is saved.

Run `eoc compatibility reconcile --project "$PROJECT"` on fresh disposable
receipts. Filter by run ID, series and finding ID. Confirmation requires both
fixture reads and both default values to agree with the source prediction in
the same database and at the verified pin. A recognized disagreement yields
`CONTRADICTED`. Missing defaults leave the original fixture evidence partial.
A missing or invalid run identity prevents confirmation. The
[previous interpretation](phase-11c-reconciliation.md) still applies to
earlier receipts. Keep repeated database cycles separate when comparing with
the original five-run set. A confirmed case remains scoped to that fixture,
context and pin. Catalog entries and production approvals do not change.

## Static sample replay

The [original replay procedure](phase-11c-reconciliation.md#reproduce-without-downloading-source-through-eoc)
was repeated with 210 pinned historical files and 50 checked additions.
The generated [coverage summary](../evaluations/phase-11c-coverage.json)
matched byte for byte. The sorted ledger SHA-256 was
`1bd009075a1af5f92d1d1dee5610b11a93009c405d0bfa16e4e06c034143c93e`.

| Direction | Original unverified | Previously paired | Original remaining | Expanded sample unverified |
| --- | ---: | ---: | ---: | ---: |
| 19.0 → 20.0 | 1,015 | 78 | 937 | 1,231 |
| 18.0 → 20.0 | 1,539 | 76 | 1,463 | 2,019 |
| 16.0 → 20.0 | 2,632 | 290 | 2,342 | 2,967 |
| 16.0 → 19.0 | 1,952 | 254 | 1,698 | 2,119 |
| **Total** | **7,138** | **698** | **6,440** | **8,336** |

The 698 existing pairs comprise 353 unchanged and 345 modified declarations.
The 6,440 remaining occurrences include 4,020 missing source counterparts,
1,902 missing target counterparts, 388 ambiguous renames, 124 unresolved
inheritances and six dynamic declarations. The wider sample also contains
new one-sided declarations. Keep its 8,336 count separate. The window-action
probe provides no new static counterparts, so no additional historical
comparisons were closed. This uncertainty does not prevent a benchmark of the
specified synthetic workflows.
