# Community investigation at the Phase 3 pin

Static scope is Odoo Community 20.0 at
`3cd2912ec1fd23193316157c1fa0001226b5cda0`. Phase 3's authorized public
slice was re-used read-only. Its index reported `CURRENT`, one Community
root at this exact revision, 11 addons, 2,315 indexed files, and 31,546
entities. The slice leaves 34 build diagnostics, including dependencies
outside the slice. Odoo runtime, private addons, OCA suitability and licensed
Enterprise behavior remain `NOT RUN` or unverified.

Reproduce locally using an authorized project and discovery configuration.

```sh
python -m eoc source status --project "$PROJECT" --config eoc.local.yaml --format json
python -m eoc source method purchase.order _approval_allowed --project "$PROJECT" --config eoc.local.yaml
python -m eoc source method purchase.order button_confirm --project "$PROJECT" --config eoc.local.yaml
python -m eoc source method purchase.order button_approve --project "$PROJECT" --config eoc.local.yaml
python -m eoc source overrides purchase.order button_approve --project "$PROJECT" --config eoc.local.yaml
python -m eoc context build --task discovery --query 'Analyze purchase approval by amount on purchase.order' \
    --version 20.0 --edition community --include-source --project "$PROJECT" --config eoc.local.yaml \
    --include-skills --budget 10000
python -m eoc context build --task backend --query 'Add a computed field to purchase.order' \
    --version 20.0 --edition community --include-source --project "$PROJECT" --config eoc.local.yaml \
    --include-skills --budget 8000
```

## Purchase approval at 5,000,000 MMK

The objective is immediate buyer confirmation below the cutoff and manager
approval at or above it. The company sets the cutoff. Capture actor, effective
company, order company, order currency and order date as inputs to each test.

| Criterion | Scoped finding | Evidence |
| --- | --- | --- |
| Buyer confirmation below cutoff and review at equality or above | `STANDARD` static candidate when the order is in scope and two-step validation is enabled. `button_confirm` works on draft/sent orders, checks `_approval_allowed`, calls `button_approve` for allowed orders, and otherwise sets `to approve`. `_approval_allowed` uses strict `<`. `button_approve` filters with that predicate before writing state and approval date. | [Confirmation and approval](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L727), [approval predicate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348) |
| Threshold configurable by company | `CONFIGURATION` static support. `res.company` owns the validation mode and amount. Purchase settings expose the related fields, using the company currency for the amount. | [Company declaration](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_company.py#L33-L40), [Settings](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L12-L14) |
| Company visibility and manager approval | Company record scope is declared using `company_ids`. The predicate checks `purchase.group_purchase_manager`, whose label at this pin is Administrator. A distinct manager role per company and effective access across installed addons remain `UNVERIFIED`. | [Purchase access declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L2-L12), [Group](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/purchase_security.xml#L10-L23) |
| MMK and foreign order currencies | The conversion starts from `self.env.company.currency_id`, uses the order company's configured amount and `self.company_id`, and converts to the order currency using `date_order`. Effective-company alignment, exchange rates, and rounding at equality are `UNVERIFIED` in runtime. | [Conversion](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348) |
| Receipt impact after approval | `purchase_stock` overrides `button_approve`, sets the promised dates, delegates to the base method and calls `_create_picking`. Applicable runtime order and effects depend on deployed addons. | [Purchase stock override](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215) |

Start with configuration. Scope the approval treatment to disposable orders
at one rounding unit below, at, and one above the configured cutoff. Repeat
as a buyer and purchase manager across two allowed companies, with distinct
company thresholds. Include a user without access to the second company, a
foreign order currency, and the case where the active company differs from
the order company. Inspect the initial and final states and receipt effects.
Review authorized custom declarations and the need for per-company approver
assignment before deciding whether an extension is justified. Target runtime
and OCA decisions remain outside this static result.

## Computed purchase field investigation

Source anchors give the existing monetary fields before any proposed design.
`amount_total` is stored and computed by `_amount_all`. `amount_total_cc`
uses `company_currency_id`. `_amount_all` declares dependencies on the order
line subtotal, company and currency. Candidate field semantics, all inputs,
store/search/inverse requirements and target upgrade constraints must be
specified before choosing implementation. Prefer a configuration or existing
field when it provides the same measure.

Review transitive dependencies and use source impact and inheritance results
to scope purchase and `purchase_stock` review. Check company-specific behaviors,
foreign currencies and rounding, reads as a restricted user, list batch behavior,
value changes on each dependency, searches when required, and installation and
upgrade with existing orders. Those are proposed tests. [Existing declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L141-L145), [compute dependencies](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47)


## Observed skill-aware context

| Investigation | Required procedure order | Linked knowledge | Estimated units |
| --- | --- | --- | ---: |
| Amount approval | `odoo-source-discovery → odoo-functional-analysis` | `EOC-KB-PUR-002` | 8,619 / 10,000 |
| Computed field | `odoo-computed-fields` | `EOC-KB-FIELD-001` | 6,912 / 8,000 |

The purchase run included the Phase 3 authorized requirement assessment via
`--requirements requirement.yaml`. Its context contains exact confirmation and
approval methods. The computed-field context matched `amount_total`,
`amount_untaxed` and the indexed `_amount_all` declaration. The field design,
test checklist and potential effects on `purchase`, `purchase_stock` and
`account` remain scoped to this index. `odoo-fields` is available as an
optional procedure when separate field selection work warrants it.
