# Knowledge metadata

Use JSON-compatible YAML for the opening front matter of a Markdown
document and for [the registry](../knowledge/registry.yaml). The
[JSON Schema](../configurations/knowledge.schema.json) defines both contracts.
Runtime validation uses the Python standard library and checks references,
evidence scope, and graph constraints that the schema alone cannot enforce.

| Fields | Meaning |
| --- | --- |
| `id`, `title`, `category`, `topic`, `knowledge_type` | Stable identity and coverage classification |
| `versions`, `editions`, `verification_status` | Applicability and the scope of the author's verification |
| `modules`, `models`, `fields`, `methods` | Searchable technical identifiers checked against the stated sources |
| `keywords`, `aliases` | Curated lexical lookups, including explicit Myanmar aliases |
| `source_references` | Stable local source IDs, registry source keys, exact revision and symbol where available, and optional line range, URL, verification date, method, and fingerprint |
| `claims` | Claim ID, concise text, verification status, and local source IDs. Scope claims narrowly enough for each citation to support them. |
| `related_knowledge`, `related_rules`, `relationships` | Validated references and typed edges |
| `limitations`, `missing_evidence` | Optional arrays of caveats and concrete project evidence requests |

Compatibility follows series and edition fields. Use exact series for
implementation claims and reserve version-independent scope for a genuinely
general explanation. Treat a document containing unresolved implementation
claims as partially verified or unverified. An unverified claim can be retained
as an explicit gap without inventing a source reference.

## Relationships

Use document and rule IDs for those targets. Use `module:`, `model:`,
`field:`, `method:`, `version:`, `edition:`, or `source:` prefixes
for declared entities. Registry-owned source keys may carry multiple
references from the same document. `depends_on`, `extends`, `implements`,
`related_to`, `governed_by`, `documented_by`, `supersedes`, and
`applicable_to` identify relationship types. The validator checks target
identity and prohibits cycles for directional dependency and supersession
edges. Bidirectional related references are valid.
