# Phase 5 acceptance

Phase 5 extends the accepted repository on branch `20.0` with 18 canonical
role definitions, offline routing, capability decisions, bounded context and
validated manual handoffs. The baseline passed the original 130 tests and all
15 skill scenarios. The previous acceptance reports and test files are
byte-identical to the accepted Phase 4 ZIP. The original Phase 4 evaluation
output remains byte-identical.

| ID | Result | Executed evidence |
| --- | --- | --- |
| P5-01 | PASS | Prior reports and test files unchanged. Rules 71, knowledge 31, skills 48, skill scenarios 15/15. |
| P5-02 | PASS | Agent schema and offline validator tested with valid, malformed and unknown references. |
| P5-03 | PASS | Canonical registry resolves the required 18 role sidecars and instructions. |
| P5-04 | PASS | All 18 requested specialized roles, each with decisions, output, checks and stop conditions. |
| P5-05 | PASS | Agent file fingerprints, policy scopes, references and procedures inspected. |
| P5-06 | PASS | Deterministic router, ambiguity handling, mixed-task support regression and fixed A–T evaluation. |
| P5-07 | PASS | Explicit role routes remain target scoped and respect effective capabilities. |
| P5-08 | PASS | Curated English and Myanmar triggers tested. |
| P5-09 | PASS | Required role procedures plus task-matched Phase 4 skills, with compatibility checks. |
| P5-10 | PASS | Current public declarations, inheritance and impact appear in agent context. Missing source is a guide condition. |
| P5-11 | PASS | Linked knowledge joins the applicable context under target, confidence and budget checks. |
| P5-12 | PASS | Declared, host-available, user-authorized and effective capabilities evaluated separately. |
| P5-13 | PASS | Unauthorized operations rejected, including deployment even with host availability and asserted permission. |
| P5-14 | PASS | Agent-aware context reads one role. The published pinned-source backend Markdown example fits 7,777 / 8,000 estimated units. |
| P5-15 | PASS | Nine stage example with dependencies, drafted handoff links, approval conditions and review provenance `NOT RUN`. |
| P5-16 | PASS | Handoff creation emits deterministic JSON or reviewable Markdown. |
| P5-17 | PASS | Validation covers references, targets, evidence claims and project scope. |
| P5-18 | PASS | Explicit changed revision and cross-project fixtures rejected, with matching controls. |
| P5-19 | PASS | Status validator checks transition graph and stops unsupported completion. |
| P5-20 | PASS | Context budgets preserved with an intentional diagnostic-only `OVERFLOW`. |
| P5-21 | PASS | Applicable mandatory text retained and deduplicated. Unsupported tiny budgets withhold actionable content. |
| P5-22 | PASS | Canonical roles plus two fictional extension roles validate with local skills. Policy restriction and isolation tested. |
| P5-23 | PASS | Manual ChatGPT examples cover routing, single-role context and reviewed role handoffs. |
| P5-24 | PASS | Generated 18 Codex TOMLs. Codex CLI 0.166.0 discovery probe found all 18 using isolated project configuration. |
| P5-25 | PASS | 20/20 fixed A–T evaluation cases. All applicable routing, budget, capability, handoff and evidence expectations met. |
| P5-26 | PASS | Seven role packages use the existing public Community revision and current index. Company B baseline and runtime remain open. |
| P5-27 | PASS | Benchmark and controlled Python memory experiments recorded with inputs, denominators and limitations. |
| P5-28 | PASS | Full 158-test suite on four supported local Python versions. |
| P5-29 | PASS | Structural validator passed, linked authoring and operating guides inspected, CLI examples exercised. |
| P5-30 | PASS | ZIP CRC and SHA-256 verified, extracted files byte-compared, clean copy validated across Python versions. |

## Python and delivery verification

| CPython | Automated tests | Catalog validators and deterministic evaluations |
| --- | ---: | --- |
| 3.11.15 | 158/158 | PASS |
| 3.12.13 | 158/158 | PASS |
| 3.13.16 | 158/158 | PASS |
| 3.14.8 | 158/158 | PASS |

The clean extraction ran repository structure, Phase 1 rules, Phase 2
knowledge, Phase 4 skills, Phase 5 agent validation, the fictional extension
catalog, the original 15 skill scenarios and all 20 agent scenarios. See
[raw offline outcomes](../evaluations/phase-5-results.json) and the
[performance report](../evaluations/phase-5-performance.md).

## Independent evidence scopes

| Check | Status | Observed scope |
| --- | --- | --- |
| Canonical config validation and adapter generation | PASS | 18 canonical TOML definitions parsed with Python's standard library. |
| Codex native configuration discovery | PASS | `codex debug prompt-input` in a temporary Git project exposed 18 additional agent choices after staging their files. |
| Actual native agent invocation | NOT RUN | No agent or model turn was started. |
| Hosted ChatGPT and hosted model evaluation | NOT RUN | Manual adapter, fixtures and local outputs only. |
| Pinned Community source investigation | PASS | Static evidence at `3cd2912ec1fd23193316157c1fa0001226b5cda0`. |
| Odoo runtime, Docker and runtime security | NOT RUN | Verification and rollback checks remain proposed. |
| Licensed Enterprise or project custom source | BLOCKED | No authorized source for these scopes was available. |
| Company A/Company B release readiness | BLOCKED | B baseline, real permission/threshold checks, rollback and human approval remain pending. |

EOC routes with curated lexical signals. It records claimed authorization and
review provenance but cannot authenticate a human decision, verify the origin
of an external handoff or enforce host permissions. Context estimates use
UTF-8 bytes rather than a provider tokenizer. No changes were published or
pushed, no services were deployed and no Phase 6 work was started.
