# EOC 0.2.0a1 · Migration assessment

The local CLI compares static declarations, proposes review work and exports evidence.
It never opens an Odoo database, imports addon code, edits an addon, invokes an upgrade
service or schedules migration work. The build is unsigned and production remains blocked.
Use the [product and recovery guide](phase-11b-product.md) for installation.

## Architecture

```mermaid
flowchart TD
  C[Project and operator settings] --> L[Source identity and scope]
  C --> R[Target identity and scope]
  L --> I[Phase 3 inventory, parser and incremental SQLite indexes]
  R --> I
  I --> S[Source and target immutable snapshots]
  F[Revision-bound Phase 11A facts] --> D[Directional declaration comparisons]
  S --> D
  P[Pinned public sample metadata] --> D
  D --> G[Dependency graph and impact]
  D --> M[Feature, edition and data reviews]
  G --> M
  M --> B[Risk factors, ranges and ordered packages]
  K[Knowledge, quality checks and opt-in project lessons] --> H[Handoffs and regression plan]
  B --> H
  H --> O[CLI and local report formats]
  H --> T[Opt-in read-only MCP projections]
  O --> A[Human assessment and acceptance]
  T --> A
```

The comparator operates on metadata. The graph links an addon to its requirements.
The planner keeps missing evidence, covered declarations and business acceptance
separate. Both endpoint roots are resolved under one explicitly selected project.

## Quick comparison without local Odoo sources

Run these commands outside any project with a default `migration.yaml` to select
the small offline reference set. All comparisons are directional.

```sh
eoc compare --from 16.0 --to 20.0 --module purchase
eoc compare model purchase.order --from 19.0 --to 20.0
eoc compare field purchase.order amount_total --from 16.0 --to 20.0
eoc compare method purchase.order button_confirm --from 19.0 --to 20.0
eoc compare security --from 19.0 --to 20.0
eoc migration analyze --from 16.0 --from-edition enterprise --to 20.0 --to-edition community
```

Offline samples contain a selected subset of Community declarations and verified
compatibility facts. They carry no project installation or Enterprise evidence.
An unsupported version, unknown symbol or unavailable endpoint remains unverified.
A reference request using the Enterprise label still has only public metadata.
The project-specific CLI and server never silently replace configured roots with samples.

## Project format and workflow

Choose a dedicated local analysis directory. Put authorized read-only checkouts under
it and keep reports and private state outside them. Use `--project PATH` on each command
if working elsewhere. Run `eoc migration init --from-edition enterprise` once to create
an example without overwriting existing data. Edit this UTF-8 file using the strict JSON
subset of YAML accepted by EOC. General YAML tags, aliases and unquoted keys are unsupported.

```json
{
  "migration": {
    "name": "sample-16e-to-20c",
    "source": {
      "version": "16.0",
      "edition": "enterprise",
      "core_path": "source/odoo",
      "enterprise_path": "source/enterprise"
    },
    "target": {
      "version": "20.0",
      "edition": "community",
      "core_path": "target/odoo",
      "oca_addons": ["target/oca"]
    },
    "custom_addons": ["custom-addons"],
    "behavior": {"read_only": true, "include_oca": true, "include_tests": true},
    "options": {
      "modules": ["example_asset"],
      "features": [{"module": "example_asset", "name": "Asset register", "model": "example.asset", "stored": true}],
      "criticality": {"example_asset": "HIGH"},
      "effort": {"unit": "person_days", "hours_per_day": 8}
    }
  }
}
```

- `name` is a portable project label. Both endpoints need an exact series and edition.
  An endpoint may set `revision` to the full expected core Git hash. Mismatches stop analysis.
  `enterprise_path` requires an Enterprise endpoint. Missing roots and missing release
  metadata remain visible. A matching branch alone cannot prove source coverage.
- Addons follow declared custom roots, OCA roots, Enterprise, then core. Top-level
  `custom_addons` applies to the source. Use separate endpoint lists to compare ports.
  Top-level `oca_addons` applies to both sides unless overridden. Duplicate names
  require review. The inventory records origin, precedence and fingerprints.
- `reference` is an explicit boolean alternative for a single endpoint with no local
  roots. Only set `complete` after attesting that the supplied checkouts cover the
  requested scope. Even then EOC requires detected metadata, clean tracked roots,
  included tests, manifests and clean diagnostics. Completeness is an operator
  assertion about selected sources. It cannot establish registry or installed coverage.
- `synthetic` marks fictional assumptions throughout a demonstration. Default behavior
  is read-only with tests and configured OCA roots included. See the
  [planning contract](phase-11b-planning.md) for optional features, selectors, thresholds
  for risk, effective team capacity and rate tables. No company rates are assumed.
