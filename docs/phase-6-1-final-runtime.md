# Phase 6.1 final native addon runtime

The final recorded disposable suite reported **PASS** for native addon SHA-256 `bca1d628f7fc4199849daceb1e15aae8d676479011862876dd24a73676536d1c` over 11 files. The workflow-proven native addon supplied those bytes. [Runtime evidence](../evaluations/phase-6-1-final-runtime/runtime-report.json)

The earlier V2 native QA session attempted the fixed command and could not reach the Docker daemon. For V3 the native QA child withheld execution pending role and capability evidence. The user-authorized local operator executed the fixed launcher against the sealed V3 bytes. The execution record below is the operator run.

## Environment

- Odoo 20.0 Community at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. All 51,140 Git blob IDs and their modes in the mounted trees matched.
- Docker Engine 29.5.3 on linux/arm64, Docker Compose version v5.1.4. PostgreSQL 16.16.
- Isolated Compose project `eoc_p61f_native_hvvhdi` and suite database `eoc_p61f_asset_hvvhdi_cc82dac6af54`. The main QA suite used an internal Docker network with no host port mapping.
- Odoo source and the exact native addon were mounted read-only. The packaged Odoo namespace was masked. The cached Docker images supplied Python, Linux, and PostgreSQL dependencies.

## Observed checks

| Check | Result |
| --- | --- |
| Clean install and native Odoo tests | PASS. 9 named addon tests, aggregate counts [[0, 0, 11]] in failure/error/test order. |
| Module upgrade and native Odoo tests | PASS. 9 named addon tests, aggregate counts [[0, 0, 9]] in failure/error/test order. |
| Backend lifecycle and access | PASS. Ordinary authorized and unauthorized users tested through direct ORM. 15 explicit rejected operations and positive lifecycle, update and company search assertions. |
| XML, action, and menu | PASS. Compiled list, form and search views, asset action and menu, and effective authorized versus ungrouped menu visibility. |
| Overlapping transactions | PASS. 4 scenarios with separate PostgreSQL connections, transaction snapshots, and durable state checks. |
| Nonempty upgrade persistence | PASS. 6 assets, 2 categories, 2 companies and 2 users matched before and after, with stable record IDs and XML IDs, all three lifecycle states, monetary values, category relationships, and effective permissions. All 11 persisted asset rows and 4 category rows matched, including the concurrency fixture. |

The logs include the exact scoped commands, exit codes, times, and sanitized content digests. The evidence retains the original V1 targeted test failure and records subsequent attempts separately.

[V1 failing evidence](../evaluations/phase-6-1-final-runtime/native-v1-targeted/diagnostic.json) · [Attempt inventory](../evaluations/phase-6-1-final-runtime/attempts.json) · [Independent QA sources](../examples/phase-6-1-native-qa/README.md) · [Concurrency method](../examples/phase-6-1-native-qa/concurrency-method.md)

## Preserved initial findings

The V1 diagnostic reached one lifecycle test and failed on the unavailable lock API. V2 fixed lifecycle locking and its independent oracles passed, but a full test suite run exposed a separate UI-test error. The test tried to read technical action metadata with the ordinary user ORM. Pinned Odoo restricts that model to system users and its ordinary browser action endpoint loads metadata through the framework. [Pinned technical ACL](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/security/ir.access.csv#L90) · [Pinned web action path](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/controllers/action.py#L22-L46) · [V2 clean-suite failure](../evaluations/phase-6-1-final-runtime/c0c4b135b19a/runtime-report.json)

The supplemental operator diagnostics were tied only to the already-isolated V2 database. They observed 15 explicit ordinary-user denials, effective menu visibility, both stored-default company denials with zero inserted records, and all four concurrency outcomes. [V2 diagnostic evidence](../evaluations/phase-6-1-final-runtime/native-v2-independent-diagnostics/diagnostic.json)

[Before upgrade](../evaluations/phase-6-1-final-runtime/cc82dac6af54/before-upgrade.json) · [After upgrade](../evaluations/phase-6-1-final-runtime/cc82dac6af54/after-upgrade.json)

## Transaction outcomes

- `simultaneous_activation` **PASS**. PID 9529 versus PID 9530; first COMMITTED, competing REJECTED.
- `simultaneous_reference_create` **PASS**. PID 9529 versus PID 9531; first COMMITTED, competing REJECTED.
- `activation_then_retirement` **PASS**. PID 9531 versus PID 9529; first COMMITTED, competing REJECTED.
- `concurrent_disjoint_update` **PASS**. PID 9531 versus PID 9530; first COMMITTED, competing REJECTED.

The complete snapshots, lock observations, retry outcomes, and final values reside in the runtime JSON.

## Remaining runtime observations

Odoo emitted Docutils errors and warnings while rendering the Markdown README as fallback module-description text during install and upgrade. This is a remaining Apps-description presentation issue. Both module commands returned exit zero, and the framework reported zero test failures and errors for both commands. [Install log](../evaluations/phase-6-1-final-runtime/cc82dac6af54/clean-install-tests.txt) · [Upgrade log](../evaluations/phase-6-1-final-runtime/cc82dac6af54/module-upgrade-tests.txt)

## Supplemental browser validation and cleanup

A separate post-suite Google Chrome Headless run passed against the same native V3 digest and disposable database. Two new isolated profiles used authenticated synthetic sessions. The authorized user saw the asset menu, found records by name and reference, navigated from list to form, and saw Activate for Draft, Retire for Active, and neither button for Retired. The unassigned internal user received no asset menu. The login interface was outside this check. [Browser result](../evaluations/phase-6-1-final-runtime/browser/report.json) · [Browser harness](../examples/phase-6-1-native-qa/browser/README.md)

The supplemental browser run used a temporary host loopback relay to its named Odoo container via Docker exec. The main suite kept its internal Docker network and zero host port mappings. The browser container and relay were both removed after use. Browser-only synthetic records were added after the main suite captured and sealed the before/after upgrade assertions.

Project-scoped Compose teardown returned exit zero. An exact project-label check reported zero containers, networks, and volumes remaining. The audit and runtime artifacts remain available for inspection. [Docker cleanup evidence](../evaluations/phase-6-1-final-runtime/cleanup.json)
