# Pending approval · Asset register design

`WAITING_APPROVAL` for the exact Odoo 20.0 Community synthetic design. No approval has been recorded. The native workflow has not authorized development.

- Workflow run `run-3a10c1eb409d41e19c734aee6813c78e`
- Gate `approve-design`
- Architect result `art-4098c61a96f3428398ee3a97e82bb1d7`
- Design artifact binding `sha256:78dbcaa19d5e838110d7bc44da2e56f6779cd5ea874d2a8e7edf014e765e0aa1`
- Approval binding digest `19f7c73fc30780f502cb1cf39b6fb7ea6d78eca210c1e43a23defed52e96bec2`
- Native output SHA-256 `91b3db08751024eb9059d627d47b6e89a7fe8857a750154928d46a551e36aa34`

The Architect listed `security/ir.model.access.csv`. The pinned Community 20.0 tree and actual fixture installation use `security/ir.access.csv`. Correct and revalidate that convention in a new design artifact before approval. The observed native artifact and its binding are retained unchanged. [Pinned Purchase access file](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv)

The Architect proposed validating a company reassignment before accepting it. The offline fixture makes the company of an existing record immutable. A human decision on this native artifact should resolve that distinction before any workflow implementation. The recorded Docker results refer to the offline fixture.

## Native design content

### Module structure

- Propose one standalone addon, eoc_demo_asset_register. Maintenance and Stock overlap with the demo but are not required by AC-01 through AC-07.
- Use __manifest__.py and package initializers, models/asset.py, security/asset_security.xml, security/ir.model.access.csv, views/asset_views.xml, tests/test_asset.py, and README.md.
- AC-06–07: Provide list, form, and search views, a list-first window action, and a group-restricted menu. Search by name or reference and show Activate and Retire only in their applicable states. Use translatable labels and document installation, use, and tests.
- Design only. Human approval for implementation remains pending.

### Data model

- AC-01: Store name, required reference, category, responsible res.users user, purchase date, monetary purchase amount, res.currency currency, required res.company owner, and state. Assume a text category and default to the owning company's currency when omitted.
- AC-02–03: Use database constraints for UNIQUE(company_id, reference) and purchase_amount >= 0. The research identified the pinned ORM Constraint class as a candidate.
- AC-04: Require draft on create. Centralize transition validation in the model for both button actions and direct ORM writes. Allow draft to active and active to retired, with retired terminal.
- AC-04: Check transitions for every affected record and revalidate persisted state under concurrent writes before applying a transition.

### Security design

- AC-05: Grant a dedicated internal asset group read, create, and write. Assume deletion is outside the requested workflow and grant no unlink access.
- Apply a global company_id in company_ids record rule across CRUD, with company ownership required and no shared records. The pinned Purchase rule is the research precedent.
- Use caller permissions for model actions. On create or company reassignment, validate the destination against the caller's enabled companies and require write access to the source record before reassignment.
- Use automatic ORM company consistency for the responsible user relationship and verify that the user belongs to the asset company. Use the owning company's context for company-specific defaults after authorization.

### Dependencies

- Proposed exact Community manifest dependencies: ["base"]. It supplies res.company, res.users, res.currency, groups, and access-rule models.
- The demo requires no Maintenance, Stock, Accounting, Enterprise, OCA, or third-party runtime dependency.
- The research is static evidence for Odoo 20.0 Community commit 3cd2912ec1fd23193316157c1fa0001226b5cda0. The final manifest, effective addon paths, installed overrides, and runtime behavior remain unverified.

### Test strategy

- AC-01–03: Use TransactionCase to verify field persistence and initial draft state, same-company duplicate rejection on create and write, cross-company reference reuse, acceptance of zero and positive amounts, and rejection of negative amounts on create and write.
- AC-04: Test both valid button transitions and direct ORM writes. Reject non-draft creation, skipped and reverse transitions, every transition out of retired, and invalid transitions in a mixed-state batch.
- AC-05: Exercise company-A-only, company-B-only, dual-company, and ungrouped users. Cover search, direct read and write, denied create and reassignment into a disabled company, incompatible responsible users, active-company switching, and denied unlink.
- AC-06–07: Verify action, menu, and view registration in automated tests and exercise navigation, search, and button visibility in a UI check. Follow the README on a fresh disposable Odoo 20.0 Community database. No tests were executed.
