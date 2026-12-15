# Phase 6.1 independent native review

The review sessions were independent of the corresponding developer sessions. Each review identified the exact candidate and verified its files. The final review accepted the final implementation for dedicated runtime testing.

## Initial native addon

- Addon SHA-256 51eedea84b24f4099f3b78c5dbf8c72657949d5685fff7e719ebc087d7b52d3c
- Full new-file diff SHA-256 360e80f9ada61de3ff3bc63f18546cd7ebfa9dbc7097ddfdd61bff0e5c2f75bb
- Native reviewer child 01a277ca-a561-7830-8b37-f8ec2e8e1971

- REVIEW_CHANGES_REQUIRED

- HIGH | eoc_demo_asset_register/models/asset.py:76 | Asset._check_state_transition | The exact diff calls asset._lock_for_update(). The supplied ORM evidence for Odoo 20.0 pin 3cd2912ec1fd23193316157c1fa0001226b5cda0 identifies lock_for_update() and try_lock_for_update() as the available APIs. | Every nonempty state write reaches the unsupported call before transition validation. Valid activations and retirements fail through direct ORM writes and both form buttons. This is a static finding. | Call the supported lock_for_update() API in ascending ID order, then invalidate state and validate the full batch. Preserve the caller's access check before locking. | Run the existing lifecycle and mixed-batch tests at the pin. In two independent PostgreSQL transactions, attempt to activate the same draft. Assert that only one activation succeeds and that a fresh retry after any serialization failure rejects the now-invalid transition.

- LOW | eoc_demo_asset_register/tests/test_asset_register.py:203 | TestAssetRegister.test_ordinary_users_and_selected_companies | The dual-company user test switches company selection and checks search results. Its direct read and write denial assertions use single-company users only. | The suite could miss a regression that scopes direct reads or writes to all companies available to a dual-company user instead of the current selection. | Extend the selection loop with direct reads and writes using known record IDs for the selected and unselected companies. | Under A-only and B-only selections, assert that the dual-company user can read and update the selected record and receives AccessError when reading or updating the unselected record. Repeat for assets and categories.

- LOW | eoc_demo_asset_register/tests/test_asset_register.py:233 | TestAssetRegister.test_action_and_views | The test checks action metadata and parsed view XML. It does not exercise effective menu visibility, list-to-form navigation, or client evaluation of the button conditions. | A passing test leaves the approved browser workflow unverified. | Record a disposable-database browser acceptance check for users with and without the Asset Register User group. | Open the menu as an authorized user, find the same asset by name and reference, open its form from the list, and verify the Activate and Retire buttons across draft, active, and retired states. Confirm that the menu is hidden for the user without the group.

- INFO | eoc_demo_asset_register | Review scope and provenance | A separate native reviewer agent that did not author the change regenerated the new-file diff and matched SHA-256 360e80f9ada61de3ff3bc63f18546cd7ebfa9dbc7097ddfdd61bff0e5c2f75bb. All 11 blob IDs and per-file SHA-256 hashes matched. The pinned core checkout was unavailable in the authorized workspace, so the framework contracts came from the supplied source evidence and local fingerprints. | Static review covered all 11 files, including fields, access rules, create defaults, company immutability, relations, SQL constraints, lifecycle concurrency, views, manifest ordering, and tests. | Runtime verification remains pending. | Measure clean installation, populated same-version upgrade with record and XML ID continuity, effective access, concurrent reference uniqueness, and lifecycle concurrency at the pinned revision.

## First correction

- Addon SHA-256 ba5acbadc9e9d29dbbdc13099b4510d3a6e46ea6f6b649738471af1c11cd65ad
- Full new-file diff SHA-256 4c6236f9ba973ab1d1b4c9abe29f6d7bbddf3c8ff4f1f30c0ef8963cec55b3a5
- Native reviewer child 01a277cf-90a8-70b3-af80-1eb8600ba9b4

- REVIEW_ACCEPTABLE

- LOW | eoc_demo_asset_register/tests/test_asset_register.py:227 | TestAssetRegister.test_company_creation_and_immutability | The suite exercises explicit destinations, context defaults, and a mixed batch. It has no case where a stored ir.default supplies the destination company. The implementation validates the values returned by the ORM's default-resolution hook. | A future change to the hook or its caller could break stored-default isolation without failing these tests. | Add a stored-default case using the pinned ORM. | Set a stored company default of B for a user with only A selected, create with company_id omitted, and verify AccessError and no inserted row. Repeat for categories.

