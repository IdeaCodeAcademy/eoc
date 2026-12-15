# Phase 11A multi-version architecture

One Python installation serves independent projects. The code that runs EOC
requires Python 3.11 or newer. Each Odoo deployment needs its own reviewed
Python, PostgreSQL, dependencies, Docker image and addon paths. This phase
does not select those runtime dependencies or execute migrations.

```mermaid
flowchart TD
    Client["CLI, Codex or read-only MCP"] --> Policy["Installation profile and authorized project"]
    Policy --> Detect["Resolve series, edition and evidence"]
    Source["Local release, Git, Compose, manifests"] --> Detect
    Metadata["Optional local runtime and MCP observations"] --> Detect
    Detect -->|Conflict| Stop["Return declarations and resolution advice"]
    Detect -->|Resolved target| Select["Apply exact series, edition and revision filters"]
    Registry["Version registry and Community evidence"] --> Select
    Select --> Catalog["Rules, knowledge, skills and agents"]
    Select --> Index["Project-specific source index and file fingerprints"]
    Select --> Memory["Reviewed memory and migration direction"]
    Catalog --> Context["Bounded context and workflow planning"]
    Index --> Context
    Memory --> Context
    Select --> Checks["Static compatibility and quality gates"]
    Index --> Checks
    Context --> Human["Human review and separate runtime evidence"]
    Checks --> Human
```

See the [CLI and MCP reference](phase-11a-cli.md), [selection and authoring guide](phase-11a-selection.md),
[addon checks](phase-11a-quality.md) and [Myanmar quick start](phase-11a-quick-start-my.md).

## Registry and evidence

The [registry](../versions/registry.yaml) uses JSON-compatible YAML. Each key
is a literal series. The profile binds a tier, policy, immutable revision,
identity and limitations. The policy supplies all twelve capability states.
`eoc versions show SERIES` joins the profile to its public repository,
observation date, modules, file count, named subjects, rules, knowledge,
skills and documentation references. `versions evidence` includes the file
inventory and complete fact records. The [implementation inventory](../versions/sources.json)
and [legacy sample](../versions/legacy.json) are historical evidence. Use
[exact differences](phase-11a-differences.md) to review transitions.

| Tier | Community | Samples per series | Technical claim boundary |
| --- | --- | --- | --- |
| P0 | 20.0, 19.0, 18.0 | 27 source files and 10 documentation files | STATIC_VERIFIED for sampled subjects |
| P1 | 17.0, 16.0 | 27 source files and 10 documentation files | STATIC_VERIFIED for sampled subjects |
| P2 | 15.0, 14.0, 13.0 | Release and three purchase files | DETECTION_ONLY |
| P3 | 12.0, 11.0 | Release and three purchase files | DETECTION_ONLY |
| Outside registry | Any other valid series | None | UNSUPPORTED |

For sampled Community targets, version detection is STATIC_VERIFIED.
Edition detection, parsing, rules, knowledge, skills, agents and gates are
PARTIALLY_VERIFIED. Migration analysis is EXPERIMENTAL. Runtime install,
upgrade and Enterprise source are NOT_VERIFIED. For legacy profiles every
capability beyond series detection is NOT_VERIFIED. No profile has
FULLY_VERIFIED status. These are EOC support levels independent of vendor
support. See the [per-ID applicability matrix](../evaluations/phase-11a-catalog.json).
The Phase 0 `eoc.yaml` and its schema retain the repository's 20.0 design
default. Project targets live in project settings. The [dependency inventory](phase-11a-version-inventory.md)
describes pre-existing assumptions and retained compatibility defaults.

### Fact contract

Each [fact](../versions/facts.json) has a stable `id`, subject, one of 17
categories, explicit version and edition lists, repository revision, relative
path, positive line number, symbol, method, status, summary and typed JSON
value. `first_verified` and `last_verified` refer to the exact sampled series.
No interpolation is allowed. Alternatives, limitations and rule, knowledge
and skill IDs record applicability. The validator checks uniqueness, references,
source paths, pinned identities and mandatory subjects. Source hashes verify
the recorded file bytes. A line match alone cannot validate the interpretation.

