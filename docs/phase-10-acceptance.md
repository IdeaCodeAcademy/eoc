# Phase 10 acceptance

Phase 10 concerns local developer tooling. Production release remains **BLOCKED**. The [previous acceptance report](phase-9-acceptance.md) and its limits remain in force.

## Baseline before edits

All 673 distributed files matched the Phase 9 ZIP with SHA-256 `9b5d7bee6fde571441c961e6605cfda597666e25d64ad85f43fb70c434fd0fdf`. The working tree was already dirty and included untracked project content. Root operator prompts, local configuration, credentials and runtime state are excluded from distribution. Prior tests, evaluation files and phase reports are protected by byte comparisons.

The six available macOS arm64 CPython builds each passed 393 offline tests, 26 SDK integration tests, 8 repository and catalog validators and 143 earlier scenarios. The scenario count includes 111 from Phases 4 through 8, 26 Phase 9 main cases and six supplemental cases. Scenarios reuse assertions. They do not count as additional independent tests. The Phase 6 and Phase 9 output bytes matched their saved evidence.

The registry counts matched the request. There are 71 rules, 31 knowledge documents, 48 skills, 18 agents, 20 commands, 14 workflows, 25 events, 15 hooks, 12 gates, 15 memory types, 47 MCP tools, eight resources and templates combined and 13 prompts. No numeric baseline discrepancy was found. The [Ruff review](phase-10-lint.md) explains the 56 original findings and 12 outstanding ones.

## Local evidence and boundaries

The [installation architecture](phase-10-distribution.md) uses Python distribution `everything-odoo-code`, CLI `eoc` and product `0.1.0`. Branch and Odoo target are `20.0`. Git HEAD identifies the starting revision. The dirty-tree flag and file checksums matter because the working content extends that revision. No repository or registry publication took place.

| Area | Status | Evidence and limits |
| --- | --- | --- |
| A · Python packaging | PASS | Local PEP 517 build, wheel from sdist equal to the direct wheel, editable and venv installs, [six clean wheel checks](../evaluations/phase-10-installed.json). |
| B · Installer and project integration | PASS | Isolated POSIX roots, [project setup](phase-10-projects.md), wizard, previews, safe ownership, [three-project exercise](../evaluations/phase-10-projects.json). |
| C · Codex integration | PASS | [Candidate native read](../evaluations/phase-10-codex.json) and [final installed wheel discovery](../evaluations/phase-10-codex-final.json). Model-driven custom agent selection and automatic hook execution NOT RUN. |
| D · MCP integration | PASS | Local SDK and STDIO with a scoped [onboarding session](../evaluations/phase-10-onboarding.json). Hosted ChatGPT integration NOT RUN. Remote provider prerequisites remain unresolved. |
| E · Update and rollback | PASS | Local version change `0.1.0 → 0.1.1 → 0.1.0` with an isolated test build and unchanged schemas. Incompatible rollback is blocked. No production database migration was attempted. |
| F · Offline distribution | PASS | Network-denied macOS core and full installations, Linux container core install with network disabled. Additional SDK wheels are platform-specific. |
| G · Platform compatibility | PARTIAL | Only the environments below have execution evidence. |
| H · Production release readiness | BLOCKED | No production release authorization, signed provenance, infrastructure or production recovery proof. |

| Operating environment | Status | Scope |
| --- | --- | --- |
| macOS 27.2.1, Apple Silicon arm64 | PASS | Native isolated installs, full local MCP, offline tests and separate Codex checks. The extra wheel archive is for regular CPython 3.14 only. |
| Linux aarch64, Docker `python:3.12-slim` with CPython 3.12.16 | PASS | Non-root, read-only container, private tmpfs, `--network none`, portable developer install, doctor, init, source scan and discovery, detach, uninstall and separate sdist install. Linux MCP bundle and complete Linux regression suite NOT RUN. |
| macOS Intel, Linux x86-64, WSL | NOT RUN | No corresponding interpreter host exercised. |
| Native Windows | BLOCKED | Requires a supported activation lock and launcher. PowerShell forwarding script NOT RUN. |

## Developer demonstration

The [command record](../evaluations/phase-10-onboarding.json) contains 35 invocations across 20 milestones. It records arguments with portable path placeholders, durations, selected output fields, full stdout digests and byte-preservation checks. The script creates its own fictional fixtures. It verifies the installed import location and uses a fresh HOME, an isolated interpreter, a restricted PATH and independently extracted archives. The macOS test denied networking to the process tree. Dependency acquisition and the earlier native model evaluation are separate activities.

