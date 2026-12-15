# Knowledge engine architecture

Phase 2 adds a local knowledge catalog and portable context builder to the
existing rule CLI. The registry is a reviewable inventory and coverage plan.
Markdown files carry narrative and structured claims. Neither generated SQLite
files nor context packets are authoritative inputs.

```mermaid
flowchart LR
  A["Reviewed public evidence"] --> B["Registry and Markdown claim catalog"]
  R["Phase 1 rule registry"] --> C["Catalog validation and relationship graph"]
  B --> C
  C --> I["Local SQLite index, FTS5 or deterministic fallback"]
  I --> S["Compatible results ranked by relevance and evidence"]
  C --> E["Evidence freshness and coverage report"]
  R --> G["Bounded context builder"]
  S --> G
  E --> G
  G --> P["Markdown, plain text or JSON packet"]
  P --> H["Manual import in ChatGPT or local use in Codex"]
```

- Catalog loading is independent of search infrastructure. It validates
  source, rule, and knowledge references and rejects dangling identifiers and
  prohibited cycles. Related references can be bidirectional.
- Exact edition and series scope constrain retrieval. A recorded verification
  classification and a computed freshness classification answer different
  questions. Neither establishes target runtime behavior.
- The index is derived from the allowlisted public catalog and can be
  rebuilt without a network. Incremental synchronization uses document
  content fingerprints and removes deleted entries.
- The context builder uses Phase 1 selection, then attaches ranked knowledge
  claims, source pointers, and the gaps that a project must resolve. It
  reports a hard overflow when mandatory material does not fit.

See the [metadata specification](knowledge-metadata.md),
[source revision policy](knowledge-evidence.md), [search guide](knowledge-search.md),
and [context guide](context-builder.md).
