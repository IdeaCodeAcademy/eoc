# Phase 6.1 independent native-addon QA

These validation sources exercise the actual standalone addon produced under the Phase 6.1 approved native workflow. The prior independently authored reference fixture stays in its separate example. The workflow implementation and review evidence identify the native addon and its SHA-256 inventory.

| Source | Function |
| --- | --- |
| `oracle.py` | Odoo shell program. Exercises selected ordinary users, company isolation, rejected state transitions and amounts, effective menu visibility, and a nonempty upgrade snapshot. |
| `concurrency.py` | Odoo shell program. Runs four simultaneous two-connection PostgreSQL scenarios and records snapshots, lock observations, outcomes, and durable values. |
| `compose.yaml` | Pinned Docker images and project-owned internal DB/network/filestore. |
| `runtime.py`, `qa_run.sh` | Exact bounded execution tools from the local evaluation. The ordinary launcher accepts no arguments, and a module and script digest select one fresh QA database. |
| `mount_proof.py`, `verify_source.py` | Verify the container-visible native bytes and the public Community source Git blob IDs. |

The observed commands and local run scope are recorded in the [runtime evidence](../../evaluations/phase-6-1-final-runtime/runtime-report.json). An operator can replay in a newly authorized disposable workspace by staging the exact native module under the runtime tool's explicit native origin, putting the verified public Odoo tree under `pinned/`, and creating an empty `no-packaged-odoo/`. Place the three Odoo/Python inspection scripts in `qa/` and the Compose file, runtime driver, and launcher at the disposable workspace root. The source verifier uses the original public archive and Git shard locations from this evaluation. Set up a private `throwaway.env` containing only a freshly generated local PostgreSQL secret in `EOC_QA_DB_PASSWORD`.

The runtime driver checks the archive proof and staged addon inventory. `runtime.py stage` prepares a separate read-only-on-mount addon copy. `qa_run.sh` then exercises an isolated fresh database with test-tagged installation, direct ORM, concurrency, committed synthetic upgrade seed, module upgrade with its tagged tests, and post-upgrade field/identity/authorization comparisons. Its fixed rules require `desktop-linux` and stop outside that isolated target. The operator must authorize any changed project path or Docker context before replay. The previous local database and its synthetic records need no reuse.
