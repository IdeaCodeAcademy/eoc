# Project-local Codex and manual ChatGPT setup

Start in the authorized Odoo project root with an installed `eoc` command. An active Python environment containing EOC can use `python -m eoc` instead. Run the preview first. The commands below assume a trusted project and a reviewed local installation.

| Surface | What EOC supplies | What remains under human control |
| --- | --- | --- |
| Codex | Project instructions, skill entries, custom roles and optional STDIO or hook configuration | Project trust, authentication, execution permissions and individual hook trust |
| ChatGPT manual | A small ZIP of reusable instructions, templates, selection guides and a fictional example | Extracting, reviewing and sharing approved material |
| ChatGPT hosted MCP | [Requirements and limitations](phase-9-platforms.md) | Private identity, infrastructure, authorization and any registration. Hosted access was NOT RUN. |

## Codex

```sh
eoc setup codex --project . --dry-run
eoc setup codex --project . --non-interactive
eoc setup codex --project . --non-interactive
```

Standard setup adds a marked block to `AGENTS.md`, entries under `.agents/skills/` and standalone role configurations under `.codex/agents/`. It leaves `CLAUDE.md`, `GEMINI.md`, Git hooks and unrelated Codex files alone. Managed installations and initialized projects must enable the adapters component for project-local setup. EOC filters entries by target series, edition, the intersection of enabled components and any organization allowlists. MCP registration requires agreement between the project and host targets. An uninitialized project uses the provisional 20.0 Community target with up to 48 canonical skills and 18 roles.

Each skill keeps the canonical name and trigger description. Its instructions load the reviewed procedure from the shared EOC core using `eoc skills show NAME`. Supply the reviewed procedure manually if no shell is authorized. The [role adapter](../eoc/codex_agent.py) generates project TOML from canonical role bodies. Generated guidance grants no new access. Inspect higher-priority `AGENTS.override.md` files and instruction size limits if guidance is missing.

For a smaller selection, start from a clean integration and repeat `--skill` or `--agent`. Use `--no-skills` or `--no-agents` to omit a family. To reduce an existing selection, remove that integration first. An existing file edited by its owner will block automatic removal.

```sh
eoc setup codex --project . --skill odoo-source-discovery --agent odoo-source-researcher --dry-run
```

### Optional project MCP registration and hooks

Use a full installation with the optional [MCP dependencies](../mcp/requirements.txt). The following example assumes an authorized Odoo 20.0 project with no conflicting setup. Review the proposed EOC project files before the first material change.

```sh
eoc init --project . --profile full --mcp local --non-interactive --dry-run
eoc init --project . --profile full --mcp local --non-interactive
eoc setup codex --project . --mcp --hooks --dry-run
eoc setup codex --project . --mcp --hooks --non-interactive
eoc mcp doctor --project .
eoc mcp test --project . --transport stdio
codex mcp list --json
```

- `--mcp` registers `[mcp_servers.eoc]` in the project `.codex/config.toml`. The list of enabled tools comes from the effective scoped Phase 9 registry. With no host settings the server selects its four-tool minimal profile. A requested `--mcp-profile` must respect the operator's pinned profile. Setup does not enable external peers or change host authentication. It does not alter a disabled or incompatible private policy.
- Managed installations use their stable launcher. A direct wheel or editable installation references the current interpreter. Machine-specific registrations belong in the authorized local workspace. Keep them private when sharing a repository. After moving an interpreter, regenerate the registration under the intended environment. Re-run setup after a profile change to refresh the client list.
- `--hooks` stages the [Phase 7 advisory callbacks](phase-7-platforms.md) on supported POSIX hosts in `.codex/hooks.json`. Review SessionStart, SessionEnd and Stop with the local Codex hook UI. This command grants no hook trust. Avoid duplicate callbacks across native host layers. If the project already owns a hooks file, omit `--hooks` and review `eoc hooks codex-config --project . --format json` separately.
- Inspect instructions, skill discovery, roles and MCP availability in a fresh trusted Codex session. Review `codex mcp list --json` locally. Its output alone cannot establish a model call. No global configuration change or plugin installation is required.

