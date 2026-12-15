# Organization and project customization

Keep local requirements in a reviewed rules catalog. Use `layer: organization` for an organization-wide rule and `layer: project` for a project-specific rule. Use `authority: organization` for approved local policy with identifiable evidence. Choose a stable ID, use only authorized references, and specify affected series and editions. Register the file using a repository-relative path under `rules/`. A separate checkout can hold private local policy while preserving the distributed catalog and host authorization boundaries.

## Resolve overlap

Add `conflicts` or a matching `conflict_key` when another rule has an opposing obligation. An explicit exception belongs in the registry's `exceptions` list. For a fictional non-protected conflict, a record has this shape.

```json
{
  "prefer": "EOC-ORG-101",
  "waive": "EOC-EXAMPLE-001",
  "versions": ["20.0"],
  "editions": ["community"],
  "rationale": "The organization's operator handover requires bilingual help on these forms.",
  "approved_by": "Documentation owner"
}
```

Use real registered rule IDs in an actual exception and obtain approval through the owning policy process. Keep the scope as narrow as applicable. Reassess it when supporting policy changes. Applicable global mandatory and mandatory safety controls cannot be waived. For conflict handling and verification see [rule precedence](rule-precedence.md) and [verification](rule-verification.md).
