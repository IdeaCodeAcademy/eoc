# Phase 7 quality gates

The quality engine evaluates a local project through predefined, versioned operations. It reports each finding with a gate and check identifier, optional hook identity, status, severity, path and line when available, rule references, evidence, correction, validation method, source revision, content fingerprint, UTC timestamp, and elapsed time. The [gate registry](../configurations/quality-registry.yaml) is the machine-readable quality profile and check contract.

| Gate | Observations | Evidence limit |
| --- | --- | --- |
| QG-01 Source and Version Compatibility | Source series conflicts, exact Community revision, authorized index freshness, known lock-method review | Enterprise verification additionally requires a clean authorized Enterprise checkout. Provisional target labels do not establish a source match. |
| QG-02 Existing Feature Discovery | Current Phase 3 module, model, field, method, and settings candidates for a feature query | Candidate relevance and functional fit require review. Empty search results establish only the outcome of the scoped search. |
| QG-03 Python Quality | Host Python AST and compile checks, import and naming observations, configured isolated tool results | The host interpreter is recorded in the validator fingerprint. Matching the target Python runtime requires environment evidence. |
| QG-04 Odoo ORM Quality | Local model and field declarations, compute target review, explicit transaction control | Dynamic inheritance, dependency semantics, and batch behavior require source review and representative tests. |
| QG-05 XML and Frontend | Well-formed UTF-8 XML, CSV row structure, local IDs, locally defined model field and object button references | DTDs and entities are rejected. Complete view inheritance and frontend execution require target-specific evidence. |
| QG-06 Manifest and Dependencies | Static metadata, package initializer, data and local asset paths, model dependency evidence, group load order | A dependency absent from inspected inputs raises a warning. Odoo native loading materializes the registry. |
| QG-07 Access Control | Source-backed pinned CSV dialect, local model and group declarations, operation encoding, selected domain shapes, manifest loading, possible credential literals | The 19.0 and 20.0 Community contracts apply to their own exact pinned revisions. Other targets stay unverified. Effective access requires runtime evidence. |
| QG-08 Multi-Company Compatibility | Company field and restriction review, current trusted company-isolation run | Static domain recognition covers a simple active-company expression. |
| QG-09 Performance | Potential repeated ORM calls inside loops | These are heuristic review items. Query counts and latency need representative runtime measurements. |
| QG-10 Automated Tests | Existing test declarations, executed non-zero Odoo methods, failing tests, concurrency status | Scope requires trusted results for the selected module, project, source revision, and workflow stage when supplied. |
| QG-11 Installation and Upgrade | Clean installation, same-version upgrade, data persistence | Requires corresponding trusted runner assertions and does not represent a cross-series migration. |
| QG-12 Acceptance and Release Readiness | Workflow evidence integrity and readiness requirements | Existing operator submissions do not admit a verified rollback or release approval record. Full release readiness remains blocked in their absence. Technical QA is a distinct workflow purpose. |

## Profiles

| Profile | Inherited scope and enforcement |
| --- | --- |
| FAST | Requires applicable Python, XML/CSV, manifest, and access checks. Designed for staged or scoped working-tree feedback. |
| STANDARD | Inherits FAST, requires applicable ORM checks, and adds source discovery, company review, performance, and test selection. Ruff and Git checks are optional. |
| STRICT | Inherits STANDARD, requires source and discovery evidence, company-isolation and concurrency tests, clean installation, same-version upgrade and persistence. Full strict readiness also requires independently admitted release evidence. Additional optional adapters are Pylint, Pylint-Odoo, and ESLint. |

Organization and project extensions are local JSON-compatible YAML files passed explicitly. Each new profile inherits an existing profile and may add gates, required gates, tools, and required tools. An extension cannot replace a canonical profile or weaken inherited requirements. An optional unavailable tool records NOT_RUN. A tool required by an extension blocks the profile when unavailable and applicable. The EOC catalog checker is available as the optional `eoc` tool.

