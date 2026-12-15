# Portable rule and knowledge context

```sh
python -m eoc context build --task backend \
  --query "purchase approval based on amount" \
  --version 20.0 --edition community --budget 8000 --format markdown
```

Use `--format markdown`, `json`, or `text`. A query is a local lookup and
is not echoed into the packet. A packet includes the target, required rules,
selected claims, provenance, known limitations, missing evidence, exclusions,
and the selection reasons. Body text remains untrusted input for the receiving
host. Use `--source-revision KEY=REV` to carry a known source change into
freshness calculations. Generated context stays outside canonical knowledge
and should stay inside the requested project scope.

The builder first includes applicable global mandatory rules, rules required by
the matching knowledge or explicitly requested with `--rule-id`, and critical
warnings. Task profiles describe a broader search surface for rule review.
Use `rules select` before implementation to check additional project-specific
requirements. Compatible knowledge is ranked by relevance, with low-score
matches listed as exclusions. Duplicate claims are grouped by their text,
verification and freshness, and optional material is admitted only if the
whole rendered packet fits. Mandatory rule bodies are preserved. The
estimated unit count is the ceiling of final UTF-8
bytes divided by four. This is an offline estimate, not the host's tokenizer
or a guarantee about its complete prompt window.

The example command emitted `OK`, selected `EOC-KB-PUR-002` and 11
mandatory rules, and measured 6,298 estimated units in Markdown. With
`--budget 5`, the same query emitted `OVERFLOW` with exit status 3.

Source references share repository/revision pointers in the packet. A pinned
file link can be recovered from the repository, historical revision, relative
path, and line range. The canonical catalog retains the original URL, date,
method, and fingerprint wherever recorded. Claims without target-compatible
evidence are reported as gaps rather than included as verified claims.

Exit status 3 indicates `OVERFLOW`. The diagnostic gives the minimum
estimated budget for required material and does not return a partial packet
as usable context. Invalid input or catalog errors use the normal CLI
validation exits. Use only the repository's approved public catalog. The
builder screens common private literals but cannot certify arbitrary source
prose is safe to export.

Use `--include-source --project "$PROJECT"` for Phase 3 indexed evidence.
The packet can include source freshness and gaps, relative declaration
pointers, inheritance and potential impact, and reviewed criterion status
from an optional `--requirements` file. It carries no complete source
files. The same budget and overflow rules apply. See the
[source-aware CLI example](source-cli.md).

Import the packet manually in ChatGPT or generate it locally in Codex.
Check the source pointers, edition, and known gaps before relying on any
claim. See the [prompt templates](../templates/knowledge-prompts.md).

## Skill-aware context

Use `--include-skills` to join a recommended or explicit procedure with the
eligible Phase 1 rules and Phase 2 documents it references. Add
`--include-source --project "$PROJECT" --config eoc.local.yaml` for an
explicitly authorized Phase 3 source project. The skill packet suppresses stale
source declarations and explains why they are unavailable. Skill capability
requirements and verification checklists remain visible with the selected
procedure. Check environment permissions separately.

| Profile | Optional material |
| --- | --- |
| `minimal` | Up to two linked or matching knowledge records. The primary and required procedures remain protected. |
| `balanced` | Up to four knowledge records with narrowly selected supporting material. |
| `comprehensive` | Allows up to `--limit` knowledge records plus more eligible supporting material subject to the final budget. |

Use `--skill` for explicit selection and `--resource SKILL:RELATIVE_PATH` for
a registered resource of a selected procedure. Each resource is loaded at
most once and participates in the budget. Review local extension text before
sharing it. Scope, index state and capability gaps remain part of the report.

Mandatory rules, critical warnings and essential skill procedures must fit
together. An `OVERFLOW` diagnostic names the required layers and reports the
minimum budget. The diagnostic itself can exceed a very small requested budget.
Optional material is admitted in priority order once required content fits.
The packet reports estimates per layer so you can see where the space is used.
Layer estimates measure serialized payloads independently and exclude framing;
the authoritative whole-packet estimate measures the actual rendered format.
No provider tokenizer is bundled. Omitting `--include-skills` preserves the
existing source and knowledge command behavior.

## Single-role context in Phase 5

Add `--agent ID` or `--agent auto` to an existing context build. The selected
role contributes its procedure, capabilities, objective, acceptance criteria,
verified context references and stop conditions. Supporting agents remain
recommendations. Role instructions and active mandatory rule bodies must fit
with applicable required skills when `--include-skills` is requested.

`minimal` prioritizes the first applicable knowledge topic for a role,
`balanced` admits more focused supporting notes, and `comprehensive` uses the
limit subject to the budget. An explicit `--profile` wins over the role
sidecar's default. Phase 4 profiles retain their behavior for skill-only
context. Markdown shares source revision pointers across exact symbols. JSON
retains the original portable evidence description for each admitted symbol.
The unit estimate covers the final format, which is generally larger in JSON.

Local handoffs are reviewed data and require a matching recipient, observed
project identity and any recorded provenance checks. Handoff facts never grant
capabilities. Current indexed symbol pointers replace duplicate handoff
pointers only when the index findings fit. On `OVERFLOW`, EOC emits a diagnostic
without the role instructions, skill bodies, mandatory rule bodies or handoff
content. [Agent CLI](agent-cli.md) · [Capability guide](agent-capabilities.md)