To add a version, review authorized local files first, resolve a public commit
and record digests for the inspected files outside the distribution tree.
Add a detection profile before expanding technical guidance. Review release
metadata and edition assumptions. For sampled support, add matching documentation
pins and individual source observations, targeted procedures, positive and
negative fixtures, gate conventions and matrix expectations. Review the
explicit allowlist in `eoc/target_selection.py` and the access profiles. Keep
legacy releases in the detection policy until that work is complete. Preserve
accepted pins. A revision change requires a separate review of every related
fact, dependent procedure, regression and evidence receipt. Archive previous
observations. Rebuild the manifest if the file list changes.

```sh
eoc versions validate
python3 -B scripts/verify_phase_11a_sources.py --sources /authorized/core-samples \
  --documentation /authorized/documentation-samples
python3 -B scripts/demonstrate_phase_11a.py --check
python3 -B scripts/evaluate_phase_11a.py
```

The two local sample directories contain one subdirectory per series with
the paths from the corresponding inventories. The [source verification receipt](../evaluations/phase-11a-source-proof.json)
records digests checked, positions and selected declaration checks. The
[detector observations](../evaluations/phase-11a-detection.json) record actual
release file samples. No checkout is bundled.

## Evidence precedence and uncertainty

1. Resolve the authorized root and validate EOC ownership. Local explicitly
   selected configuration takes precedence over the base discovery file.
2. Parse a literal `version_info` tuple or list, then compare recognized
   Community Git commits. An unmatched revision stays visible and makes
   revision-specific guidance historical. Source files are never imported.
3. Consider individually supplied runtime and MCP observations, configured
   target and requested comparison in that order. The first observation
   determines the confidence basis only when authoritative series agree.
   Conflicts suppress the resolved series. Even matching user-supplied
   metadata cannot prove that an installation or upgrade passed.
4. Compare literal Git branch and Docker image hints. Mismatches require
   review. Variable expansion, image digest lookup and general YAML
   interpretation are outside the detector. Addon versions can flag drift.
   Branches, images and manifests alone leave the series unknown.
5. A legacy command used outside an identified project can retain a provisional
   20.0 Community default. Use detection first, configure the project or pass
   explicit flags. Reconcile missing evidence before applying a recommendation.

| Observation | Resolution | What remains unknown |
| --- | --- | --- |
| Community release without private roots | Community source layout | Running edition, modules and effective permissions |
| Explicitly registered Enterprise roots | Enterprise-capable or mixed layout | Installed modules, access rights and licensing |
| Community with custom or OCA addons | Community with independently scoped roots | Configuration, selected dependencies and runtime |
| Dependency on `web_enterprise` or a named private module | Report dependency, conflict with a Community target | Whether that module is installed or authorized |
| Supplied runtime or peer edition and module list | Record separately and reject disagreement | Independent verification and licensing |
| No decisive evidence | Unknown edition, labeled Community-only comparison where applicable | Edition-dependent implementation claims |

Manifest discovery is bounded to 500 inspected non-core manifests and uses
literal parsing. A partial scan or an unrecognized private dependency cannot
establish absence. No proprietary code is in the registry or distributions.

## Project and revision isolation

Keep separate working directories and initialize each project locally.
Each index binds project identity, root order, repository identity, edition,
series, parser version, branch, revision, file stamps and content fingerprints.
The original `.eoc/source.sqlite3` remains the 20.0 Community index. Other
targets use `.eoc/source-SERIES-EDITION.sqlite3`. Switching targets preserves
other databases. A changed branch or revision makes previous observations
stale. Rescan after changing sources. Separate worktree paths have separate
identities. The confined reader does not follow Git pointer files outside
an authorized tree. In linked worktrees the branch and commit may therefore
remain unknown. Validate them separately. No shared global index is used.

Memory requires the existing project scope, approved activation, matching
target and current evidence. Use multiple versions only for reviewed common
principles. For a directional `migration_lesson`, set `migration_from` and
`migration_to` together, choose distinct series and use only the destination
in `versions`. Retrieve with `eoc memory search asset --version 20.0 --edition community --migration-from 19.0`.
Normal retrieval excludes directional lessons. Review legacy undirected
records before transfer. A lesson conveys no execution permission.

Workflow inputs for earlier targets require an explicit edition. The CLI
binds initialized projects and rejects reuse of a ledger across targets.
The selection engine can guide analysis without authorizing an implementation.
The original MCP profiles remain available. Enable version tools only in the
intended project. Never send private source, raw indexes, tokens or customer
records to a model or publish them in an evidence receipt.