For a local Odoo task, inspect `eoc context build --project . --task discovery --query "purchase approval"`, then review appropriate quality checks such as `eoc quality check --project . --profile FAST`. Keep runtime claims separate from static evidence.

### Preservation and removal

```sh
eoc setup codex --project . --remove --dry-run
eoc setup codex --project . --remove --non-interactive
```

The [project transaction](../eoc/project_files.py) verifies ownership, file hashes and modes. A conflicting managed section returns a proposed redacted patch. Review it locally. The operation stops on ambiguous TOML, existing unmanaged targets or changed owned content. Repeating the same setup preserves original files and avoids duplicate entries. The removal command targets only the Codex integration. `eoc project detach --project .` includes every EOC project integration and leaves persistent project evidence and private backups intact. Keep `.eoc/` out of version control.

### How to reproduce isolated validation

From the EOC source tree, invoke the [probe](../scripts/check_phase_10_codex.py) using the interpreter of a separate installed wheel with the MCP extra. The `-I` option isolates Python from the checkout. The probe uses the existing Phase 4 skills and Phase 5 role diagnostic helpers. The installed application handles setup and launches the server.

```sh
"$EOC_PYTHON" -I -B scripts/check_phase_10_codex.py
# Optional, only with authorization for one hosted model turn
"$EOC_PYTHON" -I -B scripts/check_phase_10_codex.py --native
```

The default test uses a disposable Git project, temporary HOME and CODEX_HOME and blocked proxy settings for Codex discovery. It checks skill paths through `skills/list`, role descriptions through `codex debug prompt-input`, the project MCP registration and the advertised tools on an actual SDK session. It also compares existing files after a repeat and removal.

The optional test reuses only the generated EOC transport in a separate ephemeral read-only turn using existing authentication. It limits the client to `eoc_knowledge_search`, disables shell, web search and apps, and verifies the model event against a fresh audit entry. This can consume account quota. Record SDK discovery, native model invocation, agent invocation and hook execution separately. No external action is requested.

The [candidate wheel receipt](../evaluations/phase-10-codex.json) records successful Codex CLI 0.166.0 discovery of 48 skills and 18 role definitions, four minimal-profile tools and one successful model-driven read matched by a server audit entry. No shell calls occurred. Automatic hook execution and model-driven custom-agent invocation were NOT RUN.

Read the [OpenAI project instruction guide](https://developers.openai.com/codex/guides/agents-md/), [skills guide](https://developers.openai.com/codex/skills/), [subagent configuration](https://developers.openai.com/codex/subagents/), [MCP setup](https://developers.openai.com/codex/mcp/) and [hook trust rules](https://developers.openai.com/codex/hooks/). Behavior depends on installed CLI capability and trusted project scope.

## ChatGPT manual starter

```sh
eoc setup chatgpt --project . --profile developer --dry-run
eoc setup chatgpt --project . --profile developer --non-interactive
eoc export chatgpt --profile business_analyst --output chatgpt-analysis.zip
eoc setup chatgpt --project . --remove --non-interactive
```

`setup` manages `.eoc/artifacts/chatgpt-starter.zip` in the project. `export` writes a separate ZIP into an existing directory. Its default filename is `chatgpt-starter.zip`. Existing identical bytes are reused. A different existing file or symlink is refused. A standalone export remains with its owner after project detachment.

The starter is built from canonical public resources only. Neither command reads project source or private memory for inclusion. There are no endpoint settings, user-specific configuration, credentials, indexes, transcripts or database files in the package. Output profiles choose a starting recommendation and content depth independently of installed component permissions.

| Export profile | Starting task |
| --- | --- |
| `minimal` | Source discovery with guides only |
| `developer` | Model inheritance and backend development |
| `business_analyst` | Requirement analysis and business acceptance criteria |
| `qa` | Regression testing and QA |
| `full` | Module architecture plus a workflow index |

Extract the archive and read `START.md`. Review `instructions.txt`, then copy it into an authorized ChatGPT project. Fill the ticket or begin with the fictional purchase example. Review the command, agent and skill guides before selecting a role. Profiles above minimal include one reviewed role and one procedure. Import only approved redacted evidence as outlined in `context.md` and record the result using `handoff.md`. A manual response cannot approve an EOC workflow or verify a live target.