- Supplying `--config` explicitly requires that file to exist. An existing default
  config takes priority over reference mode. Explicit version or edition conflicts fail.

```sh
eoc migration validate
eoc migration snapshot create --side source
eoc migration snapshot create --side target
eoc migration snapshot status --side source
eoc migration snapshot refresh --side source
eoc migration snapshot export --side source --output source-snapshot.json
eoc migration inventory
eoc migration analyze --config migration.yaml
eoc migration dependencies
eoc migration replacements
eoc migration risks
eoc migration estimate
eoc migration plan
eoc migration paths
eoc migration report --audience management --format html --output management.html
eoc migration report --format html --output technical.html
eoc migration report --format json --output technical.json
eoc migration report --format markdown --output technical.md
eoc migration report --format csv --output technical.csv
```

Validation inspects current identities without creating indexes. Status exit 3 means
stale or unavailable. Exit 2 indicates an invalid request or local read failure.
A successful report may still be `PARTIAL`, `UNVERIFIED` or have blocked work.
Review the report contents. No result grants approval. Outputs default to stdout.
`--output` creates a new project-relative file exclusively. Review exported evidence
for confidential information before sharing it. Treat technical identifiers as private.

## Snapshot guarantees and limits

The analysis root owns `.eoc/migrations/<config-digest>/<side>/`. A private Phase 3
index supports incremental rescans. A latest pointer references a content-addressed
JSON record. Identity includes the canonical project root, side, full config, observed
revision, worktree state, ordered sources, file fingerprints, parser and extractor
schema. Extraction time is UTC. Repeated reads check content and preserve the existing
ID for unchanged inputs. Source edits during capture abort the operation. Concurrent
writers should be serialized by the operator. Local hashes detect mismatches, and do
not authenticate a malicious project owner. The standalone reference set is precomputed
and has no local checkout timestamp or Git status.

Run `eoc migration snapshot compare --side source --id OLD --other-id NEW` using
actual saved IDs for the same scope. `export --id ID` reads an older immutable record.
Use `compare` to compare endpoints. Freshness checks re-read the authorized files.
Archival snapshots are never substituted for a changed expectation. Metadata and
generated files may contain business identifiers. Keep the whole work area private.

## Reviewing the output

The [comparison guide](phase-11b-comparisons.md) documents syntactic change,
candidate matching and security evidence. The [planning guide](phase-11b-planning.md)
covers estimates, retirement gates and reconciliation. Use the HTML section selector,
search and filters to narrow results. Expand individual records for evidence.
Printing includes the visible page and opened details. JSON and CSV support full
technical review. The HTML contains local styles and a hash-authorized renderer.
Input stays in a separate escaped data block. CSV formula-like labels are quoted as text.

Six [handoffs](../templates/migration-handoff.md) use existing role and skill metadata
and a planned migration workflow. Deterministic observations and review leads are
separate from any future AI opinion. `--include-memory` on analyze or report requests
only eligible project migration lesson IDs in the selected direction. No model call,
AI decision, review acceptance or runner is implied. Custom checks use the existing
compatibility engine when target revision evidence is available. See the
[optional MCP guide](phase-11b-mcp.md) for operator binding and pagination.

## Reproduction

```sh
python3 -B scripts/evaluate_phase_11b.py
python3 -B scripts/verify_migration_samples.py --sources "$SAMPLES"
python3 -B scripts/demonstrate_phase_11b_community.py --sources "$SAMPLES" --output community-review
python3 -B scripts/demonstrate_phase_11b.py --sources "$SAMPLES" --output transition-review
python3 -B scripts/benchmark_phase_11b.py --sources "$SAMPLES" --repeat 3
```

Supply only authorized local files in `$SAMPLES/<series>/<relative path>` as listed in
`versions/migration-samples.json`. The scripts check the reviewed digests and stage
copies privately. No checkout is shipped. Missing or changed bytes prevent reproduction.
The [Community matrix](../evaluations/phase-11b-community.json) separates seven selected
modules from two supporting modules. The [fictional scenarios](../evaluations/phase-11b-transition.json)
reuse the Phase 11A asset-register fixture. The private dependencies are invented and the
two OCA suggestions are search leads without source verification.

## Release boundary

The [Odoo upgrade scope](https://github.com/odoo/documentation/blob/3e36c432c5f4ffe86e1d6be3219f6ad0ede7dd57/content/administration/upgrade.rst#L57-L63)
excludes switching editions. Check exact hosting, entitlement, versions and custom work
with the [vendor](https://upgrade.odoo.com/) before relying on that route. Check each
[OpenUpgrade](https://github.com/OCA/OpenUpgrade) hop and module separately.
No vendor request was submitted. A real transition needs authorized Enterprise
coverage, verified operating procedures, independent restore evidence, reconciled
data and accountable approval. Production remains blocked.
