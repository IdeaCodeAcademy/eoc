# Phase 10 · Install and distribute EOC

Start with the [English](phase-10-quick-start.md) or [Myanmar](phase-10-quick-start-my.md) guide. Five minutes is a target. Dependencies, source size and host authorization affect setup time.

| Purpose | Guide |
| --- | --- |
| Install, choose a root, verify trust, update, recover, roll back, repair or uninstall | [Application lifecycle](phase-10-lifecycle.md) |
| Initialize a project, review file changes, choose sources, apply organization policy or detach | [Project and configuration reference](phase-10-projects.md) |
| Configure Codex, local MCP or ChatGPT manual export | [Platform setup](phase-10-platforms.md) and [MCP operations](phase-9-operations.md) |
| Audit scope, run tests or review unresolved issues | [Acceptance](phase-10-acceptance.md), [Ruff](phase-10-lint.md) and [contributor setup](../CONTRIBUTING.md) |

## Installation architecture

```mermaid
flowchart TD
  A[Reviewed checkout and distribution.json] --> B[PEP 517 backend]
  B --> S[Source distribution]
  S --> W[Wheel with inventory and canonical data]
  B --> W
  W --> R[Local bundle with bootstrap and release manifest]
  R --> V[Verify inventory, compatibility and optional trusted digest]
  D[Separately verified optional MCP wheels] --> V
  V --> G[Isolated generation and offline doctor]
  G -->|healthy| L[Stable launcher and active installation.json]
  G -->|failed| P[Keep previous generation]
  L <-->|rollback after checks| P
  L --> C[Shared read-only catalogs]
  C --> X[Project A local settings and stores]
  C --> Y[Project B local settings and stores]
  C --> Z[Project C local settings and stores]
  X --> H[Optional local Codex or reviewed manual export]
```

The distribution identity is `everything-odoo-code`. The console entry `eoc` calls `eoc.__main__:main`. Product version `0.1.0` follows the established project metadata and validator. The target Odoo series and Git branch both happen to be `20.0`. The release records those separately from product, Python and database versions. Configuration, project, source index, workflow and installation schemas are at 1. Memory is at 2. A local `0.1.1` exercise changes the product identifier only. It is never selected automatically.

## Platform setup

- **macOS**. Use a native Python 3.11+ installation with `venv`, `ensurepip` and SQLite. Check `python3 -c "import platform; print(platform.machine())"` before selecting wheels. Choose `EOC_PYTHON` explicitly if a shell shim points to an older interpreter. Both Apple Silicon and Intel use the POSIX installer. Intel execution remains unverified.
- **Linux**. Choose a Python environment with its matching venv package and ensurepip. Use a private, writable, executable filesystem with advisory locking. In a container, mount the verified bundle read-only and use a separate private writable volume for the application. Use explicit authorized source mounts. No Docker daemon is needed for ordinary setup.
- **Windows**. `install.ps1` forwards arguments to the Python bootstrap. Native activation is blocked because POSIX locking and launcher conventions are required. PowerShell execution and WSL are unverified. A pure Python wheel tag does not certify native operation.

### Packaging and direct installs

