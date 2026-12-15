# Selection and progressive loading

EOC uses deterministic lexical signals with Unicode normalization, including
maintained English and Myanmar aliases. Use exact names for an intentional
selection. Supply the series and edition, a task classification, and optional
module, model, paths, changed files, sanitized errors or Phase 3 source results.
The explain output gives the contributing signals, confidence basis, rejected
candidates, missing capabilities and an ambiguity prompt when warranted.

1. Inspect `skills list` or `skills search` before reading any procedure.
   Compatibility and required capabilities are known from metadata.
2. Run `skills select` with a scoped query and inspect the primary and required
   dependency order. Related and optional skills are recommendations. Review
   alternatives if the lexical signals do not identify a clear primary.
3. Use `skills show` for an explicit Level 2 read or `context build
   --include-skills` for a bounded handoff. `--skill` pins a reviewed choice.
4. For context use `--resource SKILL:RELATIVE_PATH` when the selected procedure
   calls for supporting material. On `skills show` use the skill-relative path
   alone. The file must be registered and contained in that selected skill.
   Read-only access does not authorize running a script.

Dependency graphs separate required, conditional, optional, related and
incompatible links. Required prerequisites appear before their dependents.
Conditional dependencies activate when their predicates match the request.
Bounds and conflict checks prevent recursive and incompatible expansion.
A blocked primary is a planning signal. Its unavailable capability remains a
missing input, and runtime verification requires actual execution.

The selection output is not an audit of Odoo behavior. Potential matches from
source discovery are limited by scope and index freshness. Unknown capabilities
or source access do not become authorized through metadata or manual selection.
