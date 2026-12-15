# Integrating existing Odoo projects

Use one [managed installation](phase-10-lifecycle.md) for independent local projects. Run commands as the project owner and select only trusted directories you are authorized to inspect. No action in this guide needs a live Odoo database. Setup never starts Docker, executes addon code, runs Git hooks or requests a connector credential.

## Inspect and initialize

Set `PROJECT` to the existing project root. Preview the configuration and inspect the source list before creating a static index. Paths with spaces and Unicode are supported.

```sh
eoc init --project "$PROJECT" --dry-run
eoc setup --project "$PROJECT" --interactive
eoc status --project "$PROJECT"
eoc configuration show --project "$PROJECT"
eoc doctor --offline --project "$PROJECT" --json
eoc source detect --project "$PROJECT"
eoc scan --project "$PROJECT"
eoc discover "purchase approval" --project "$PROJECT"
```

Use `--language my` for Myanmar prompts and see the [Myanmar quick start](phase-10-quick-start-my.md). Enter keeps a suggested value. The wizard uses the platform path separator for multiple directories. Enter `-` to omit a source category. Type `!` to cancel. At the final preview, only `yes` applies changes. `--dry-run` previews without writing. `--non-interactive` applies the specified choices without asking questions. An automated caller should inspect a dry run and only then issue the same arguments with `--non-interactive`. Both `setup` and `init` accept these options. Use the explicit [host setup commands](phase-10-platforms.md) to add native files or generate a manual ChatGPT package.

The inspector considers standard Odoo layouts, a repository of custom addons alone, manifest-level roots, configuration files and literal Compose declarations. It reports existing AI instructions, Git metadata and ordinary local hooks, Codex and editor configuration, existing skills, rules, EOC integration and MCP configuration. It does not resolve external worktree metadata, alternate hook directories, Compose variables, remote mounts or developer-specific shell settings. Arbitrary nested roots in a monorepository should be provided explicitly.

For a core repository elsewhere and two selected addon directories under the project, use the following form. Set `COMMUNITY` to the absolute, authorized source directory. Relative source names resolve against `PROJECT`. Include all intended paths when overriding a source category.

```sh
eoc init --project "$PROJECT" --non-interactive --profile developer \
  --odoo-version 20.0 --edition community --community "$COMMUNITY" \
  --custom-addons "custom addons" --custom-addons "regional addons" --docker native
```

Repeat `--oca DIR` for OCA roots. Use `--enterprise DIR --edition enterprise` only for an explicitly authorized Enterprise checkout. Existing discovery files remain unchanged. External roots and Enterprise locations from an unselected legacy configuration require explicit authorization in the wizard or command. Previously initialized local selections persist. The source interpreter reads declaration metadata and checked configuration. It cannot infer company settings, access rights or installed addons. Inspect the [source discovery limits](source-engine.md).

## Configuration and ownership

| Location | Purpose |
| --- | --- |
| `.eoc/project.yaml` | Portable project choices, target, EOC version constraint, component set and reviewed organization policy. Contains no selected machine paths. Review privacy before sharing a copy. |
| `.eoc/local.yaml` | Private Phase 3 configuration including selected source locations. The CLI supplies it automatically in initialized projects. |
| `.eoc/installation.json` | Registration with a canonical project fingerprint and original EOC product version |
| `.eoc/project-files.json` | Project-local ownership, digests, modes and references to pre-edit backups |
| `.eoc/backups/` | Local, private originals of merged developer files. These may contain sensitive data. |
| `.eoc/mcp.json` | Optional local, read-only Phase 9 configuration with no external connectors |
| `.eoc/source.sqlite3`, `.eoc/memory.sqlite3`, `.eoc/workflows.sqlite3` | Independent source index, evidence, review history and workflow state. Created by the relevant commands when requested. |

Project and organization YAML use the JSON subset. Keep `/.eoc/` ignored by Git and out of archives. `--git ignore` requests a marked ignore section and leaves an existing matching entry alone. Never commit the private ownership file, backups, databases or connector settings. Use the portable policy as a review reference and initialize each machine separately. The fingerprint used by Phase 3 and the ledgers is derived from the canonical root. Moving or duplicating a directory with its private state results in a mismatch. Restore the original path for existing evidence or use a fresh project and separately reviewed portable inputs. Do not copy or relabel the databases. There is no central identity registry.

