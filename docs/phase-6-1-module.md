# Phase 6.1 asset register fixture

`eoc_demo_asset_register` is an offline reference implementation authored in EOC for the authorized synthetic exercise. It keeps the native workflow's design approval separate. The [fixture](../examples/phase-6-1-asset-register/eoc_demo_asset_register/README.md) and [runtime evidence](../examples/phase-6-1-asset-register/runtime-evidence.json) describe what actually ran.

## Existing functionality and gap

The Phase 3 discovery query `asset register asset category purchase acquisition maintenance equipment fleet account asset` returned no direct registry match in the current 11-addon index. That particular index excludes Maintenance and Fleet. Examining the verified public Community tree at `3cd2912ec1fd23193316157c1fa0001226b5cda0` established the following overlaps.

| Candidate | Observed overlap and scope |
| --- | --- |
| Community Maintenance | `maintenance.equipment` has a name, owner, category, vendor reference, serial number, assignment date, cost, archive flag and scrap date. These support much of an operational equipment register. The visible model uses an active flag and scrap date, and the required three-state transitions and company-reference uniqueness were unestablished. [Manifest](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/maintenance/__manifest__.py#L1-L15) · [Equipment fields](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/maintenance/models/maintenance.py#L113-L152) |
| Community Fleet and Inventory | `fleet.vehicle` tracks vehicles and has a registration date. `stock.lot` handles product and company serial or lot identity. Both serve a narrower business process than the standalone register evaluation. [Fleet vehicle](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/fleet/models/fleet_vehicle.py#L23-L89) · [Stock lot](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/stock/models/stock_lot.py#L24-L59) |
| Odoo Accounting fixed assets | Odoo's documentation describes depreciation and accounting for fixed assets. The pinned public Community addons inventory has `account` and lacks a standalone `account_asset` directory. The Enterprise implementation and deployment availability were unverified in this exercise. [Accounting documentation](https://www.odoo.com/documentation/20.0/applications/finance/accounting/vendor_bills/assets.html) |
| OCA Assets Management | The public OCA `account_asset_management` 19.0 manifest declares `account`, depreciation-related data, and exclusion of `account_asset`. A source-backed OCA 20.0 compatibility result was unavailable. [OCA 19.0 manifest](https://raw.githubusercontent.com/OCA/account-financial-tools/19.0/account_asset_management/__manifest__.py) |
| Odoo Mates Assets Management | A public 20.0 branch declares `om_account_asset`, an accounting addon covering acquisition, depreciation and journals. Listing this candidate is a manifest-level observation. It was outside the fixture's tested dependencies. [20.0 manifest](https://raw.githubusercontent.com/odoomates/odooapps/20.0/om_account_asset/__manifest__.py) |

The fixture uses the Community `ir.access` format with a group permission and a group-less company restriction, PostgreSQL constraints through `models.Constraint`, and the Odoo ORM's normalized create and row locking hooks. The two business buttons use the same state validation as writes. The module grants `cru` to the named group and restricts all CRUD scopes to selected companies. It also validates the destination company before insert, applies responsible-user company consistency and makes asset company immutable. [Community access declaration](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L11) · [Constraint convention](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/decimal_precision.py#L14-L20) · [Create normalization](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L4260-L4300) · [Row lock](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models.py#L5067-L5091)

## Module inventory

| File | Role |
| --- | --- |
| `__manifest__.py`, `__init__.py` | Module metadata, dependency on `base`, load order and model registration. |
| `models/__init__.py`, `models/asset.py` | Asset fields, company and currency behavior, data integrity and lifecycle. |
| `security/asset_register_groups.xml`, `security/ir.access.csv` | Dedicated role, model grant and global company restriction. |
| `views/asset_views.xml` | List, form, search, status buttons, action and menu. |
| `tests/__init__.py`, `tests/test_asset_register.py` | Odoo integrated tests. |
| `README.md` | Fixture purpose and operator workflow. |

References are case-sensitive and exact. Category is required text. Currency defaults to the asset company's currency and can be set explicitly. The fixture's ORM and SQL checks reject negative amounts. Tests cover sub-currency-unit negative amounts before rounding. Retirement is terminal. Module scope includes asset registration and lifecycle tracking only.

## Docker runtime

The clean installation and same-version module upgrade ran on Odoo 20.0 Community at the exact inspected revision. A public source archive was extracted into the disposable workspace and all 51,140 source file entries under `odoo/`, `addons/` and `odoo-bin` were verified against the pinned Git blob IDs and modes in the authorized checkout. A read-only bind supplied that source to the container. An empty mount masked the packaged Odoo namespace, so no packaged fallback could shadow the pinned server or addons. The fixture itself was mounted read-only from a disposable copy. [Pinned public source](https://github.com/odoo/odoo/tree/3cd2912ec1fd23193316157c1fa0001226b5cda0)

Docker Engine 29.5.3 and Compose v5.1.4 used a dedicated project with an internal network and dedicated PostgreSQL and filestore volumes. The Odoo test harness started an HTTP listener at the container's loopback address. No host port was published. The PostgreSQL database `eoc_phase61_asset_final` was newly created for this fixture and populated only by the installer and test scenarios. The test records rolled back.

The final install and upgrade both returned exit 0. Eleven `TestAssetRegister` methods ran on each operation. The fresh install's aggregate summary includes two upstream web test entries. The upgrade returned zero failures and errors for its eleven entries. The database reported module version `20.0.1.0.0` and `installed` state, both SQL constraints present, and zero saved synthetic assets. These runs covered XML compilation and server-side view, menu and action loading. Browser interactions and Enterprise runtime have no test result.

### Commands

The services `db` and `odoo` used the existing image aliases `postgres:16-alpine` and `odoo:20.0` with pull disabled. The `odoo` image supplied the Python and OS dependencies. Set `RUN_DIR` to a fresh disposable workspace and `COMPOSE_PROJECT` to a new dedicated project name. Export `FIXTURE_DB_PASSWORD` with a local throwaway value. Copy the [Compose file](../examples/phase-6-1-asset-register/compose.yaml) into `RUN_DIR`, copy the addon directory to `RUN_DIR/addons/`, put the verified Community snapshot under `RUN_DIR/pinned/`, and create an empty `RUN_DIR/no-packaged-odoo/` directory. The Compose file provides the internal network, isolated volumes and read-only module mount.

```sh
docker compose -f "$RUN_DIR/compose.yaml" -p "$COMPOSE_PROJECT" up -d --wait db
for operation in -i -u; do
  docker compose -f "$RUN_DIR/compose.yaml" -p "$COMPOSE_PROJECT" run --rm --no-deps \
    --entrypoint /opt/community/odoo-bin \
    -v "$RUN_DIR/pinned:/opt/community:ro" \
    -v "$RUN_DIR/no-packaged-odoo:/usr/lib/python3/dist-packages/odoo:ro" \
    -e PYTHONDONTWRITEBYTECODE=1 odoo \
    --no-http --http-interface=127.0.0.1 --stop-after-init --without-demo --max-cron-threads=0 \
    --db_host=db --db_user=eoc_fixture --db_password="$FIXTURE_DB_PASSWORD" --db_port=5432 \
    --addons-path=/opt/community/odoo/addons,/opt/community/addons,/mnt/extra-addons \
    -d eoc_phase61_asset_final "$operation" eoc_demo_asset_register \
    --test-tags /eoc_demo_asset_register || exit
done
docker compose -f "$RUN_DIR/compose.yaml" -p "$COMPOSE_PROJECT" down -v
```

The isolated project's cleanup exited 0. A label-scoped check found zero containers, volumes and networks remaining for that project.
