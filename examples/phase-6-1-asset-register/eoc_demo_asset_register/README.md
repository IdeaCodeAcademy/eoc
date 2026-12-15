# EOC Demo Asset Register

This Odoo 20.0 Community addon is a synthetic fixture for the Everything Odoo Code Phase 6.1 engineering evaluation. It records asset identity, ownership, purchase details, company and lifecycle. It has no accounting entries, depreciation or financial asset disposal.

In a disposable Community database, add the parent directory to the addons path and install `eoc_demo_asset_register`. Assign the **Asset Register User** role under **Demo Asset Register**. Open **Demo Asset Register** to view, create and update records for the companies selected in Odoo. The role grants read, create and update access.

New assets start in **Draft**. Use **Activate** to move to **Active** and **Retire** to move to **Retired**. The model applies those transitions to button actions and ordinary ORM writes. Retired is a terminal status. The selected company is fixed at registration. The responsible user must be a member of that company.

Provide an asset name, company-scoped reference, category text, responsible user and purchase date. The purchase amount defaults to zero. The currency initially follows the asset company and can be set explicitly. References match exactly and can be reused in a different company. Categories are free text in this fixture.

Run the module tests in a dedicated database using the module-scoped Odoo test tag.

```sh
odoo --no-http --http-interface=127.0.0.1 --stop-after-init --without-demo \
  --addons-path=/path/to/fixture/parent -d disposable_database \
  -i eoc_demo_asset_register --test-tags /eoc_demo_asset_register
```

The example is intended for evaluation. Assess Odoo Maintenance or accounting asset features for production requirements.
