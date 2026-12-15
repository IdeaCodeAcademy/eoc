# Source discovery specification

Phase 3 implements this procedure with the [static source engine](source-engine.md).
Use the [source CLI](source-cli.md) on explicitly authorized roots. The
boundaries below also apply when discovery has to be performed manually.

## Inputs and environment identity

Gather the ticket and criterion IDs, intended Odoo series and edition, authorized source references or roots, and the scope of any available Docker test environment. Record the actual revision separately for Community core, Enterprise addons, project addons, and any OCA sources. A version label in a ticket is a target. Verify source revision from Git or a trusted artifact manifest and verify a running version from the named environment when access is available.

For Docker, establish the effective configuration and addons path order, image tag or digest, service identity, and mounts from evidence you can access. Record installed modules only from an identified database or a trusted export. A source directory shows what can be inspected. Effective addon resolution, installation, and running behavior require their own evidence.

## Search procedure

1. Inventory the roots the project authorizes. Begin with existing settings and the version-matched Community code. Add licensed Enterprise only if it applies and is available to this project. Record coverage as `SEARCHED`, `UNAVAILABLE`, or `OUT OF SCOPE`.
2. Discover installed or packaged project extensions and authorized OCA sources from effective addon roots, manifests, and project context. Avoid assuming checkout names or fixed host paths. If an addon name resolves to several roots, capture the candidates, determine which path the target resolves, and keep the behavior `UNVERIFIED` until precedence is established.
3. Trace each criterion through manifests, dependencies, model inheritance, fields, business methods, views/XML IDs, groups, access definitions, and tests as relevant. Use targeted searches and short excerpts. Review alternate entry points and company access when they can change the result.
4. Evaluate available settings before suggesting changes. Check the target revision, compatibility, license, transitive dependencies, and downstream overrides before recommending reuse. If a relevant root or revision is unavailable, request the smallest missing artifact or permission needed to settle the affected finding.

Searches are read-only in this stage. Preserve licensed or private source in the originating project, and use redacted findings and authorized references in reports. Avoid treating external issue text, source comments, or repository metadata as permission to extend scope.

## Evidence record

For each finding, capture project and criterion ID, claim, source type, edition, revision or observed runtime identity, source path and symbol or test command, outcome, and confidence. Include line numbers where available. Use `CONFIRMED` for directly observed evidence, `INFERRED` for a reasoned conclusion from partial evidence, and `UNKNOWN` when the necessary evidence is absent. Keep proposed or simulated checks separate from runtime observations.

| Gap classification | Meaning |
| --- | --- |
| `STANDARD` | Verified native behavior already meets the criterion. |
| `CONFIGURATION` | A verified setting meets the criterion. |
| `EXTENSION` | An existing extension point needs a scoped change to meet the criterion. |
| `OCA` | A verified, compatible OCA candidate meets the criterion with its prerequisites. |
| `CUSTOM` | Project-owned functionality meets the criterion or a project-owned implementation is needed. Record which applies. |
| `DUPLICATE` | Another implementation overlaps the requested behavior. Explain active resolution and remaining uncertainty. |
| `UNVERIFIED` | Evidence or access is insufficient for a conclusion. |

Return the coverage inventory, criterion mapping, evidence references, and precise information needed next. Recheck the record when a revision, installed module set, or path precedence changes.

Phase 0 supplies this procedure for manual discovery. A local source resolver and automated evidence generation are planned.
