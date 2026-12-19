# Multi-version Community runtime validation

EOC 0.2.0a2 runs a closed synthetic scenario on a local POSIX Docker host. It
does not accept an addon path, arbitrary shell program, database URL, Compose
override, image tag or remote Docker context. The previous approval-bound
Phase 7 native addon remains separate. Production remains blocked.

## Components and flow

```mermaid
flowchart TD
    A[Explicit disposable authorization] --> B[Runtime CLI and limits]
    B --> C[Community profiles and immutable registry]
    C --> D[Verify archive and review target fixtures]
    F[11A facts, rules, knowledge, skills and agents] --> D
    D --> E[Phase 7 local Compose and log transport]
    E --> G[PostgreSQL and verified Odoo CLI]
    G --> H[Install and 12 named tests]
    H --> I[Seed three records]
    I --> J[Upgrade and compare records and permissions]
    J --> K[Transaction and standard module probes]
    K --> L[Optional browser over local loopback]
    J --> M[Verified donor receipts]
    M --> N[11B mapping plan and 20.0 ORM import]
    L --> P[Private evidence and owned cleanup]
    N --> P
    P --> Q[Reconciliation and offline reports]
```

See the [English](phase-11c-quick-start.md) and [Myanmar](phase-11c-quick-start-my.md)
quick starts. The [fixture contract](phase-11c-fixtures.md) records version differences,
source references and limitations of the FAST gates.

## Prerequisites and revision review

Use a new private, empty local project directory. The `qa` and `full` profiles
enable the runner in managed installations and initialized projects. Activating
a profile does not grant execution rights. EOC host Python must be 3.11 or later.
Container Python and PostgreSQL prerequisites are resolved separately.

`eoc runtime list` returns the [registry](../versions/runtime.json), including
the fixed PostgreSQL image. Preload the official image digests in the local
Docker cache using your own image approval process. No pull occurs during
validation. The Odoo container is a dependency environment. Its packaged
Odoo directory is masked. The command launches `/opt/community/odoo-bin`
from the separately reviewed Community snapshot. The server gets exactly
the two standard addon roots and one readonly synthetic addon root.
The registry records separate digests for release metadata, requirements,
package dependencies, CLI, configuration, tests and installation guidance.

For each series, replace REV with the registry commit and collect the public
Community archive from `https://codeload.github.com/odoo/odoo/tar.gz/REV`.
Keep it as `$SOURCES/SERIES/community.tar.gz`. Pin the archive itself because
a commit does not guarantee byte-identical future compression. An archive
digest difference stops validation. Review it separately before any pin
update. Source evidence comes from `https://github.com/odoo/odoo/blob/REV/PATH`
and `https://github.com/odoo/documentation/blob/DOC_REV/PATH`, where DOC_REV is
`documentation_revision` and documentation paths start with `content/`.
Neither the archives nor official addons ship here.

The 16.0–18.0 profiles reuse the official 19.0 Linux dependency image with
its packaged Odoo code masked. This is a dependency choice only. Both 19.0
and 20.0 use their corresponding image as a base. Every target runs its own
pinned source archive and verifies the actual import path. The three older
profiles need additional pure Python wheels. Retrieve the matching filenames
from PyPI on a trusted preparation host. Review them separately and place them
in `$SOURCES/wheels/`. No wheels are installed globally or fetched by EOC.

```sh
python3 -m pip download --only-binary=:all: --no-deps -d "$SOURCES/wheels" decorator==4.4.2 Werkzeug==2.0.2
python3 -m pip download --only-binary=:all: --no-deps -d "$SOURCES/wheels" decorator==5.1.1
```

The registry pins file names and SHA-256 hashes. 16.0 selects decorator
4.4.2 and Werkzeug 2.0.2. 17.0 and 18.0 select decorator 5.1.1. The
adapter mounts only these wheel files read-only and checks their loaded
module paths. The Debian package inventory may show a different system
Werkzeug on 16.0. The observed overlay path records the module actually used.
The images cover the tested module set, without certification for optional
connectors or exact equality to all pip requirements.

