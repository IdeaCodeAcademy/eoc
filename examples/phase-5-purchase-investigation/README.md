# Purchase approval for Company A

**Objective.** Company A requires Purchase Manager approval for purchase orders of 5,000,000 MMK or more. Company B retains its current purchase behavior. This is a synthetic project scenario evaluated against the pinned public Odoo 20.0 Community source. These seven role packages were prepared from static evidence; role execution, Odoo runtime validation, and production operations were `NOT RUN`.

The [structured evidence](evidence.json) records the observed index, source references, generated role packets and draft team plan. The [reproduction notes](../../docs/phase-5-community.md) give the exact commands and execution boundaries.

## 1. Business Analyst · Requirement and open decisions

**Actors.** Buyer, authorized Company A Purchase Manager, and the person authorized to configure Purchase settings. The trigger is confirmation of a valid draft or sent RFQ/PO that belongs to Company A. Company ownership is distinct from the user's active company.

| Criterion | Expected outcome |
| --- | --- |
| `PO-A-LOW` | A Buyer can confirm a valid Company A PO below the cutoff without a manager. |
| `PO-A-EQ` | A Company A PO exactly at 5,000,000 MMK cannot become confirmed by a Buyer without manager approval. |
| `PO-A-HIGH` | The same approval requirement applies above 5,000,000 MMK. |
| `PO-B-KEEP` | Company B's existing approval settings, eligible actors and outcomes remain unchanged. |

**Business decisions needed.** Confirm if the amount is the tax-inclusive grand total; whether 5,000,000 MMK is absolute when a PO or the company uses another currency; the approved FX date and rounding; whether managers may directly confirm or approve their own POs; and whether changes to pending or approved orders require reevaluation. Capture B's current policy before defining its regression expectations.

**Handoff.** Give the four criteria and open decisions to Source Research and Functional Consulting. Keep currency conversion, manager assignments and B's baseline separate from the amount requirement.

## 2. Source Researcher · Pinned declarations

The current index covers one clean, detached Odoo 20.0 Community source at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. It contains 11 addons, 2,315 files and 31,546 entities. It reports 34 diagnostics across this slice. There are no authorized Enterprise, project-custom or OCA sources in this index. Installed modules are `UNKNOWN`.

