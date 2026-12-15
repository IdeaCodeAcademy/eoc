# Phase 2 knowledge coverage

This matrix records the scope of the curated catalog. A covered topic has a verified entry for its stated source scope. Coverage does not certify installed addons, Enterprise overrides, or project runtime behavior.

- Knowledge documents: 31.
- Document evidence: UNVERIFIED 1, VERIFIED 30.
- Claim evidence: UNVERIFIED 1, VERIFIED 68.
- Topic coverage: blocked 3, covered 45, partial 5, planned 6.

| Category | Documents |
| --- | ---: |
| backend | 5 |
| core | 10 |
| editions | 1 |
| frontend | 4 |
| functional | 8 |
| security | 2 |
| testing | 1 |

| Edition | Document evidence | Count |
| --- | --- | ---: |
| Community | VERIFIED | 30 |
| Enterprise | UNVERIFIED | 1 |

Enterprise has one explicit source-access advisory. It contains no verified Enterprise implementation claim. Public Community evidence does not establish Enterprise overrides.

## Topic matrix

| Topic | Status | Entries | Scope |
| --- | --- | --- | --- |
| `anti-patterns` | partial | [EOC-KB-CACHE-001](../knowledge/core/cache/prefetch-batch.md) | Per-row query work and excess ORM round trips are discussed; broader catalog planned. |
| `backend/business-logic` | covered | [EOC-KB-BE-001](../knowledge/backend/models/model-workflow.md) | Concrete Purchase transition example. |
| `backend/controllers` | covered | [EOC-KB-BE-003](../knowledge/backend/controllers/request-boundary.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `backend/models` | covered | [EOC-KB-BE-001](../knowledge/backend/models/model-workflow.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `backend/reports` | covered | [EOC-KB-BE-005](../knowledge/backend/reports/qweb-reporting.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `backend/scheduled-actions` | covered | [EOC-KB-BE-004](../knowledge/backend/scheduled-actions/cron.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `backend/wizards` | covered | [EOC-KB-BE-002](../knowledge/backend/wizards/transient-records.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/architecture` | covered | [EOC-KB-ARC-001](../knowledge/core/architecture/module-loading.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/cache` | covered | [EOC-KB-CACHE-001](../knowledge/core/cache/prefetch-batch.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/decorators` | covered | [EOC-KB-DEC-001](../knowledge/core/decorators/constraints-onchange.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/decorators/constraints-onchange` | covered | [EOC-KB-DEC-001](../knowledge/core/decorators/constraints-onchange.md) | Python and database constraints, field dependencies, and UI onchange. |
| `core/environment` | covered | [EOC-KB-ORM-001](../knowledge/core/orm/environment.md) | Environment, user, transaction and context are documented together. |
| `core/fields` | covered | [EOC-KB-FIELD-001](../knowledge/core/fields/computed-fields.md), [EOC-KB-FIELD-002](../knowledge/core/fields/relational.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/fields/computed` | covered | [EOC-KB-FIELD-001](../knowledge/core/fields/computed-fields.md) | Compute dependencies, stored fields, inverses and related fields. |
| `core/fields/relational` | covered | [EOC-KB-FIELD-002](../knowledge/core/fields/relational.md) | Relational field shapes and company-aware links. |
| `core/inheritance` | covered | [EOC-KB-INH-001](../knowledge/core/inheritance/extension.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/orm` | covered | [EOC-KB-ORM-001](../knowledge/core/orm/environment.md), [EOC-KB-ORM-002](../knowledge/core/orm/recordsets-crud.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/orm/recordsets-crud` | covered | [EOC-KB-ORM-002](../knowledge/core/orm/recordsets-crud.md) | Recordset CRUD and batch method contracts. |
| `core/registry` | covered | [EOC-KB-REG-001](../knowledge/core/registry/model-registration.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `core/transactions` | covered | [EOC-KB-TX-001](../knowledge/core/transactions/boundaries.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `deployment` | planned | — | Real service, image, and database topology need environment-specific evidence. |
| `editions/community` | covered | [EOC-KB-ARC-001](../knowledge/core/architecture/module-loading.md), [EOC-KB-ORM-001](../knowledge/core/orm/environment.md) | Community public-source examples and recorded revision; deployment compatibility is separate. |
| `editions/enterprise` | blocked | [EOC-KB-ENT-001](../knowledge/editions/enterprise/source-access.md) | No authorized Enterprise source or deployment evidence was available. Access guidance only. |
| `frontend/assets` | covered | [EOC-KB-FE-003](../knowledge/frontend/services/services-registries-assets.md) | Bundle resolution and asset manifest linkage. |
| `frontend/javascript` | covered | [EOC-KB-I18N-001](../knowledge/frontend/javascript/translation.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `frontend/owl` | covered | [EOC-KB-FE-002](../knowledge/frontend/owl/components.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `frontend/qweb` | covered | [EOC-KB-BE-005](../knowledge/backend/reports/qweb-reporting.md), [EOC-KB-FE-002](../knowledge/frontend/owl/components.md) | Server render flow and component templates. |
| `frontend/registries` | covered | [EOC-KB-FE-003](../knowledge/frontend/services/services-registries-assets.md) | Pinned frontend categories and service activation. |
| `frontend/services` | covered | [EOC-KB-FE-003](../knowledge/frontend/services/services-registries-assets.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `frontend/xml` | covered | [EOC-KB-FE-001](../knowledge/frontend/xml/views-actions-menus.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `functional/accounting` | covered | [EOC-KB-ACC-001](../knowledge/functional/accounting/payment-reconciliation.md) | Selected workflow coverage for the documented target; runtime and project choices remain unverified. |
| `functional/crm` | planned | — | Lead and pipeline workflows were not part of the prioritized verified slices. |
| `functional/ecommerce` | planned | — | Website carts and fulfillment variants were not verified for this catalog. |
| `functional/helpdesk` | blocked | — | Authorized target edition and implementation source were not available. |
| `functional/human-resources` | covered | [EOC-KB-HR-001](../knowledge/functional/human-resources/leave-approval.md) | Verified standard workflow source; actual installed addons, setup and results depend on the identified deployment. |
| `functional/inventory` | covered | [EOC-KB-INV-001](../knowledge/functional/inventory/internal-transfer.md) | Verified standard workflow source; actual installed addons, setup and results depend on the identified deployment. |
| `functional/manufacturing` | covered | [EOC-KB-MRP-001](../knowledge/functional/manufacturing/finished-goods.md) | Verified standard workflow source; actual installed addons, setup and results depend on the identified deployment. |
| `functional/payroll` | blocked | — | Country-specific payroll and Enterprise scope need authorized target evidence. |
| `functional/pos` | planned | — | POS sessions and settlement are outside the current functional slices. |
| `functional/project` | partial | [EOC-KB-PROJ-001](../knowledge/functional/timesheet/task-to-timesheet.md) | Task-to-timesheet workflow; other project processes remain outside current coverage. |
| `functional/purchase` | covered | [EOC-KB-PUR-001](../knowledge/functional/purchase/order-receipt-bill.md), [EOC-KB-PUR-002](../knowledge/functional/purchase/amount-approval.md) | Verified standard workflow source; actual installed addons, setup and results depend on the identified deployment. |
| `functional/purchase/amount-approval` | covered | [EOC-KB-PUR-002](../knowledge/functional/purchase/amount-approval.md) | Amount-based approval boundary and company configuration. |
| `functional/sales` | covered | [EOC-KB-SALES-001](../knowledge/functional/sales/order-delivery-invoice.md) | Verified standard workflow source; actual installed addons, setup and results depend on the identified deployment. |
| `functional/timesheet` | covered | [EOC-KB-PROJ-001](../knowledge/functional/timesheet/task-to-timesheet.md) | Selected workflow coverage for the documented target; runtime and project choices remain unverified. |
| `integration` | partial | [EOC-KB-BE-003](../knowledge/backend/controllers/request-boundary.md) | Web dataset request boundary only; external API and provider contracts require separate evidence. |
| `migration` | planned | — | Project migration scripts, data transforms, and upgrade behavior were not verified. |
| `patterns` | partial | [EOC-KB-CACHE-001](../knowledge/core/cache/prefetch-batch.md), [EOC-KB-INH-001](../knowledge/core/inheritance/extension.md) | Inheritance and batch-read patterns are included; broader patterns remain planned. |
| `performance` | covered | [EOC-KB-CACHE-001](../knowledge/core/cache/prefetch-batch.md) | Batch and prefetch included; no workload certification. |
| `performance/batching` | covered | [EOC-KB-CACHE-001](../knowledge/core/cache/prefetch-batch.md) | Batch reads, caching, and grouped query techniques. |
| `references` | covered | [EOC-KB-REG-001](../knowledge/core/registry/model-registration.md) | Pinned public code links and fingerprints are recorded within claim provenance. |
| `security/access-rights` | covered | [EOC-KB-SEC-001](../knowledge/security/access-rights/access-domains.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `security/groups` | covered | [EOC-KB-SEC-001](../knowledge/security/access-rights/access-domains.md) | Group-based grants and record restrictions. |
| `security/multi-company` | covered | [EOC-KB-SEC-002](../knowledge/security/multi-company/company-visibility.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `security/record-rules` | covered | [EOC-KB-SEC-001](../knowledge/security/access-rights/access-domains.md), [EOC-KB-SEC-002](../knowledge/security/multi-company/company-visibility.md) | Eventual model/operation domains and company restrictions. |
| `testing` | covered | [EOC-KB-TEST-001](../knowledge/testing/odoo-architecture.md) | Odoo model and HTTP case structure. |
| `testing/architecture` | covered | [EOC-KB-TEST-001](../knowledge/testing/odoo-architecture.md) | Verified source-backed knowledge for the documented Community scope and revision. |
| `troubleshooting` | partial | [EOC-KB-REG-001](../knowledge/core/registry/model-registration.md) | Offers a missing-model investigation; broader diagnostics planned. |
| `versions/20.0` | covered | [EOC-KB-ARC-001](../knowledge/core/architecture/module-loading.md), [EOC-KB-ORM-001](../knowledge/core/orm/environment.md) | Verified public Odoo 20.0 baseline; other versions need their own references. |
| `versions/other-series` | planned | — | Exact-version evidence is currently limited to the authorized 20.0 baseline. |

Regenerate the structured view with `python -m eoc knowledge coverage --format json` and review this matrix whenever coverage changes.
