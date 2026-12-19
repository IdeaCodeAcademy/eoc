# Community Purchase pilot

The project is the upstream Purchase addon at Community revision
`3cd2912ec1fd23193316157c1fa0001226b5cda0`. The pilot uses synthetic records
on disposable Docker databases. No customer database or Enterprise code
is required. Phase 12C independent human acceptance remains pending.

## Configuration decision

Use two-step purchase approval with a 5,000,000 MMK minimum in company A.
The second company's 10,000,000 MMK minimum is a test control. Select each
company separately and verify its currency, mode and minimum. A one-step
company allows confirmation above the amount. Do not infer company-specific
manager membership from company-specific thresholds.

- [Settings](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/res_config_settings.py#L13-L15)
  expose the company fields.
- [Approval predicate](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L1339-L1352)
  compares the order total strictly below the converted minimum and separately
  recognizes purchase managers. Equality needs approval for ordinary buyers.
- [Confirmation and approval](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/models/purchase_order.py#L704-L735)
  are exercised through actual ORM methods. No custom approval addon is needed
  for the tested thresholds.

## Validation

Follow the [runtime prerequisites](phase-11c-quick-start.md). With explicit
disposable authorization, run the existing matrix command in a private QA
project and inspect the purchase stage of each new receipt.

```sh
python3 -m eoc runtime validate --version 20.0 --project "$PROJECT" --sources "$SOURCES" --authorize-disposable
python3 -m eoc runtime evidence --project "$PROJECT" --run-id "$RUN_ID"
```

A single-version matrix can be partial for unrelated transfer and browser
coverage. Never promote purchase results to a whole-matrix pass.

Require 14 order scenarios and check the initial state separately from the
manager's final approval. Verify the buyer cannot approve a pending order or
write its state directly. Raise the minimum by one MMK, verify the new
boundary, check the second company and restore the original minimum. A buyer
restricted to company B must neither find nor read the company A order.
Compare the actual thresholds and results across three fresh databases.
The purchase stage also checks fixture prerequisites. Its 27 flags are not
27 distinct orders. The foreign rate is synthetic. Tests do not establish
UI behavior, record visibility under every role, or acceptance by end users.