| Community | Minimum Python | Minimum PostgreSQL | Demo exclusion | List architecture |
| --- | --- | --- | --- | --- |
| 16.0 | 3.7 | 12 | `--without-demo=all` | tree with attrs |
| 17.0 | 3.10 | 12 | `--without-demo=all` | tree with expressions |
| 18.0 | 3.10 | 12 | `--without-demo=all` | list with expressions |
| 19.0 | 3.10 | 13 | `--without-demo` | list with expressions |
| 20.0 | 3.12 | 16 | `--without-demo` | list with expressions |

These are reviewed lower bounds, not a claim that every interpreter, dependency
or database combination works. The environment probe checks the actual release
path and hash, Python and PostgreSQL versions, core imports, selected Debian
library versions and CPU architecture. A successful run verifies the paths it
used. Optional packages, PDF rendering and unrelated modules need separate tests.

## Run and inspect

```sh
eoc runtime doctor --sources "$SOURCES"
eoc runtime validate --project "$PROJECT" --sources "$SOURCES" \
  --versions 16.0,17.0,18.0,19.0,20.0 --concurrency 1 \
  --authorize-disposable --browser
eoc runtime status --project "$PROJECT"
eoc runtime evidence --project "$PROJECT" --run-id "$ID"
eoc runtime matrix --project "$PROJECT"
eoc runtime report --project "$PROJECT" --format html > matrix.html
eoc compatibility reconcile --project "$PROJECT"
eoc compatibility coverage
```

Use `--version 19.0` for a single run. Use `--format json`, `markdown` or `csv` for
data exports. Read-only reports do not probe Docker. An empty report has no
runtime evidence. Host detection alone leaves platform qualification unverified.
A missing browser run or incomplete target mapping yields partial coverage.
The validation command returns 0 for PASS, 1 for FAIL, 2 for invalid invocation,
3 for BLOCKED, 4 for PARTIAL and 130 on a handled interrupt. Inspect each stage
even when the aggregate is unsuccessful.

Browser verification requires a trusted local Node.js, `playwright-core` and Chrome
or Playwright Chromium on the host. Supply a reviewed absolute `NODE_PATH` if
the package is outside normal module resolution. The adapter receives a fresh
password through stdin, opens isolated contexts, restricts navigation and assets
to the loopback origin and stores only check flags, browser version and error
counts, search counts and lifecycle states. The reference search checks the exact
original and every expected prefixed import. It also rejects extra rows.
The state badge is sampled before and after reloading the same record. A stale
badge after up to ten 100 ms waits yields PARTIAL even with a correct saved
value. A wrong saved state fails the journey. The adapter does not save
screenshots, browser storage, URLs or console messages.
An internal network has no published ports. A temporary IPv4 listener forwards
framed streams via a single owned Docker exec to the same container's loopback
port 8069. Other local processes can attempt loopback connections. Use a trusted
single-user host. No Docker socket is mounted.

## Limits and recovery

| Option | Default | Allowed | Scope |
| --- | ---: | --- | --- |
| `--concurrency` | 1 | 1–2 | Independent versions, with the mapping target last |
| `--timeout` | 300 | 10–1800 | Seconds per test operation |
| `--initialization` | 180 | 30–900 | Seconds per extraction or database startup |
| `--storage-mb` | 3200 | 512–8192 | Source staging payload in MiB |
| `--log-mb` | 4 | 1–4 | Captured output per operation and Docker log rotation in MiB |
| `--memory-mb` | 2400 | 1024–4096 | Per Odoo container in MiB |

The concurrency budget includes 960 MiB per database and rejects totals over
7200 MiB. Each Odoo container has a two CPU limit, 256 PID limit and 384 MiB
temporary filesystem. Browser memory, host tools, Docker cache, volumes and
filesystem overhead remain outside these limits. The staging check reserves
a conservative extraction allowance before running tar and verifies actual bytes
after extraction. Database and browser filestore sizes are samples before cleanup.
Peak cgroup samples cover individual CLI invocations. Do not add individual peaks
as though they were simultaneous host memory measurements.

Each execution uses a fresh 128-bit identifier and private
`.eoc/runtime/ID.json` receipt. The project, database, labels, exact identifiers,
private workspace marker and local lease constrain removal. Receipt writes
use same-directory atomic replacement. Never move, edit or trust foreign
receipts. They are local audit records without cryptographic signatures.
A process interrupt triggers cleanup through a finally block. If a power loss,
termination or daemon outage leaves a running receipt, confirm the owner in
`eoc runtime status`, restore Docker access, then use the same project.

