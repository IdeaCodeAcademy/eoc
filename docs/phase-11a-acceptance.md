# Phase 11A local acceptance

Scope is limited to the EOC compatibility engine, static Community samples
and local distribution. The [architecture](phase-11a-architecture.md),
[version differences](phase-11a-differences.md), [catalog matrix](../evaluations/phase-11a-catalog.json)
and [A–Z receipt](../evaluations/phase-11a-results.json) document this scope.

Production release remains BLOCKED. This phase does not execute migrations,
certify any Odoo runtime, publish a package or authorize deployment.

## Baseline and boundaries

The 713-file Phase 10 archive was compared with the initial distribution
inputs. Its SHA-256 was `091f0827c42123ca83bcd6f2a9dc37dd89a0ec69a7f7eef9d467c4f8d44572bb`.
The original 439 offline tests and 27 SDK tests, 169 named scenarios, eight
structural validators and MCP checks passed on each of the six interpreters
below before implementation. The [dependency review](phase-11a-version-inventory.md)
separates engineering assumptions, evidence pins and historical artifacts.
The repository retains all prior files. The 202 protected reports, evaluations
and test files are byte-identical. The release inventory lists changes against
the archive. The working branch is `20.0` with uncommitted project files.

The installation still exposes 71 rules, 31 knowledge documents, 48 skills,
18 agents, 20 commands, 14 workflows, 15 hooks, 12 quality gates, 15 memory
types, 47 base MCP tools and seven installation profiles. Seven optional
MCP tools are enabled separately and filtered by profile and grants.
The original 20.0 Community revision is unchanged.

## Acceptance by scope

| Category | Result | Boundary |
| --- | --- | --- |
| A. Compatibility engine | PASS | Local detection, exact evidence, scoped selections, checks and project isolation |
| B. Odoo 20.0 static verification | PASS | 48 facts on the retained Community pin |
| C. Odoo 19.0 static verification | PASS | 47 facts on the observed Community pin |
| D. Odoo 18.0 static verification | PASS | 47 facts on the observed Community pin |
| E. Odoo 17.0 static verification | PASS | 47 facts on the observed Community pin |
| F. Odoo 16.0 static verification | PASS | 47 facts on the observed Community pin |
| G. Legacy detection | PASS | Release samples for 11.0 through 15.0, no technical certification |
| H. Enterprise compatibility | PARTIAL | Synthetic layout, dependency and uncertainty tests passed. Private implementation verification is BLOCKED without authorized evidence. |
| I. Runtime compatibility | NOT RUN | No Odoo installation, upgrade, browser session, migration or effective permission test was run in Phase 11A. |
| J. Distribution compatibility | PASS | Local Apple silicon installations only. Other operating systems and architectures remain unverified. |

## Five-project comparison

The [public CLI demonstration](../scripts/demonstrate_phase_11a.py) used the
same company-specific asset register, access control and lifecycle requirement.
All five synthetic Community projects resolved their target, found current
independent source indexes and returned GUIDE_ONLY recommendations for
`odoo-architect` and `odoo-module-architecture`. The security-reviewer and
access procedures were also requested explicitly. The [receipt](../evaluations/phase-11a-projects.json)
includes the selected IDs, technical recommendations, pin, source matches,
packet content references, coverage and validation results for each project.

| Series | Selected rules | CSV and restrictions | View root and modifiers | Context units of 8,000 | Static checks |
| --- | ---: | --- | --- | ---: | ---: |
| 20.0 | 51 | `ir.access.csv` with operation and domain | `list`, expressions | 7,984 | 14 |
| 19.0 | 50 | `ir.model.access.csv` and separate rules | `list`, expressions | 7,201 | 14 |
| 18.0 | 50 | `ir.model.access.csv` and separate rules | `list`, expressions | 7,201 | 14 |
| 17.0 | 50 | `ir.model.access.csv` and separate rules | `tree`, expressions | 7,201 | 14 |
| 16.0 | 50 | `ir.model.access.csv` and separate rules | `tree`, legacy `attrs` recognized | 7,188 | 15 |

For example, 19.0 includes `security.access.19` and `security.company.19`,
while 16.0 selects the corresponding 16.0 facts. The 20.0 packet retains
its original rule and knowledge references. The receipt lists exact
recommendations separately. Context units are deterministic estimates.
All five FAST checks passed and all five comparisons reported
VERIFIED_COMPATIBILITY for the checked declarations only. No live company
data was used. Neither a valid lifecycle transition nor the resulting
permissions of a real user can be inferred from these results.

## Evidence by criterion

