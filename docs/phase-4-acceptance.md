# Phase 4 acceptance

Phase 4 adds 48 specialized Odoo procedures, a validated skill registry,
deterministic selection, progressive loading and an opt-in context layer.
The working branch is `20.0`. The original four acceptance reports and all
baseline test files are byte-identical to the accepted Phase 3 ZIP. The
baseline run passed all 103 existing tests before changes.

| ID | Status | Evidence |
| --- | --- | --- |
| P4-01 | PASS | Prior reports and tests byte-identical, 71 rules and 31 knowledge documents validated, previous source and context tests retained. |
| P4-02 | PASS | [JSON Schema](../configurations/skills.schema.json) and standard-library metadata and graph validation. |
| P4-03 | PASS | [Canonical registry](../skills/registry.yaml) with stable IDs and file digests. |
| P4-04 | PASS | All 48 required procedures exist and cover distinct engineering tasks. |
| P4-05 | PASS | 48 frontmatter descriptions and fingerprints validated, links and examples reviewed, and positive and negative cases exercised. |
| P4-06 | PASS | Metadata-only discovery and tests of selected body reads, deliberate resource reads and resource deduplication. |
| P4-07 | PASS | Deterministic offline English and Myanmar matching, ambiguity handling and stable repeated JSON. |
| P4-08 | PASS | Per-skill scores and reasons, blocked and excluded candidates, evidence, missing capabilities, and clarification surfaced. |
| P4-09 | PASS | Required and conditional prerequisites ordered, optional links separately reported, and expansion bounded. |
| P4-10 | PASS | Negative tests for missing references, duplicate IDs, version or edition conflicts, cycles and conflicting skills. |
| P4-11 | PASS | Skill references reconcile with Phase 1, and applicable mandatory rules remain in the portable context. |
| P4-12 | PASS | Skill references resolve Phase 2 documents under an exact target and preserve claim and source status. |
| P4-13 | PASS | Current target symbols and impact pointers reach the Phase 4 packet. Stale declarations are withheld in the stale fixture. |
| P4-14 | PASS | Markdown, JSON and text skill-aware packets with context profiles, provenance and per-layer estimates. |
| P4-15 | PASS | Oversize required content emits `OVERFLOW` and exit 3. Optional material is budgeted against the full rendered packet. |
| P4-16 | PASS | Mandatory constraints preserved in issued packets. Tiny budgets produce diagnostics without actionable instructions. |
| P4-17 | PASS | [ChatGPT handoff](../adapters/chatgpt/README.md) and copy/paste example documented and generated locally. |
| P4-18 | PASS | [Codex workflow](../adapters/codex/README.md) documented. Codex CLI 0.166.0 discovered all 48 staged entrypoints in an isolated Git repository through local `skills/list`. |
| P4-19 | PASS | Fictional organization and project registries validate. Tests cover explicit overrides, mandatory references, cross-project isolation, and safe paths. |
| P4-20 | PASS | [Deterministic scenarios A–O](../evaluations/phase-4.md) 15/15. |
| P4-21 | PASS | [Pinned Community investigations](phase-4-community.md) completed from the existing current Phase 3 index, with source-aware purchase and computed-field packets. |
| P4-22 | PASS | [40-sample performance comparison](../evaluations/phase-4.md#performance-on-an-apple-silicon-laptop) recorded with latency, context estimates and traced allocations. |
| P4-23 | PASS | Repository, rules, knowledge, skills, extension and regression checks passed across the Python versions below. |
| P4-24 | PASS | Archive passed CRC, exhaustive extracted-file byte comparison and a clean-extraction validation, test and evaluation run. |

## Python compatibility

Checks on macOS arm64 used the structural validator, rule validator (71),
knowledge validator (31), canonical skill validator (48), extension validator
(50), and the complete deterministic evaluation (15 scenarios).

| CPython | Test suite | Validators and scenarios |
| --- | --- | --- |
| 3.11.15 | PASS · 130/130 | PASS |
| 3.12.13 | PASS · 130/130 | PASS |
| 3.13.16 | PASS · 130/130 | PASS |
| 3.14.8 | PASS · 130/130 | PASS |

## Host and evidence boundaries

| Check | Status | Scope |
| --- | --- | --- |
| EOC metadata validation and selection | PASS | Public catalog and synthetic local fixtures |
| Native Codex repository discovery | PASS | `python3 scripts/check_codex_skill.py`; 48/48 entrypoints in a temporary workspace with isolated home directories |
| Actual native model invocation and hosted evaluation | NOT RUN | The local app-server check listed entries without starting a model turn |
| Live ChatGPT conversation | NOT RUN | Manual handoff and example are available |
| Odoo or Docker runtime, including approval and effective access | NOT RUN | The real source validation was static |
| Licensed Enterprise and project-specific addons | BLOCKED | No authorized research or runtime source for those targets was part of this validation |
| Provider tokenizer | NOT RUN | Counts are UTF-8 byte-based estimates |

EOC uses lexical signals and curated aliases. For ambiguous tasks it exposes
candidates and asks for clarification. Portable context conveys evidence,
instructions and limitations; human authority, approved actions and runtime
work remain with the host. No skills were installed at user scope. No remote
branches, publications or deployments were created.