- INFO | eoc_demo_asset_register | Scope and provenance | A separate native review agent that did not author these bytes matched the bound design artifact SHA-256 f4d32ae5e69849c044b6c34ef52aa0b52abeae0ad99f4560fb3114869a16dc93, all 11 candidate file hashes, and the independently regenerated diff SHA-256 4c6236f9ba973ab1d1b4c9abe29f6d7bbddf3c8ff4f1f30c0ef8963cec55b3a5. Python, XML, and CSV parsed on a read-only checkout with an empty Git baseline. | Static scope covered stored fields, relations, SQL constraints, selected-company access, immutable company, default resolution, lifecycle, views, load order, and tests. Framework contracts were reviewed using the supplied source evidence for Odoo 20.0 Community at 3cd2912ec1fd23193316157c1fa0001226b5cda0. | The review found no blocking static defect. | Run the post-install suite on a fresh database and a separate populated same-version upgrade, verifying data, XML IDs, constraints, and effective access.

- INFO | eoc_demo_asset_register/models/asset.py:58 | Asset.write and Asset._check_state_transition | The prior unsupported lock call was replaced with lock_for_update(). State writes check caller access before locking, then invalidate cached state and validate the whole batch before delegating to the ORM. The revised tests add a successful batch after a rejected mixed-state batch and direct read and write assertions under both single-company selections for a dual-company user. | Under repeatable read, lock contention or serialization failure can interrupt a competing transition. A fresh retry checks the updated state and rejects an invalid transition. The database uniqueness constraint is the final arbiter for competing same-company references. | Preserve these guarantees in runtime validation. | Race two activations of one draft and two writes using the same company and reference in independent transactions. Verify one commit per race, rejection on a fresh retry, and successful reference reuse in another company.

- INFO | eoc_demo_asset_register/README.md:36 | Browser acceptance | The README now records the browser workflow and the automated test inspects the action and view definitions. | Effective menu visibility, list-to-form navigation, search, and state-dependent button rendering remain pending at runtime. | Record browser evidence on the disposable database. | As an Asset Register User, search by name and reference, open the result, and confirm the buttons through draft, active, and retired. Verify that an internal user without the group cannot see the menu.

## Final native addon

- Addon SHA-256 bca1d628f7fc4199849daceb1e15aae8d676479011862876dd24a73676536d1c
- Full new-file diff SHA-256 4727a6c9f589ab12d3c696777e906a166ca7b710807e053ad84b1eb402126b88
- Native reviewer child 01a277d9-0de5-73a1-9962-44b0385d74b5

- REVIEW_ACCEPTABLE

- RESOLVED | eoc_demo_asset_register/tests/test_asset_register.py:253 | test_action_and_views | The test reads window action, menu and view metadata through the administrator fixture, clears the cache, and loads all three views as an ordinary Asset Register User. The correction changes no production permissions. The previous AccessError is addressed in the test code. A clean-install rerun is pending.

- LOW | eoc_demo_asset_register/models/asset.py:71 | _check_state_transition | The guard sorts records and acquires one row lock per asset before checking state. | Large direct ORM batches incur one lock query per asset. | Consider a supported batch lock only if profiling shows a material cost and the API can preserve lock ordering and reject partial lock acquisition. | Compare query counts on a representative batch and rerun the two-transaction lifecycle check.

- REVIEW SCOPE | Reviewed all 11 addon files against the approved design and acceptance criteria in a separate native reviewer child from the implementing child. All file hashes matched the canonical module fingerprint and the locally regenerated full diff matched SHA-256 4727a6c9f589ab12d3c696777e906a166ca7b710807e053ad84b1eb402126b88. The review covered normalized create defaults, selected-company permissions, company immutability, relation checks, SQL reference and amount constraints, lifecycle transitions, manifest ordering, views, action, menu, tests and documentation. Found no unresolved High or Critical defect or objectively unmet mandatory implementation criterion.

- RUNTIME PENDING | Rerun the clean-install TransactionCase suite and confirm the corrected view test passes. Verify a populated same-version upgrade, including records, XML IDs, constraints and effective access. Use separate PostgreSQL transactions to check lifecycle and duplicate-reference races. A lock or serialization failure followed by rejection on a fresh retry is consistent with lifecycle enforcement. Effective menu visibility, list-to-form navigation, name and reference search, and button visibility through the browser were unexecuted in this review.

[Runtime tests and earlier failures](phase-6-1-final-runtime.md) · Full native and workflow evidence (private operator archive, `phase-6-1-final-workflow.json`)
