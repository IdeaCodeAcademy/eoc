# Phase 6 Community purchase approval workflow

The supervised `feature-development` workflow reached `WAITING_APPROVAL` for a configuration-first design. The task requires Purchase Manager approval in Company A at or above 5,000,000 MMK and preservation of Company B's purchase approval behavior. The run has zero approval decisions. Company B remains unverified, Odoo runtime tests were `NOT RUN`, and the release assessment remains blocked. [Reproduction and evidence](../examples/phase-6-purchase-workflow/README.md)

The run read the authorized, clean Community 20.0 source at commit `3cd2912ec1fd23193316157c1fa0001226b5cda0`. Its existing index was `CURRENT` with 11 addons, 2,315 files, 31,546 entities and 34 diagnostics. Enterprise, project custom and OCA roots were unavailable. Installation, effective permissions and company settings remain unknown. [Previous source investigation](phase-5-community.md)

| Workflow stage | Observed result |
| --- | --- |
| Requirements | Business Analyst context generated, then an operator-supplied Phase 5 requirements result accepted as `MANUAL_PROVIDED`. |
| Source discovery | `DETERMINISTIC` result with 15 candidates, 8 indexed matches and 12 related entities. |
| Gap analysis | `DETERMINISTIC` result. The three Company A criteria matched the purchase cutoff predicate and settings field. Company B had zero criterion-level references. All four classifications remained `UNVERIFIED`. |
| Impact analysis | `DETERMINISTIC` source graph found 371 broad test candidates for `purchase.order`. Runtime resolution remained `UNKNOWN`. |
| Architecture | Architect context generated, then the configuration-candidate design was supplied manually and accepted as `MANUAL_PROVIDED`. |
| Design approval | `WAITING_APPROVAL`, exit 10. |
| QA, release and final stage | `PLANNED` behind the gate. Draft QA and release context packets were built separately for preparation. |

The workflow exported the analyst and architect packages at 9,268 and 11,835 estimated units against 24,000 each. Separate QA and release context builds returned `OK` at 14,934 and 14,551 estimated units against 18,000 each. No hosted model ran. The portable evidence retains selected field values and digests from the local audit export. [Observed run](../examples/phase-6-purchase-workflow/observed.json)

## Source evidence and design

- The purchase confirmation method confirms eligible orders and places remaining orders in pending approval. Under two-step validation an ordinary buyer's amount must be strictly below the cutoff. Equality takes the manager path when the cutoff and order total are comparable in the same currency and the configured role applies. The predicate uses the tax-inclusive order total. [Confirmation](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L714-L727) · [Approval predicate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348) · [Order total](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47)
- The cutoff and mode are company-owned settings. Evaluate standard two-step approval in an approved disposable project clone. The predicate starts currency conversion from the active environment company's currency, reads the order company's threshold and uses the order company and date in conversion. Confirm active-company currency and rounding for orders in other currencies. [Settings fields](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L12-L15) · [Settings UI](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/res_config_settings_views.xml#L11-L24) · [Currency helper](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L348-L378)
- Purchase Manager is a group membership with a separate company access condition. Determine the effective permissions for users who work in both companies. The `purchase_stock` approval override also affects receipt creation if installed. Compare Company B against its recorded baseline before accepting any change. [Groups and company rule](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/purchase_security.xml#L10-L23) · [Stock override](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215)

## Draft QA and release assessment

Every case below remains `NOT RUN`. The upstream `test_double_validation` covers an ordinary buyer going pending at a zero threshold and subsequent Manager approval. Use it as a test design reference. [Upstream test](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/tests/test_access_rights.py#L104-L132)

| Criterion | Planned verification |
| --- | --- |
| `PO-A-LOW` | A buyer confirms a valid PO with a tax-inclusive total of 4,999,999 MMK under the Company A configuration. |
| `PO-A-EQ` | A buyer's valid PO at exactly 5,000,000 MMK waits for an eligible manager. Record the final state after the manager approves. |
| `PO-A-HIGH` | Repeat the pending and manager transition at 5,000,001 MMK. Repeat around the cutoff using an agreed foreign currency rate, tax policy and rounding, with unequal company currencies as applicable. |
| `PO-B-KEEP` | Snapshot Company B mode, cutoff, currency and effective actor groups. Compare the same B cases before and after a proposed Company A-only change across active-company selections, buyer roles and manager roles. |
| Cross-cutting | Inspect buyer and manager company access, validate configured addon effects such as receipt creation, and check that only the intended company settings changed. |

Release assessment is `BLOCKED`. The missing items are a confirmed threshold and currency policy, Company B's baseline, effective group and installed-addon evidence, disposable runtime test results, rollback verification and a scoped human release decision. The workflow's configuration-only branch was an input to the demonstration. The actual criterion-level fit remains `UNVERIFIED`. The workflow did not apply an Odoo setting or change upstream source.