1. Install the full profile from the extracted release with the matching local wheelhouse. Check the launcher and imported module path. Run the initial doctor.
2. Initialize an existing fictional custom addon project, detect declarations, scan the index and search for purchase approval. Select the source discovery skill and backend developer role. Generate a bounded packet with source evidence and mandatory rules.
3. Start local STDIO, negotiate the protocol and discover 33 tools under the configured developer MCP profile. The separate minimal Codex probe advertises four. The complete catalog contains 47.
4. Run the FAST quality profile. Its result was **WARNING** for `manifest-dependency` and `access-model` on the small synthetic fixture. No blocking result occurred. Plan requirement analysis and recall one reviewed, approved and activated synthetic memory. The plan alone creates no persisted workflow history.
5. Reinstall and repeat initialization. Preview and execute the controlled upgrade and rollback. Verify version commands and hashes for configuration, memory, quality, source index and ignore rules. Recheck [doctor](../evaluations/phase-10-doctor.json), detach and uninstall. Verify the original developer files and retained private databases.
6. In a [separate 56-command run](../evaluations/phase-10-projects.json), initialize projects A, B and C with separate configurations, indexes, memory events and persisted workflow runs. Verify foreign access denial, update and detach B. The older series is an isolation fixture only. No older-version compatibility promise follows.

### Reproduce locally

Use new temporary paths, a reviewed checkout, a compatible local wheelhouse and an appropriate network-denied environment. The demonstrations use an installed CLI, with no hosted model calls.

```sh
WORK="$(mktemp -d)"
python3 -B scripts/build_release.py --output "$WORK/base"
python3 -B scripts/build_release.py --output "$WORK/next" --test-version 0.1.1
python3 -I -B scripts/demonstrate_phase_10.py --bundle "$WORK/base" --upgrade "$WORK/next" --wheelhouse "$WHEELS"
python3 -I -B scripts/demonstrate_phase_10_projects.py --release "$WORK/base" --update "$WORK/next"
python3 -B scripts/evaluate_phase_10.py
```

### Performance

See the [measured values and method](../evaluations/phase-10-performance.json). One local full install on the Apple M5 took 3.390 s. First explicit CLI launch took 456 ms and the median of five additional fresh processes was 115 ms. The installer had already performed health checks. Doctor, project initialization and static indexing took 217, 126 and 127 ms. MCP readiness took 223 ms within a 759 ms end-to-end probe. Update, rollback and uninstall took 3.652, 0.877 and 0.921 s. The initial application used 53,863,951 logical bytes. Peak child RSS was 89,751,552 bytes. These values describe this machine and sample only. Downloads were outside the timed run.

A separate `tracemalloc` run recorded 17,924,207 peak Python-allocated bytes for the offline doctor including the CLI import. This excludes native allocations. The portable ZIP was 812,229 bytes, wheel 806,387 bytes, sdist 557,928 bytes and optional wheel archive 9,531,043 bytes.

## Acceptance criteria

These results apply to the local scope above. The [A–Z report](../evaluations/phase-10-results.json) maps 26 outcomes to 25 distinct test methods. Interruption and health failures use injected faults. A process killed between independent file replacements or a physical power loss may still need manual recovery.