```sh
eoc runtime cleanup --project "$PROJECT" --run-id "$ID" --authorize-disposable
```

A held lease, changed identity, crossed project or foreign label stops recovery.
Never prune Docker to recover these runs. The receipt remains available even
after cleanup. Machine-local source caches are separate operator inputs.

## Evidence boundaries

Each install and update must emit a database-specific zero-failure summary
and every named asset test exactly once. Web wrappers can affect the total.
A shell observation verifies the module, revision, models, fields, views, action
and menu and uses ordinary test principals. The two revisions must agree on the
three complete synthetic records. Negative cases use savepoints. Parallel
transactions use distinct PostgreSQL connections and overlapping work.
The standard module stage confirms installation and registration. Only purchase
has a threshold workflow in this matrix.

For 19.0, 18.0 and 16.0 to 20.0, the application transfer uses a cleaned source
run's validated export and fresh mapping proposals. The target assigns new IDs.
Compare names, selections, relations, archive flags, totals, currency and counts.
No major-version database migration or production service is involved.
See [reconciliation](phase-11c-reconciliation.md) for scoped findings and the
fixed comparison cohort. Enterprise is blocked without independently authorized
sources and a matching runtime. Synthetic edition checks grant no rights.

See [platform operations](phase-11c-platform.md), [CI](phase-11c-ci.md) and
[lint decisions](phase-11c-lint.md). The local alpha is unsigned. Hosted
workflows, publishing, production operations and Phase 12 remain outside scope.

## Join local platform probes

Use `scripts/validate_phase_11c_platform.py` on the intended machine in a
private test directory. Preserve the JSON result and record how the machine was
provisioned. A Docker wrapper should add the execution mode, network and verified
cleanup. After reviewing the receipts, assemble the dashboard in a new directory.

```sh
python3 -B scripts/assemble_phase_11c.py \
  --project "$PROJECT" --wheel "$WHEEL" \
  --platform "$MAC_REPORT" --platform "$ARM_REPORT" --platform "$X86_REPORT" \
  --output "$NEW_REPORT_DIRECTORY"
```

Supply only existing platform receipts. The assembler checks the build, wheel
digest, timings and lifecycle outcomes. Missing platforms stay untested.
Receipt contents still require a trusted local producer. Do not ingest external
attestations or customer artifacts. The platform probe and matrix can run on
different machines. The runtime host is recorded separately for each Odoo run.

For exact public archives the runtime also invokes the existing EOC source
detector on the staged tree, then verifies 27 Phase 11A and 42 Phase 11B file
hashes per series. The sets overlap. The separate archived fixture context
exercise uses synthetic version markers to reproduce deterministic results.

## Phase 12B.2 · Recover missing transfer evidence

For triage, use the compact evidence view. It retains the revision, stage
outcomes, native test counts, cleanup, transfer links and individual browser
outcomes. Open full evidence for warnings, discrepancies and failed checks.
Keep full private receipts available for reconciliation.

```sh
python3 -m eoc runtime evidence --project "$PROJECT" --compact
python3 -m eoc runtime evidence --project "$PROJECT" --run-id "$RUN_ID"
```

Recovery accepts a cleaned partial 20.0 Community browser run whose sole
incomplete stage was transfer because all three source receipts were missing.
Inspect the original first. Supply the exact archives and wheels described in
the [quick start](phase-11c-quick-start.md). With explicit authorization for
four fresh disposable databases and their cleanup, run the following for a
three-journey target. Omit `--stability` for a single-journey original.

```sh
python3 -m eoc runtime validate --project "$PROJECT" --sources "$SOURCES" \
  --recover-transfer "$RUN_ID" --browser --stability --authorize-disposable
```

The command checks prerequisites and runs 19.0, 18.0 and 16.0 serially
with one browser journey each. It then repeats 20.0 with the original cohort
size. Each database runs the standard fixture, install and upgrade tests,
access, company and purchase probes. Recovery stops on any unsuccessful
batch. The final audit checks fresh identities, source run links, target
fixture hashes and reconciliation against pinned compatibility facts.
A confirmed result covers only the selected synthetic scenarios. Review
browser diagnostics, including worker errors, independently.

No failed mutation is replayed against an existing database. The original
receipt remains in project history. For any other failure, retain the
evidence and investigate the affected stage before authorizing a new run.
This command never edits business addons or executes database migrations.