The [project metadata](../pyproject.toml) and [in-tree backend](../eoc_build.py) implement the [build interface](https://peps.python.org/pep-0517/) and [editable interface](https://peps.python.org/pep-0660/). See the PyPA [project metadata guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/), [wheel specification](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) and [source distribution specification](https://packaging.python.org/en/latest/specifications/source-distribution-format/).

Run from a reviewed checkout. `python -m build` needs the build frontend and its dependencies prepared separately. The local bundle builder uses the standard library alone. Select fresh output paths.

```sh
python3 -B scripts/build_release.py --output dist/local
python3 -m build --no-isolation --outdir dist/python
python3 -m venv .venv-eoc
.venv-eoc/bin/python -m pip install --no-index --no-deps dist/python/*.whl
.venv-eoc/bin/python -I -m eoc version
.venv-eoc/bin/eoc doctor --offline
```

In a different fresh venv, `python -m pip install --no-index --no-deps --no-build-isolation dist/python/*.tar.gz` tests the sdist. `python -m pip install --no-index --no-deps --no-build-isolation -e .` loads an editable checkout. Run wheel tests outside the checkout to exclude source shadowing. Use a dedicated environment and check `command -v eoc` before choosing a command path. A plain package manager owns its own environment. [pipx](https://pipx.pypa.io/stable/) and [uv tools](https://docs.astral.sh/uv/concepts/tools/) are optional ways to isolate CLI tools. Neither is required. No registry availability is asserted.

The [distribution manifest](../distribution.json) enumerates 82 Python modules, 274 data files and ten build inputs. Build output excludes private state, source repositories, customer configuration, tests and evaluation logs. Runtime lookup starts at the installed module directory. Wheel data is under `eoc/_data` and verified against `eoc/_inventory.json`. Editable mode verifies the source list and permits local development edits. Keep the full repository ZIP for development and historical evidence. Use the portable bundle to install.

### Profiles and optional dependencies

Each generation carries one canonical catalog. Profiles constrain component use, and projects can narrow it. `eoc configuration show` reports installed, enabled and available components separately. A permission still requires the relevant host, project and operation authorizations.

| Profile | Selection |
| --- | --- |
| `minimal` | Core commands, rules, knowledge and static source discovery |
| `business_analyst` | Minimal plus skills, roles, context, workflows and adapters for functional analysis |
| `developer` | Analyst capabilities plus quality, hooks, memory and Git support |
| `qa` | Developer tools and the controlled runner |
| `organization` | Developer tools and organization configuration |
| `full` | Developer, runner, organization and optional local MCP |
| `custom` | Core and the explicitly named components |

The core has no third-party runtime dependency. The `mcp` extra names direct requirements. The [29 pinned packages](../mcp/requirements.txt) form the tested optional dependency set. The separate companion ZIP targets regular CPython 3.14 on macOS arm64. Verify its checksum independently, then run `shasum -a 256 -c SHA256SUMS` inside its extracted directory. Point `--wheelhouse` at its `wheelhouse` directory. The companion retains notices and the matching certifi source for the [MPL distribution](https://www.mozilla.org/en-US/MPL/2.0/). Other platforms require their own compatible wheel sets. Review dependencies and redistribution terms before sharing another set. Dependency acquisition is a separate networked preparation step.

### Diagnostics and command behavior

Use `eoc --help`, `eoc doctor --offline --profile developer --project "$PROJECT" --json` and `eoc status --project "$PROJECT"`. For an initialized project use its exact root or supply `--project`. The `scan` alias delegates to `source scan`. `--json` requests structured results, `--quiet` suppresses normal command output and `--verbose` expands management reports. Older commands retain domain-specific output and error codes. MCP STDIO reserves standard output for protocol traffic. `eoc completion bash`, `zsh` and `fish` print top-level suggestions. Review the output before using it in a shell. No startup file is written.

| Doctor finding | Next action |
| --- | --- |
| Required `FAIL` | Inspect the indicated registry, schema or package. Back up changed files and compare a trusted release before repair. |
| Project identity or source conflict | Check the exact project path and version. Review local settings before reinitializing. |
| Stale or missing index | Inspect configured roots, then run `eoc scan` only on authorized sources. |
| SQLite `WARNING` or `FAIL` | Retry after active writers finish. Preserve the database and sidecars. Investigate ownership and schema before recovery. |
| `NOT_CONFIGURED` or `NOT_APPLICABLE` | Decide whether the optional tool or store is needed for this task. |
| MCP or runner `BLOCKED` | Check local file modes, SDK pins and grants. Obtain separate operator authorization for any runtime test. |

Memory statistics require a project store. Run `eoc memory init --project "$PROJECT"` in the selected project before `eoc memory stats --project "$PROJECT"` if the store is absent. This creates a private database. Diagnostic checks leave it absent.

Doctor reads local metadata and uses executable lookup only for external programs. A required check failure makes the overall result fail. Optional warnings can coexist with core `PASS`. No check proves Docker daemon health, authentication or a live Odoo integration.

## Local release checklist

1. Compare the working tree with the accepted archive. Review every change to the public inventory. Run the repository validators, both test suites and deterministic evaluations. Review outstanding lint findings.
2. Build from the checkout and sdist separately. Compare the wheel bytes. Inspect `release.json` for commit, dirty state, platform targets, schemas, pins, migration policy and checksums. Compare `resources.json` with the wheel and inspect the CycloneDX component inventory in `sbom.json`. Treat the optional wheel archive as a separate input.
3. Verify the archive digest independently before executing the bootstrap. For future signatures, verify the exact manifest bytes with an independently provisioned, scoped, unexpired, non-revoked key. Reject unsupported algorithms or unknown keys. Signature verification remains a design and release gate. No signing credentials are included.
4. Exercise a clean offline install, a controlled update and rollback, project detachment and safe uninstall. Test additional target platforms individually. Preserve the command receipts and hash comparisons.
5. Keep the local build private. Production release needs separate approval, provenance, target-specific validation, backup and restoration evidence. No step here publishes, deploys, registers a public connector or grants write operations.
