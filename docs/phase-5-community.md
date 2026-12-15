# Phase 5 Community purchase approval investigation

The [purchase investigation](../examples/phase-5-purchase-investigation/README.md) contains seven role packages for the Company A purchase requirement and the Company B preservation criterion. The [evidence record](../examples/phase-5-purchase-investigation/evidence.json) gives the actual source lookups and packet measurements used in those packages.

The authorized Odoo Community 20.0 source was reconfirmed at revision `3cd2912ec1fd23193316157c1fa0001226b5cda0` with a clean, detached checkout. Its existing index was `CURRENT` with 11 addons, 2,315 indexed files, 31,546 entities, and 34 diagnostics. The scan was an existing partial public-source slice. Enterprise, project custom and OCA roots were unavailable. Source checks established declarations and potential effects. Installation, effective permissions, Company B's behavior and actual business fit remain unverified.

## Observations that decide the design

- The Buyer check uses strict `<` against the converted threshold under two-step validation. Equality therefore takes the approval path when the amount and actor scope match. The comparison uses the tax-inclusive `amount_total`. [Approval predicate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348) · [Order total](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47)
- Purchase exposes a company-owned threshold and approval setting. The currency conversion starts from the active environment company's currency and reads the PO company's threshold amount, using the PO company, currency and order date. Verify different active-company currency and rounding before accepting a fixed-MMK policy across currencies. [Company settings](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L12-L15) · [Currency helper](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L348-L378)
- Purchase Manager is checked as a group membership and company access uses `company_ids`. That evidence does not establish a company-specific approver assignment. `purchase_stock` contributes a `button_approve` override leading to receipt processing if the addon is installed. [Purchase group](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/purchase_security.xml#L10-L23) · [Company access](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11) · [Stock override](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215)
- The pinned `test_double_validation` checks a non-manager pending path and later Manager approval at a zero cutoff. It supplies a test design precedent. The Company A cutoff, Company B parity, currency cases and approved policy still need disposable runtime tests. [Upstream test](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/tests/test_access_rights.py#L104-L132)

## Observed offline generation

Seven JSON context builds returned exit `0` and `OK` under the `minimal` profile with an 18,000-unit budget. Units are UTF-8 byte-based estimates. All seven retained the four criterion IDs. The Business Analyst packet honored its `DENIED` indexed-source capability and carried the requirement only. The other six read the current index and each returned seven source evidence entries. A separate team-plan command produced nine `PLANNED` roles, including conditional downstream implementation and review stages.

| Role packet | Estimated units | Source evidence entries |
| --- | ---: | ---: |
| Business Analyst | 10,721 | 0 |
| Source Researcher | 12,545 | 7 |
| Functional Consultant | 12,483 | 7 |
| Gap Analyst | 13,136 | 7 |
| Architect | 11,673 | 7 |
| QA Engineer | 14,933 | 7 |
| Release Manager | 14,550 | 7 |

The packets and team plan report execution `NOT RUN`. No hosted model turn, separate agent session, Odoo test, configuration change, upstream mutation or deployment occurred. Release readiness remains blocked pending project-specific decisions, B's baseline, controlled tests, rollback evidence and human approval.

## Reproduce

Use `PROJECT` for an authorized checkout with the same discovery configuration and current public-source index. The exact role queries and task classifications are recorded in [evidence.json](../examples/phase-5-purchase-investigation/evidence.json).

```sh
python -m eoc source status --project "$PROJECT" --config eoc.local.yaml --format json
python -m eoc source method purchase.order _approval_allowed --project "$PROJECT" --config eoc.local.yaml --format json
python -m eoc source method purchase.order button_confirm --project "$PROJECT" --config eoc.local.yaml --format json
python -m eoc source overrides purchase.order button_approve --project "$PROJECT" --config eoc.local.yaml --format json
python -m eoc source security purchase.order --project "$PROJECT" --config eoc.local.yaml --format json
python -m eoc source search test_double_validation --module purchase --project "$PROJECT" --config eoc.local.yaml --format json
```

```sh
python -m eoc context build --agent odoo-source-researcher --task discovery \
  --query 'Check whether Odoo already supports purchase approval by amount on purchase.order' \
  --version 20.0 --edition community --project "$PROJECT" --config eoc.local.yaml \
  --include-source --include-skills --profile minimal --budget 18000 --format json \
  --available source_read --authorize source_read --module purchase --model purchase.order \
  --objective 'Require Purchase Manager approval in Company A at 5,000,000 MMK or more and preserve Company B purchase behavior.' \
  --criterion 'PO-A-LOW=Company A buyers can confirm valid orders below the configured threshold without a manager.' \
  --criterion 'PO-A-EQ=Company A orders at exactly 5,000,000 MMK require manager approval.' \
  --criterion 'PO-A-HIGH=Company A orders above 5,000,000 MMK require manager approval.' \
  --criterion 'PO-B-KEEP=Company B retains its existing purchase approval behavior.'
python -m eoc agents plan 'Implement multi-level purchase approval' --task discovery \
  --project "$PROJECT" --config eoc.local.yaml --include-source --model purchase.order --format json
```