| Option | Interpretation |
| --- | --- |
| `--scope shared`, `project`, `venv` | Record the selected installation context. Actual application placement is controlled by the installer. |
| `--profile` | Select `minimal`, `developer`, `business_analyst`, `qa`, `full`, `organization` or `custom`. Repeat `--component NAME` for custom selection. The application's enabled set and the project's selection both constrain use. |
| `--platform manual`, `codex`, `chatgpt` | Record the intended AI platform. Platform installation is a separate action. |
| `--odoo-version`, `--edition` | Static series and edition. A source version conflict prevents initialization. The default series is provisional when no version can be detected. |
| `--requires-eoc` | Product version checks accept comma-separated numeric comparisons such as `>=0.1.0,<1.0.0`. Quote the expression in the shell. |
| `--docker auto`, `native`, `compose` | Record a development preference. This grants no runtime authority. |
| `--mcp local`, `off` | Request a local developer MCP profile with knowledge reads and enabled source reads only, or omit managed MCP integration. Requires an enabled MCP component for local mode. Use a compatible SDK installation to start it. |
| `--memory manual`, `off` | Keep explicit local memory operations available within grants or deny memory commands and explicit recall |
| `--quality-profile FAST`, `STANDARD`, `STRICT` | Choose the default local quality check, subject to an organization minimum |
| `--language en`, `my` | Select wizard guidance. Canonical catalogs remain in English. |

Re-run the setup command for profile or source changes. Existing user-authored files are never adopted as managed complete files. For a marked section, EOC preserves the pre-edit bytes, validates structured TOML when relevant and verifies hashes and permission modes before replacement. A changed managed file or ambiguous merge blocks the full batch with `CONFLICT`. Review the proposed section patch where supplied. Patches omit existing contents and may use local placeholders. Reconcile private files manually before retrying. Preserve independent changes in a separate copy when restoring a managed preimage.

File changes use an exclusive project setup lock, private temporary files and per-file atomic replacements. Ordinary write exceptions unwind the current batch. These semantics cannot make a group of filesystem changes atomic across power loss. If a process was forcibly terminated, confirm no writer is active, compare the project ledger, original backups and a separate trusted project backup, restore the affected files and remove an abandoned empty `.eoc-setup.lock` before retrying. Never bypass a failed ownership check.

## Organization distribution

For a team of 20 developers, circulate the same checked local bundle and a separately reviewed organization policy. Keep individual source roots, workstation preferences, credentials, history and identity files on each developer's machine. A manager should distribute the approved digest separately and protect the policy with the organization's existing access controls.

Use the [fictional example](../examples/phase-10-organization/organization.yaml) as a starting point. From the repository root, initialize a new selected project as follows.

```sh
ORG=examples/phase-10-organization/organization.yaml
eoc init --project "$PROJECT" --organization "$ORG" --dry-run
eoc init --project "$PROJECT" --organization "$ORG" --non-interactive
eoc configuration show --project "$PROJECT"
```

The validator checks the schema, approved canonical skill and agent names, required rules, quality choices and disabled connector references. The CLI applies required rule IDs during explicit rule selection and context generation, enforces the allowed profile and Odoo series and rejects quality checks below the floor. Codex setup restricts emitted roles and skills to approved names. In the example, a developer may use `STANDARD` instead of the suggested `STRICT`. `FAST` is disallowed. Unknown waiver keys are rejected. A changed organization requires separate review and detachment before replacement.

Standards, Git conventions, template text and approved extension names are operator guidance. An extension reference does not import code or install a registry. Review extension manifests separately using the [agent authoring guide](agent-authoring.md). Connector definitions remain disabled, with no token references accepted in this shared policy. Configure approved live integrations privately and separately. These local controls assume trusted filesystem ownership. They do not replace organizational access controls.

## Detach without deleting evidence

```sh
eoc project detach --project "$PROJECT" --dry-run
eoc project detach --project "$PROJECT" --non-interactive
```

Detachment restores untouched managed sections, removes unchanged integration files and retains private backups, source, indexes, memories, workflow and audit history. Keep the remaining private directory protected, including if detachment removed a managed ignore entry. The shared application remains installed. Removing the application or deleting persistent information requires separate, deliberate action. A modified file must be reconciled before detachment.

## Three-project demonstration

Build two unsigned test candidates in new local directories. These commands use the source checkout for building only. The [demonstration driver](../scripts/demonstrate_phase_10_projects.py) uses the extracted bootstrap and installed console executable in a fresh directory without importing source-tree EOC modules.

```sh
WORK="$(mktemp -d)"
python3 -B scripts/build_release.py --output "$WORK/initial"
python3 -B scripts/build_release.py --output "$WORK/update" --test-version 0.1.1
python3 -B scripts/demonstrate_phase_10_projects.py --release "$WORK/initial" --update "$WORK/update"
```

The [recorded exercise](../evaluations/phase-10-projects.json) used a shared developer installation and 56 CLI invocations. Project A contains synthetic 20.0 Community and custom addons. Project B uses a separate Community 20.0 fixture. Project C uses a 19.0 declaration solely for version isolation. Each project received its own source index, reviewed synthetic lesson, four memory events and an existing-feature discovery workflow stored in plan mode. Cross-project model, memory and workflow probes and a conflicting target confirmed isolation. The application upgrade preserved all three projects' configuration and SQLite file hashes. Detaching B preserved the databases and left A and C intact. Original fixture files were compared before the shared application was uninstalled. The temporary workspace is discarded. IDs and timestamps vary by run. No claims about full older-series runtime support follow from this exercise.
