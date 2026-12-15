# Community source differences in Phase 11A

## Evidence scope

On 2026-12-15 the existing public 20.0 sparse checkout at `3cd2912ec1fd23193316157c1fa0001226b5cda0` was inspected first. Its overlapping files matched the immutable upstream bytes. The current branch head had advanced. The established 20.0 pin and [19.0 access comparison](phase-6-1-security-source.md) were preserved. Official Community Git references supplied the other revisions. Documentation was inspected at separate, series-matched commits.

| Series | Community revision and access example | Matching documentation for views and patching |
| --- | --- | --- |
| 16.0 | [02572729553986a67a54c6e2f2da1afaf45347c7](https://github.com/odoo/odoo/blob/02572729553986a67a54c6e2f2da1afaf45347c7/addons/purchase/security/ir.model.access.csv) | [Views](https://github.com/odoo/documentation/blob/867512f555c3390e395be085207075a757ff2b3e/content/developer/reference/backend/views.rst#L1507) · [Patch](https://github.com/odoo/documentation/blob/867512f555c3390e395be085207075a757ff2b3e/content/developer/reference/frontend/patching_code.rst#L21) |
| 17.0 | [f7ff0230cc4a126350bc4dbd57cf41a5405ed529](https://github.com/odoo/odoo/blob/f7ff0230cc4a126350bc4dbd57cf41a5405ed529/addons/purchase/security/ir.model.access.csv) | [Views](https://github.com/odoo/documentation/blob/3ab4c7ec7e6fba31b508ec69c5959156f7b1db89/content/developer/reference/user_interface/view_architectures.rst#L1146) · [Patch](https://github.com/odoo/documentation/blob/3ab4c7ec7e6fba31b508ec69c5959156f7b1db89/content/developer/reference/frontend/patching_code.rst#L21) |
| 18.0 | [f89a2778cd3c94da29fcee732ab82eaf2f09a91e](https://github.com/odoo/odoo/blob/f89a2778cd3c94da29fcee732ab82eaf2f09a91e/addons/purchase/security/ir.model.access.csv) | [Views](https://github.com/odoo/documentation/blob/e5907f140835a081568eaf09e432d5ac4da7cae1/content/developer/reference/user_interface/view_architectures.rst#L1150) · [Patch](https://github.com/odoo/documentation/blob/e5907f140835a081568eaf09e432d5ac4da7cae1/content/developer/reference/frontend/patching_code.rst#L21) |
| 19.0 | [dceed838e08cffe12ff944f9188afe8ac15a83d5](https://github.com/odoo/odoo/blob/dceed838e08cffe12ff944f9188afe8ac15a83d5/addons/purchase/security/ir.model.access.csv) | [Views](https://github.com/odoo/documentation/blob/c73b5eec2fb08c08e717a7894904eb383adb2e27/content/developer/reference/user_interface/view_architectures.rst#L1150) · [Patch](https://github.com/odoo/documentation/blob/c73b5eec2fb08c08e717a7894904eb383adb2e27/content/developer/reference/frontend/patching_code.rst#L21) |
| 20.0 | [3cd2912ec1fd23193316157c1fa0001226b5cda0](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv) | [Views](https://github.com/odoo/documentation/blob/3e36c432c5f4ffe86e1d6be3219f6ad0ede7dd57/content/developer/reference/user_interface/view_architectures.rst#L1152) · [Patch](https://github.com/odoo/documentation/blob/3e36c432c5f4ffe86e1d6be3219f6ad0ede7dd57/content/developer/reference/frontend/patching_code.rst#L21) |

The [sample inventory](../versions/sources.json) contains 27 implementation files per series from core and the `base`, `purchase` and `web` modules, plus ten separate documentation files per series. [Legacy samples](../versions/legacy.json) support detection only. File counts measure reviewed inputs. The [236 observations](../versions/facts.json) describe individual subjects on explicit revisions. They provide no runtime, upgrade, Enterprise or vendor-support guarantee. Links to canonical rules, skills and knowledge identify related topics. Their technical examples must pass the target filters independently.

## Changes that affect an addon

Each subject below has one record per inspected series. Append the major number to inspect a record, for example `eoc compatibility explain orm.read_group.19`. Record fields include the exact revision, file, line, symbol and related engineering references.

| Transition | Subjects | Practical effect and suggested check | Rule and skill |
| --- | --- | --- | --- |
| 16 → 17 | `views.modifiers`, `inheritance.settings` | 16 parses `attrs`. The 17 combined view validator rejects `attrs` and `states`. Purchase settings also stop targeting a nested settings div and target the form. Check inherited locators, logic, field visibility and missing values. | EOC-FE-001 · `odoo-view-inheritance` |
| 16 → 17 | `javascript.patch` | The named patch changes to an extension object with native parent calls and a returned undo function. Verify method binding, asynchronous calls and cleanup in the browser. | EOC-FE-003 · `odoo-javascript` |
| 16 → 17 | `orm.search`, `orm.search_count`, `orm.search_fetch` | The sampled search signature loses `count`. Inspect `search_count` for counts. A `search_fetch` declaration appears in the model file. Exercise limits and rule-filtered recordsets. | EOC-ODO-005 · `odoo-orm` |
| 16 → 17 | `orm.group_private`, `testing.savepoint` | The private grouping method starts accepting aggregates, having and order. The deprecated SavepointCase class declaration disappears from the sampled file. Review private callers and exercise fixtures with TransactionCase. | EOC-ODO-005 · `odoo-batch-operations` and EOC-TEST-001 · `odoo-unit-testing` |
| 17 → 18 | `views.list`, `views.action`, `views.lines` | Tree becomes list in the view selection, window action default and sampled embedded order lines. Check all three surfaces plus inherited paths together. | EOC-FE-001 · `odoo-xml-views` |
| 17 → 18 → 20 | `orm.check_access_rights` | The helper is deprecated in 18 and 19. The inspected 20 base model no longer declares it. Review `check_access` on an appropriate recordset. Exercise model and record restrictions separately. | EOC-SEC-001 · `odoo-access-rights` |
| 18 → 19 | `security.group`, `security.user_groups` | The Purchase role references a privilege. The user membership field changes from `groups_id` to `group_ids`. Check XML references and fixture users. | EOC-SEC-001 · `odoo-security-review` |
| 18 → 19 | `controllers.json`, `integration.dataset` | The sampled authenticated dataset route changes from `json` to `jsonrpc`. Inspect the actual dispatcher before changing any custom endpoint. | EOC-ODO-016 · `odoo-api-integration` |
| 19 → 20 | `orm.read_group` | The [19 declaration](https://github.com/odoo/odoo/blob/dceed838e08cffe12ff944f9188afe8ac15a83d5/odoo/orm/models.py#L2754-L2757) is deprecated. The [20 declaration](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L1932-L1942) takes aggregates, having and order and returns tuple rows. Check argument order and consumers expecting dictionaries. | EOC-ODO-005 · `odoo-orm` |
| 19 → 20 | `cron.trigger` | The private trigger signature adds keyword-only `coalesce`. Verify scheduling intent before adopting it. | EOC-ODO-015 · `odoo-scheduled-actions` |
| 19 → 20 | `security.access`, `security.manifest`, `security.domain`, `security.company` | The observed model, CSV layout and placement of domain restrictions change. Check the file, manifest, groups, grants and restrictions as a unit. | EOC-SEC-001 and EOC-SEC-002 · `odoo-access-rights` and `odoo-record-rules` |

Other sampled anchors cover CRUD, recordset cardinality, batch decoration, computed and relational fields, environment company selection, constraints, model inheritance, QWeb reports, list components, registries, services and assets. Signatures in the catalog show parameter names in order. Read exact defaults and annotations at the cited lines. A declaration missing from one file cannot rule out aliases, runtime registration or project extensions.

## Access regression

For the company-specific register, the 16–19 Purchase examples reference `security/ir.model.access.csv`, model and group XML IDs and four operation flags. They use an independent `ir.rule` domain on `company_id` against `company_ids`. A 19 fixture carrying only `ir.access.csv` would miss the selected convention.

The [20 model](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L64-L81) uses a technical model name in the sampled CSV, a group XML ID, a canonical CRUD subset and an optional domain. The [group classification](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L128-L131) distinguishes permissions from ungrouped restrictions. The Purchase company restriction covers CRUD. A legacy four-flag file cannot stand in for this evidence. The [upstream conversion script](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/upgrade_code/19.4-00-ir-access.py#L463) is separate from the [CSV loader](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/convert.py#L740). No conversion ran. Inspect ordinary and privileged users, company switches, cross-company reads and writes, lifecycle transitions and batch access on the actual target before claiming effective rights.

## Frontend counterexamples

These fragments illustrate a single expression for a fictional form. They assume `state` is available on the view. Check group and record scope independently.

| Target | Matching sample | Rejected or unsupported assumption |
| --- | --- | --- |
| 16 | `<field name="amount" attrs="{'readonly': [('state', '!=', 'draft')]}"/>` | Assuming a 17 expression has the same evaluation semantics in every 16 view |
| 17 | `<field name="amount" readonly="state != 'draft'"/>` with `<tree>` for a list | Reusing `attrs` or selecting `<list>` from 18 evidence |
| 18–20 | `<list><field name="name"/></list>` with `list,form` | Keeping the earlier tree action while changing only the view root |

Review fields available on parent and child records, column modifiers and combined conditions. Never transform expressions through blind string substitution. Inspect the exact asset bundle, imports, service registration and template targets. Static discovery cannot prove that assets loaded, JavaScript ran, a registry key resolved, templates rendered, or inherited XPath expressions matched the runtime combined architecture.

## Recheck approved snapshots

Supply independent case-sensitive snapshot trees under `$SOURCES/SERIES/` and `$DOCS/SERIES/`. For example the former contains `19.0/odoo/release.py` and the latter contains `19.0/content/developer/reference/frontend/patching_code.rst`. Use the public pinned revisions above and the exact byte content listed in the inventories. Paths are local to the operator and remain outside distributions.

```sh
python3 -B scripts/verify_phase_11a_sources.py --sources "$SOURCES" --documentation "$DOCS"
python3 -B scripts/verify_phase_11a_sources.py --sources "$SOURCES" --version 19.0
```

The [offline verifier](../scripts/verify_phase_11a_sources.py) checks digests, positions and selected declaration shapes. It neither executes upstream code nor proves all explanatory text. Missing, changed and symlinked evidence are rejected. Omit the documentation flag to leave document verification explicitly unrun.