| ID | Result | Evidence |
| --- | --- | --- |
| P11A-01 | PASS | Phase 10 baseline, protected archive comparison and retained tests |
| P11A-02 | PASS | [Registry](../versions/registry.yaml) with ten explicit profiles and twelve capability fields |
| P11A-03 | PASS | Scenarios A–G, W and [actual release observations](../evaluations/phase-11a-detection.json) |
| P11A-04 | PASS | J, K and synthetic mixed private, custom and Community roots |
| P11A-05 | PASS | H, I, K and conflicting runtime, peer and project metadata |
| P11A-06 | PASS | [Fact catalog](../versions/facts.json) and reference validation |
| P11A-07 | PASS | [Sampled pins](../versions/sources.json), [legacy pins](../versions/legacy.json) and [hash checks](../evaluations/phase-11a-source-proof.json) |
| P11A-08 | PASS | L, ten positive and negative comparisons, [security dialects](../configurations/odoo-security-conventions.json) |
| P11A-09 | PASS | N, U and the backend declaration comparisons |
| P11A-10 | PASS | M and [frontend counterexamples](phase-11a-differences.md) within static limits |
| P11A-11 | PASS | [Selection tests](../tests/test_phase_11a_selection.py) for mandatory rules, exclusions, ranges and conflicting overrides |
| P11A-12 | PASS | O, cache switching, stale revision and Enterprise exclusions |
| P11A-13 | PASS | R–T cover separate databases, actual Git branch changes and new commits |
| P11A-14 | PASS | P, X and the [selection matrix](phase-11a-selection.md) |
| P11A-15 | PASS | Scope-aware routing, dependencies, roles and explicit-edition planning |
| P11A-16 | PASS | V and the [quality gate mapping](phase-11a-quality.md) |
| P11A-17 | PASS | Q and [directional memory and isolation tests](../tests/test_phase_11a_isolation.py) |
| P11A-18 | PASS | Y and [SDK wire tests](../integration/test_phase_11a_protocol.py), including a denied cross-target read |
| P11A-19 | PASS | [CLI](phase-11a-cli.md), installed command checks and selection tests |
| P11A-20 | PASS | Five independent synthetic projects and deterministic context comparisons |
| P11A-21 | PASS | F and five historical release files |
| P11A-22 | PASS | G, U and unknown selection cases |
| P11A-23 | PASS | O, P, Q, R, T and Y, zero failing leakage scenarios |
| P11A-24 | PASS | Z, fresh wheel resource verification and installed demonstration |
| P11A-25 | PASS | 489 offline and 28 integration tests per interpreter, zero skips |
| P11A-26 | PASS | 169 previous and 26 new deterministic evaluation scenarios per interpreter |
| P11A-27 | PASS | [Measured performance](phase-11a-performance.md) and [raw timings](../evaluations/phase-11a-performance.json) against the previous wheel |
| P11A-28 | PASS | Repository validator and all local Markdown destinations checked |
| P11A-29 | PASS | Manifest checks, wheel rebuilt from sdist, archive byte comparison and portable package checks |
| P11A-30 | PASS | Fresh offline wheel, source distribution and full-profile portable installations outside the repository |

## Automated verification

| CPython on macOS arm64 | Offline | Local SDK | Scenarios | Structural validators | New wheel |
| --- | ---: | ---: | ---: | ---: | --- |
| 3.11.15 | 489 | 28 | 195 | 9 | PASS |
| 3.12.13 | 489 | 28 | 195 | 9 | PASS |
| 3.13.16 | 489 | 28 | 195 | 9 | PASS |
| 3.14.6 | 489 | 28 | 195 | 9 | PASS |
| 3.14.8 | 489 | 28 | 195 | 9 | PASS |
| 3.14.10 | 489 | 28 | 195 | 9 | PASS |

Run `python3 -B -m unittest discover -s tests -q` and, with the optional
pinned SDK, `python3 -B -m unittest discover -s integration -q`.
Use `python3 -B scripts/validate_repository.py` plus `eoc GROUP validate`
for versions, rules, knowledge, skills, agents, commands, workflows and
hooks. Each interpreter also ran the MCP doctor, registry check and schema
validation. Separate checks covered local Codex file discovery, synthetic
workflow recovery and offline rework. No hosted model was invoked.

Scenarios reuse assertions. The 195 include 111 from Phases 4–8, 26 main
and six supplemental Phase 9 cases, 26 Phase 10 cases and 26 Phase 11A cases.
The results for Phases 6, 9, 10 and 11A matched saved JSON byte for byte.
The balanced ten-case access sample had zero false positives, false
negatives or inconclusive results. This rate describes only that sample.
Five independent projects stayed within budget. The [isolation tests](../tests/test_phase_11a_isolation.py)
cover six distinct databases in two roots, a Git branch switch, a new
commit with unchanged file bytes, scoped lessons and changed evidence.

The release wheel is 869,742 bytes, an increase of 63,355. It contains 88
Python modules and 279 resources checked by SHA-256. The same wheel was
reproduced from the source distribution. The network-denied installation
tests used isolated roots on the same Mac. The full installation used the
existing reviewed CPython 3.14 arm64 wheelhouse. The initialized MCP
developer profile exposed 40 permitted tools. All seven new reads returned
schema-valid responses over STDIO. A cross-target project read was denied.
Product version 0.1.0 is retained. Choose a fresh installation root beside a
Phase 10 installation because the contents changed at the same version.
Use the external delivery inventory, test receipt and SHA-256 list to
identify this exact unsigned build.

## Open issues and decision

- **FAIL** for `ruff check --no-cache eoc` with Ruff 0.16.1. Eleven TRY004
  findings concern the established ValueError input contract and one BLE001
  protects the hook worker error boundary. The [finding review](phase-10-lint.md)
  still applies. The broader checkout scan has 170 findings in both baselines,
  including preserved historical fixtures and tests. No lint policy was relaxed.
- The two Phase 10 warnings remain reproducible. The original synthetic module
  omits the dependency's base manifest and access declarations for a new model.
  The [diagnosis](phase-11a-quality.md) and corrected independent samples show
  why these checks remain enabled.
- Static frontend parsing, manifest inspection, branch hints and source samples
  have limited coverage. Unresolved worktree metadata, dirty revisions and
  unverified APIs require a fresh evidence review. Legacy profiles are for
  detection. The comparison reports cannot establish effective permissions,
  browser behavior, Enterprise licensing or runtime compatibility.
- **Phase 11B recommendation**. The scoped local engineering evidence is
  sufficient for a separate planning decision. Agree on authorized runtime
  targets, exact revisions and isolated test environments before expanding
  any compatibility claim. Phase 11B, 11C and 12 have not started.
- **Production release remains BLOCKED** pending separate admission of
  release approval and production rollback evidence. No packages were
  published, no Git changes were pushed and no production systems were modified.