| ID | Status | Evidence |
| --- | --- | --- |
| P10-01 | PASS | 673 prior files retained, 181 protected reports, tests and evaluation files byte-identical. |
| P10-02 | PASS | [Build metadata](../pyproject.toml), [backend](../eoc_build.py), offline pip and isolated uv tool install. |
| P10-03 | PASS | Direct wheel matches the wheel built through the sdist. |
| P10-04 | PASS | Gzip source archive installed through pip without an index. |
| P10-05 | PASS | Console entry and module version agree outside the checkout on all six Python builds. |
| P10-06 | PASS | [Allowlist](../distribution.json), 356 verified files including 274 packaged resources. Missing and changed files rejected. |
| P10-07 | PASS | Shell and Python bootstrap, POSIX activation, command conflicts and isolated roots. Windows status is separate. |
| P10-08 | PASS | [Wizard test](../tests/test_phase_10_projects.py) checks interactive choices and cancellation. |
| P10-09 | PASS | Unattended init and reinstall use reviewed CLI options without a TTY. |
| P10-10 | PASS | [Seven profiles](../evaluations/phase-10-profiles.json) installed, diagnosed and uninstalled in disposable roots, including a separate editable exercise. |
| P10-11 | PASS | Existing synthetic Odoo layouts, custom-only project, external core and explicit roots. No live customer work. |
| P10-12 | PASS | A, B and C have different identities, stores, runs and audit events. Moved and copied roots refused. |
| P10-13 | PASS | Original instructions, unrelated hooks, TOML and ignore content retained or restored. Changed ownership blocks removal. |
| P10-14 | PASS | Repeated application and adapter setup preserve existing entries. |
| P10-15 | PASS | Codex CLI 0.166.0 discovered 48 skills, 18 roles, minimal MCP and existing configuration. A single candidate native tool call matched the audit. |
| P10-16 | PASS | Clean installed developer export and [portable adapter tests](../tests/test_phase_10_adapters.py). Manual integration only. |
| P10-17 | PASS | [Fictional policy](../examples/phase-10-organization/organization.yaml) applied and weaker settings refused. Standards and template text remain guidance. |
| P10-18 | PASS | Doctor checks required assets, project identity, optional tools and read-only SQLite. [Negative checks](../tests/test_phase_10_distribution.py) preserve foreign files. |
| P10-19 | PASS | Local bundle inspected, staged, health checked and activated with former generation retained. |
| P10-20 | PASS | [Installer tests](../tests/test_phase_10_installer.py) reject wrong pin, modified wheel, missing asset and unsafe path. Publisher authentication NOT RUN. |
| P10-21 | PASS | Onboarding verifies actual post-update and post-rollback CLI versions. Incompatible schemas refused. |
| P10-22 | PASS | Project and database hashes verified across upgrade, rollback and separate multi-project run. |
| P10-23 | PASS | Cached-wheel repair and ownership conflict checks. |
| P10-24 | PASS | Detach restores managed edits without deleting project evidence. |
| P10-25 | PASS | Uninstall preserves unrelated files and refuses unexpected edits. |
| P10-26 | PASS | Offline scope restricted to the preinstalled Python prerequisites and platform inputs above. |
| P10-27 | PASS | All 20 developer milestones exercised. Synthetic quality warnings recorded independently. |
| P10-28 | PASS | 26/26 named outcomes in the [failure and recovery report](../evaluations/phase-10-results.json). |
| P10-29 | PASS | Real installed STDIO server, SDK discovery and read calls with separate profile checks. |
| P10-30 | PASS | All 419 prior tests plus 47 additional tests exercised on each of six Python builds. |
| P10-31 | PASS | Baseline triaged, 44 findings resolved. Package-wide Ruff still returns FAIL with 12 findings. No lint configuration changes. |
| P10-32 | PASS | Single-host timings, archive sizes, installed bytes, peak child RSS and traced Python allocation measured. |
| P10-33 | PASS | [English](phase-10-quick-start.md) and [Myanmar](phase-10-quick-start-my.md) command blocks exercised in a temporary HOME. |
| P10-34 | PASS | Local payload inventory, wheel metadata, checksums, dependency archive, sanitized starter and clean comparisons. |
| P10-35 | PASS | Extracted portable ZIP installed under network denial, including the matching optional wheelhouse for full mode. |

## Python compatibility and regression evidence

The baseline used the host Python for the offline suite and a separate SDK venv at the matching version for protocol tests. The same split was used on a fresh extracted Phase 10 snapshot. Each row below covers one interpreter, not a unique OS. All checks in each row passed without test skips. The accompanying archive validation JSON records commands and exit codes.

| CPython on macOS arm64 | Offline | Integration | Earlier scenarios | Phase 10 | Validators | Fresh wheel |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 3.11.15 | 439 | 27 | 143 | 26 | 8 | PASS |
| 3.12.13 | 439 | 27 | 143 | 26 | 8 | PASS |
| 3.13.16 | 439 | 27 | 143 | 26 | 8 | PASS |
| 3.14.6 | 439 | 27 | 143 | 26 | 8 | PASS |
| 3.14.8 | 439 | 27 | 143 | 26 | 8 | PASS |
| 3.14.10 | 439 | 27 | 143 | 26 | 8 | PASS |

The integrity comparison retains all 673 previous paths. Tests include a regression for interpreter symlinks. A copied virtual environment created through a user-level Python 3.12 symlink initially failed to locate the standard library. Bootstrap now resolves the base interpreter first. The quick-start run through that symlink succeeded. For memory statistics on an empty project, initialize the memory store first. Earlier commands retain their prerequisites. One initial uninitialized statistics probe failed as expected for a missing store, then succeeded after `memory init`.

The eight validators cover the repository, rules, knowledge, skills, agents, commands, workflows and hooks. Additional runs check the MCP doctor, schemas and catalog, native skill and role discovery, synthetic workflow recovery and offline rework. Saved Phase 6, 9 and 10 evaluation JSON matched byte for byte. Separate optional SDK sessions run only against local transports or isolated fixtures.

## Release decision

Production remains **BLOCKED**. Local rollback tests demonstrate compatible application generations. Production release approval and the earlier release and rollback evidence admission requirements remain open. Other limits include unsigned artifacts, unverified target platforms, pending dependency and privacy reviews, the 12 lint findings and no live Odoo or Enterprise runtime validation in this phase. Live Odoo authentication, external EOC peer credentials, direct provider testing and hosted ChatGPT remain subject to [the earlier restrictions](phase-9-acceptance.md). No global settings, real customer repositories, production systems or remote Git references were changed. Work stops at Phase 10.
