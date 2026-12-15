# Human approval request · Corrected asset design v2

Review the revised native Architect design for the existing disposable asset workflow. Approval applies only to the exact artifact below. The ledger is `WAITING_APPROVAL` with zero approval records. Analyst and Source Researcher results, the original design, and the original audit records are retained.

| Binding | Value |
| --- | --- |
| Run | `run-3a10c1eb409d41e19c734aee6813c78e` |
| Stage | `approve-design` |
| Corrected artifact | `f4d32ae5e69849c044b6c34ef52aa0b52abeae0ad99f4560fb3114869a16dc93` |
| Original artifact | `78dbcaa19d5e838110d7bc44da2e56f6779cd5ea874d2a8e7edf014e765e0aa1` |
| Corrected approval binding | `3d91779a9c3f8d0ae21000497befc738ed7e6a0e0732952b6f2d73cd363f27cd` |
| Source | Odoo 20.0 Community `3cd2912ec1fd23193316157c1fa0001226b5cda0` |

## Planned changes and security

The design scopes future changes to the standalone `eoc_demo_asset_register` addon, with a base-only manifest, model and lifecycle guards, group XML before its access CSV, view and navigation XML, tests and README. The original design proposed `security/ir.model.access.csv` and anticipated company reassignment. The corrected design uses `security/ir.access.csv`, a named-group grant for create, read and update, and a separate group-less all-operation restriction over selected companies. It enforces authorized company selection at creation and makes saved asset company immutable. The record lifecycle stays draft → active → retired and references stay unique per company. Exact native outputs and comparison (private operator archive, `phase-6-1-remediation-design.json`)

The pinned Purchase manifest demonstrates group definitions before the access CSV; it lists some views before that CSV. The proposed group → CSV → views ordering is verified by the actual independent asset fixture. This clarifies the source attribution in the unmodified native design. [Pinned Purchase manifest](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L10-L35)

Expected tests cover fields, ORM and button transitions, nonnegative amounts, per-company uniqueness, authorized and unauthorized company contexts, views/menu and both fresh installation and same-version upgrade. The previously executed independent module matches the declaration schema, group grant, global restriction and manifest order. It establishes reference fixture behavior only. Native implementation and runtime, persisted-record and XML ID continuity across an upgrade, concurrent activation, browser behavior, Enterprise and legacy database migration remain unverified. [Pinned source](phase-6-1-security-source.md) · [Reference runtime](phase-6-1-module.md)

## Operator commands

Execute from the EOC repository with the existing project ledger at the indicated path. These commands are for a human who approves the corrected design. The first checks the exact artifact hash before the decision. The second resumes the existing manual run and can prepare the next stage package.

```sh
python3 -m eoc workflows approve run-3a10c1eb409d41e19c734aee6813c78e \
  --project /private/tmp/eoc-p61-native.v4ddOg --stage approve-design --actor operator \
  --artifact-sha256 f4d32ae5e69849c044b6c34ef52aa0b52abeae0ad99f4560fb3114869a16dc93

python3 -m eoc workflows resume run-3a10c1eb409d41e19c734aee6813c78e \
  --project /private/tmp/eoc-p61-native.v4ddOg --workflow-config workflows.local.yaml
```

The ZIP includes the evidence export and approval request. The live ledger and exact project identity remain in the existing local project.
