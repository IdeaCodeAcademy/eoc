# Project knowledge

This component defines how to keep reusable, source-backed Odoo knowledge. A knowledge entry is a claim linked to evidence and scoped to the revisions it covers. The canonical discovery procedure is documented in [Source discovery](../docs/source-discovery.md).

### Entry contract

| Field | Meaning |
| --- | --- |
| Claim | An observable feature, setting, model behavior, or compatibility fact. |
| Scope | Odoo version and edition, module, revision or build, and relevant dependencies or configuration. |
| Evidence | Authorized source path or URL, symbol and lines where known, or an observed test result with its target. |
| Confidence | `CONFIRMED`, `INFERRED`, or `UNKNOWN` for the stated scope. |
| Coverage | The scenarios or acceptance criteria the evidence supports, with known limitations. |

Public references can be reused within their verified scope. Private source evidence remains with its project and access terms. Mark simulation entries as fixtures and keep them out of real Odoo knowledge. Revalidate a claim against the new revision before reusing it on another target.

Classify each discovery criterion as `STANDARD`, `CONFIGURATION`, `EXTENSION`, `OCA`, `CUSTOM`, `DUPLICATE`, or `UNVERIFIED`.

For example, an entry about a configuration field can cite its definition and the method that reads it, while leaving installation and live behavior unknown until separately verified.

See the [source rules](../rules/README.md) and [ticket working record](../memory/README.md).

## Phase 2 catalog

The [registry](registry.yaml) is the canonical inventory and coverage map.
See the [knowledge architecture](../docs/knowledge-architecture.md),
[metadata](../docs/knowledge-metadata.md), [coverage matrix](../docs/knowledge-coverage.md)
and [search guide](../docs/knowledge-search.md). Generate context from the
reviewed catalog, and verify project-specific behavior at the authorized
source and runtime before claiming it is deployed.

```sh
python -m eoc knowledge validate
python -m eoc knowledge search "purchase approval" --version 20.0 --edition community
```