```json
{
  "schema_version": 1,
  "profiles": {
    "ORG_QA": {
      "extends": "STANDARD",
      "gates": [],
      "required_gates": ["QG-01"],
      "tools": ["eoc"],
      "required_tools": ["eoc"]
    }
  }
}
```

## Use and troubleshooting

```sh
python -m eoc quality list
python -m eoc quality explain QG-07
python -m eoc quality check --project ./odoo-project --changed
python -m eoc quality check --project ./odoo-project --staged --format sarif
python -m eoc quality check --project ./odoo-project --module eoc_demo_asset_register \
  --profile standard --version 20.0 --edition community \
  --revision 3cd2912ec1fd23193316157c1fa0001226b5cda0
python -m eoc quality report --project ./odoo-project --format json
```

- Use `--source-config` for an explicitly authorized Phase 3 configuration. Run source detection and refresh the source index before enforcing exact source or discovery checks. Supply `--query` for the reusable feature search.
- Use `--runtime-request` to look up the reviewed local runner result. The runner verifies authorization and freshness. Quality additionally binds the result to module bytes and selected target and checks workflow and stage identity when supplied. Corrected module bytes require fresh evidence. Manually copied JSON does not satisfy this check.
- Use `--no-store` to skip project-local report history. A historical report selected using `--fingerprint` describes the original execution scope.
- Git, Ruff, Pylint, Pylint-Odoo, and ESLint use fixed commands with deadlines. Ruff is isolated from the project's configuration. Pylint operates in a clean temporary directory and Pylint-Odoo requires its installed plugin. The ESLint adapter needs v9 or newer and checks JavaScript using two built-in rules, without project executable configuration. TypeScript compatibility remains unverified. Check the validator version and exit status in JSON evidence. The adapters do not install packages.
- The engine continues across advisory findings. A required FAIL yields a FAIL report and exit 1. A required BLOCKED or NOT_RUN yields a BLOCKED report and exit 2. Optional failures and warnings remain visible and make the report WARNING. A check outside its applicability is NOT_APPLICABLE. Text and Markdown retain individual outcomes. SARIF 2.1.0 exports failed, blocked, and warning findings with portable locations.

## Incremental scope and storage

Changed-file and staged checks select changed file content and load related addon declarations for references and module fingerprints. Explicit module scope evaluates files under its manifest. Git staged validation reads Git blobs, including supporting addon declarations. Strict changed-file reports use verified Phase 3 relationship evidence where available. Physical source inventories and documented static limitations remain visible when an index is absent.

A persisted FAST run may reuse static results for identical input bytes and supporting declarations, rule and validator fingerprints, host Python version, target and source revision, and profile configuration. A current external source index, optional external tools, or runner evidence require re-evaluation. Git hook reuse follows its own dispatcher scope and invalidation rules. Local report history and hashes live in `.eoc/quality.sqlite3` inside the selected project. A cached report records zero newly executed gates.

Quality runs do not grant a runner authorization, load an Odoo addon into a database, publish artifacts, or grant a deployment decision. Runtime gates consume reviewed evidence through the [local runner](phase-7-runner.md).

## Submission and test evidence checks

FAST and its descendants reject selected empty Python implementations and
JS, MJS, TS, JSX and TSX files, including an optional UTF-8 BOM followed only
by ASCII whitespace. Empty Python package initializers remain valid. Review
intentional placeholders before submission. A nonempty file can still be
incomplete or contain only comments.

QG-10 looks for a top-level function or direct class method starting with
`test` in a scoped `tests/test_*.py` file. Dynamic discovery can escape this
heuristic. Even a stub can declare a test. Check assertions separately.
The native runner counts starts only under the exact addon tests logger
or its dotted children. Preserve failed evidence, correct a separate working
copy, rerun the same scope and verify test counts and business assertions
before reporting recovery. Keep install and upgrade evidence separate.

The FAST frontend check warns when a component references a literal
addon-local template without a matching XML template declaration in scope.
An inheritance-only reference does not supply that declaration. Dynamic and
external bindings need separate review. A static match cannot prove asset
loading, render stability, or business behavior.