| Evidence | Observed static declaration |
| --- | --- |
| `E1A–E1D` | `_amount_all()` sets the tax-inclusive `amount_total`. `button_confirm()` works on draft/sent orders and uses `_approval_allowed()`. An allowed order goes through `button_approve()`, which writes the confirmed state and date. A denied `button_confirm()` places the order in `to approve`. The Buyer comparison uses strict `<`, so exact equality follows the approval path in two-step mode, subject to conversion and role. [Total](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L31-L47) · [Confirm and approve](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L727) · [Predicate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348) |
| `E1E–E1F` | Create and write also reference the server-side approval check for confirmed state. The check distinguishes superuser mode, which is outside the ordinary Buyer/Manager tests. [Create and write](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L454-L473) · [Server check](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1350-L1352) |
| `E2A–E2E` | `res.company` stores the mode and amount. The Purchase settings switch selects one-step or two-step mode and shows Minimum Amount in the selected company's currency. The Purchase settings menu has a settings-administrator group restriction. [Company fields](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_company.py#L33-L40) · [Related settings](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L12-L15) · [Mode write](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L38-L45) · [Settings form](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/res_config_settings_views.xml#L11-L24) · [Menu permission](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/res_config_settings_views.xml#L74-L82) |
| `E1D`, `E3` | The predicate reads the **PO company's threshold amount**, starts conversion from the **active environment company's currency**, and passes the PO currency, PO company and `date_order`. The currency helper defaults to rounding in the destination currency. Differing active-company currency is a specific risk to verify. [Predicate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1348) · [Currency conversion](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/res_currency.py#L348-L378) |
| `E1D`, `E4A–E4C` | The action checks `purchase.group_purchase_manager`, the Purchase Administrator group that implies Purchase User. The button is restricted to that group on pending orders. The PO record restriction uses `company_ids`. These declarations do not establish a distinct manager role per company or a different-person approval. [Group declarations](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/purchase_security.xml#L10-L23) · [Company access](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11) · [Buttons](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/views/purchase_views.xml#L115-L119) |
| `E5`, `E6A–E6B` | The available `purchase_stock` addon extends `button_approve()` and invokes the receipt creation path. Its installation and final effects are unknown. The imported `test_double_validation` sets a cutoff of zero, checks that a non-manager's order stays pending, then grants the group and checks confirmation. It does not exercise this project's MMK boundary or B's baseline. [Stock override](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215) · [Existing test](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/tests/test_access_rights.py#L104-L132) · [Test import](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/tests/__init__.py#L4-L12) |

**Handoff.** Share `E1–E6` with Functional Consulting and Gap Analysis. Verify any installed Purchase overrides and authorized custom implementation before applying these conclusions to a target deployment.

## 3. Functional Consultant · Configuration candidate

If Company A's settings currency and the purchase operating context match the approved MMK policy, evaluate enabling **Purchase Order Approval** and setting **Minimum Amount** to 5,000,000 while Company A is selected. The company-specific fields support that scope. The standard setting uses a tax-inclusive order total, considers conversion and accepts the Purchase Administrator group's authority. A manager can directly confirm an order under the standard predicate. Confirm whether that satisfies the intended sign-off and who should have this role in each company. Keep Company B's configuration and access assignments out of the proposal. [Settings and mode](#2-source-researcher--pinned-declarations)

**Checks to compare.** Record A's and B's baseline settings and approval outcomes; check A with buyers and managers; test both aligned and different active-company context as applicable. Confirm `purchase_stock` status if receipt behavior is in scope. A static configuration candidate does not establish project configuration or effective permissions.

**Handoff.** Recommend evaluating configuration first and give the business-language limitations on FX, company-specific approval roles and separate-person approval to Gap Analysis.

## 4. Gap Analyst · Scoped fit assessment

| Criterion or unresolved scope | Classification | Decision boundary |
| --- | --- | --- |
| `PO-A-LOW`, `PO-A-EQ`, `PO-A-HIGH` | `CONFIGURATION` candidate | The strict boundary in `E1D` supports the threshold with two-step mode, proper currency semantics and standard actor permissions. Verify a same-currency disposable fixture. |
| `PO-B-KEEP` | `UNVERIFIED` | The settings fields are scoped to A or B, but B's actual baseline, enabled addons and effective actors were unavailable. Compare before/after in the authorized target. |
| Fixed MMK threshold across foreign currencies and active-company mismatch | `UNVERIFIED` | Decide the currency, date and rounding contract. Verify the potential difference between amount ownership and conversion source currency. |
| Per-company distinct approvers or separate-person sign-off | `UNVERIFIED` | Standard manager group membership and record scope do not establish this policy. An `EXTENSION` is a candidate only if that policy is required and standard configuration demonstrably misses it. |
| Custom, OCA or Enterprise overlap | `UNVERIFIED` | The corresponding source roots were not covered. No duplicate or absence finding can be made. |

**Handoff.** Give Architecture the conditional configuration-first decision and the required verification before selecting a custom design.

## 5. Architect · Minimal design and rollback

**Recommendation.** Rehearse an A-only configuration change before designing code. Capture both companies' current mode, amount, approver access and known waiting/confirmed examples. Confirm A's currency and authorization policy. Apply only the approved changes to Company A in an identified disposable environment and compare both companies' intended results. Preserve the Purchase and optional Stock behavior.

If an authorized rehearsal demonstrates a genuine unmet requirement, inspect the installed confirmation and approval overrides, company permissions, data impact and confirmed-state checks before designing a focused extension through the existing workflow. No addon or core change is proposed for the configuration candidate. The generic team plan retains implementation and review as planned slots, conditional on a verified need.

**Rollback design.** Record A's initial mode and amount and the checks to restore them. Test restore on the disposable fixture, confirm B's unchanged outcomes again, and review pending orders and downstream receipts separately. A setting rollback cannot reverse completed confirmations or inventory actions.

**Handoff.** Provide QA with exact boundary fixtures and conditional receipt effects. Escalate incompatible FX policy, per-company approver policy, or unverified custom overrides before proceeding.

## 6. QA Engineer · Proposed acceptance and regression tests

All cases below are `NOT RUN`. Use synthetic companies, users and orders on an identified disposable test target and include the actual addon inventory. Record each actor's assigned roles, entitled companies, active company, PO company, order date, currency, precision, computed total, saved settings and resulting state.

| Case | Proposed criterion and expected result |
| --- | --- |
| Q1 | `PO-A-LOW`: A Buyer confirms one unit of MMK rounding below the cutoff, with a valid tax-inclusive total. Expect `purchase` without manager intervention. |
| Q2 | `PO-A-EQ`: A Buyer attempts confirmation exactly at the cutoff. Expect `to approve` and an unchanged approval date until an authorized manager approves. |
| Q3 | `PO-A-HIGH`: A Buyer attempts confirmation one unit above the cutoff. Expect `to approve`; a synthetic non-manager remains unable to approve. |
| Q4 | An A Purchase Manager authorized under the agreed policy approves the pending A order. Expect `purchase` and an approval date. Include the direct manager and own-order variants only after the business rule is settled. |
| Q5 | Verify a synthetic user with no A access cannot act on the A order, and verify appropriate Manager scope for users allowed in both companies. Check expected access and unchanged state on denied paths. |
| Q6 | `PO-B-KEEP`: Reuse the same B fixture roles, company settings and saved initial states before and after the A change. Expect B's recorded baseline outcomes. |
| Q7 | Where foreign orders are in scope, freeze rate/date and precision, and compare below, equality and above after conversion. Repeat A under another active company currency and apply the approved date/rounding policy. |
| Q8 | With `purchase_stock` installed in the fixture, compare receipt effects while pending and after an authorized approval. Verify rollback configuration separately from existing order or receipt state. |

**Handoff.** Record actual command, exit result, target identity, test outcomes and affected artifacts when an authorized run occurs, then send the completed matrix to Release Management. An upstream test declaration or a CLI packet success is distinct from test execution.

## 7. Release Manager · Readiness decision

**Readiness is blocked.** The static source anchors and generated planning packages exist. The Company A configuration, FX rule and approver policy have not been confirmed on a project target. Company B's baseline, effective user permissions, installed overrides and receipt behavior remain unknown. No threshold tests or rollback rehearsal ran, and no independent reviewer or approval record is present.

Before recommending release, require accepted amount and approver semantics, B baseline parity, current deployed-revision and addon evidence, observed QA results for mandatory cases, and a verified A-only rollback plan. Record the authorized human decision and actual review provenance. These artifacts provide neither release approval nor deployment authorization.
