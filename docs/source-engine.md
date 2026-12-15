# Dynamic source engine

Phase 3 builds a private index from explicit project source roots. It identifies
declarations that a reviewer can inspect before choosing configuration,
extension, or custom work.

```mermaid
flowchart LR
  A["Authorized project and source roots"] --> D["Read-only detection and path precedence"]
  D --> P["Manifest/Python AST, XML, security CSV, heuristic JavaScript"]
  P --> I["Project-bound SQLite index and evidence"]
  I --> G["Inheritance, relationship graph and impact"]
  I --> S["Indexed feature candidates"]
  K["Phase 2 knowledge"] --> S
  S --> R["Criterion gap analysis"]
  G --> R
  R --> C["Bounded portable context"]
  V["Phase 1 mandatory rules"] --> C
```

## Project configuration

Put a JSON-compatible YAML object in `eoc.discovery.yaml` in the authorized
project. An ignored `eoc.local.yaml` may override it. An explicit
`--config relative/path.yaml` inside the project takes precedence.
The top-level `discovery` object holds source and index settings. The existing
EOC catalog configuration remains independent. Copy the
[example](../examples/discovery-project.yaml) and replace paths with
authorized roots. The [schema](../configurations/discovery.schema.json)
describes the shared format.

- Source entries are ordered and typed `community`, `enterprise`,
  `custom`, or `oca`. An entry's explicit `addons` list is ordered
  relative to its root. The list outranks detected patterns. Duplicate module
  declarations remain visible and later entries can be shadowed.
- Relative source paths stay inside the authorized project. Machine-specific
  absolute sources require explicitly selecting the private file with
  `--config eoc.local.yaml`. Source and cache paths reject symlink traversal. No automatic
  Enterprise checkout is assumed.
- Without config, native detection looks for the version declaration and
  conventional addon directories below the supplied project. INI discovery
  records addons paths and resolves only authorized directories. Compose
  discovery records service/image and unambiguous literal bind hints, with
  no interpolation or volume activation. Explicit addons order is the
  reliable choice for complex Compose files.
- Source reads are read-only. Git observation uses revision and index data.
  Dirty comparison uses raw Git blob identity and avoids running working
  tree filters. Smudge/CRLF conversions can be reported as dirty. Linked
  worktree metadata and unsupported Git layouts may be unknown. Detected
  `version_info` is read with AST. Installed addons and actual Docker
  mounts remain unknown.

## Static analyzer specification

| Input | Extracted evidence | Scope |
| --- | --- | --- |
| `__manifest__.py` | Module metadata, dependencies, data/demo/assets, installability, origin and revision | Process literal dictionary data with AST. Unsupported expressions remain unresolved. Dependency closure is relative to scanned roots. |
| Python | Model declarations, inheritance/delegation, fields and declarative options, methods, decorators, super and reference candidates | AST only. Aliases and multiline declarations are resolved conservatively. No imports, decorators, methods, or manifests are executed. Unsupported syntax becomes a diagnostic on that interpreter. |
| XML | Records, qualified/local identifiers, views and inheritance, XPath, fields, buttons, actions, menus, groups, schedules and QWeb | Declarative parsing rejects DTD/entity declarations and disables external resources. Domain evaluation and runtime view composition are outside this parser. |
| Security CSV | Odoo 20 `ir.access.csv`, legacy `ir.model.access.csv`, declared groups, operations and domain presence | The permission matrix describes declarations. Actual effective grants and group membership are unknown. |
| JavaScript | Imports, template associations, registry/service/client action candidates, asset relations and patches | Conservative lexical extraction. Heuristics are marked, and dynamic values stay unresolved. |

The parser emits structural data and relative pointers. It does not archive
source bodies. Diagnostic messages do not include raw failing code. Some
asset references and Python calls require manual inspection. Inspect
[real-source and synthetic verification](phase-3-acceptance.md) separately.

## Index and source evidence

The index is stored at `.eoc/source.sqlite3` inside the authorized project.
It binds project identity and authorized source scope, and rejects foreign
and symlinked caches. Scans record file fingerprints and stage updates in
an atomic transaction. Cached parse results are reused for unchanged files.
Deleted/renamed files retire old declaration entries. Changes to parser
version or authorized scope require reprocessing before trusting queries.
`source status` compares the snapshot with current filesystem/Git
observations and checks SQLite integrity. Regenerate a private cache with
`source rebuild` when it needs full reprocessing.

Every declaration is associated with project ID, source and origin, module,
relative source path, source revision, dirty state, file fingerprint, and
parser confidence. Line ranges are included where the parser observed them.
Revision/fingerprint match only identifies indexed evidence, not runtime
correctness. Never copy a private index into a public artifact.
