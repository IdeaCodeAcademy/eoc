# Rule metadata v1

The Phase 0 rule contract required stable identity, scope, requirement, and evidence. Phase 1 adds a versioned, machine-readable representation. Rule documents begin with `---`, a JSON object, and the closing `---`. Registry and metadata use JSON-compatible YAML to keep parsing deterministic and dependency-free. The [Phase 0 configuration descriptor](../configurations/README.md) is separate.

| Field | Shape and meaning |
| --- | --- |
| `id`, `title` | A stable ID such as `EOC-ODO-005` and a short title |
| `category` | One of the categories in the registry |
| `severity` | `critical`, `high`, `medium`, `low`, `informational` |
| `enforcement` | `MUST`, `MUST_NOT`, `SHOULD`, `SHOULD_NOT`, `MAY` |
| `versions` | A nonempty list of exact series such as `["20.0"]`, or `["*"]` for version-independent guidance |
| `editions` | One or both of `community` and `enterprise` |
| `verification` | `static`, `runtime`, `manual`, `source`, or `hybrid` |
| `status` | Lifecycle state `active` or `deprecated` |
| `authority` | `official_odoo`, `odoo_behavior`, `oca`, `eoc`, or `organization` |
| `evidence` | `VERIFIED`, `PARTIALLY_VERIFIED`, `UNVERIFIED`, `DEPRECATED`, or `NOT_APPLICABLE` |
| `layer`, `global` | Precedence layer and boolean for unconditional inclusion when an active mandatory rule applies to the target |
| `sources` | Source objects with a URL and optional `kind`, exact `version`, `revision`, `path`, and `symbol` |
| `related` | Related rule IDs, possibly empty |
| `paths`, `extensions` | Optional repository-relative glob affinities and file extensions including the leading dot |
| `conflicts`, `conflict_key` | Optional conflicting IDs and a shared decision key used to detect opposite requirements |

Each document contains H2 sections named **Purpose**, **Applicability**, **Requirement**, **Rationale**, **Compliant example**, **Non-compliant example**, **Exceptions**, **Verification procedure**, **Related rules**, **Source references**, and **Version applicability**. Keep the metadata classifications and prose in agreement. A source link does not widen applicability or confer authority.

The `editions` field filters where the rule is useful. It does not attest
that a licensed Enterprise implementation was inspected. State the scope
of observed evidence in **Source references** and **Version applicability**.

The registry contains `schema_version`, category names, task-to-category mappings, the file inventory, and scoped conflict exceptions. The offline validator is the executable schema and checks this contract and relationships. See [a complete rule document](../rules/versions/20.0/access-declarations.md) and [the registry](../rules/registry.yaml).
