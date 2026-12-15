# Everything Odoo Code

Everything Odoo Code (EOC) is an open-source, source-first AI agent harness for Odoo development. It includes static Community evidence for Odoo 16.0 through 20.0 and detects 11.0 through 15.0. Enterprise implementation and runtime compatibility remain unverified. The workflow can be followed from ChatGPT or OpenAI Codex and is designed to be portable to other model providers.

## Measure task outcomes offline

Read the [benchmark operator guide](docs/phase-12a.md). In a private operator
checkout, run `python -m eoc benchmark validate` then
`python -m eoc benchmark plan --mode pilot`. The ordinary installation excludes
the dataset and private evaluation assets. The public repository includes
the [native pilot controller](docs/native-pilot.md). Running it requires an
authorized operator checkout with the private freeze, public source archives
and an explicitly authorized subscription. The public checkout supports
offline development and tests without those materials. Keep submissions,
review keys and results outside the repository.

## Choose a target before development

Run `eoc version` for the installed product and `eoc versions detect --project .`
for the authorized Odoo project. Resolve conflicts first. Then use
`eoc versions show 19.0` for a reference profile or `eoc compatibility report --format json`
for the active project. Keep the shared installation separate from private project state.
The current local development build is **0.2.0a4**. Review the
[platform and rollback guide](docs/phase-11c1-platform.md) before changing an installation.

See the [Phase 11A guide](docs/phase-11a-architecture.md), [Myanmar examples](docs/phase-11a-quick-start-my.md)
and [acceptance matrix](docs/phase-11a-acceptance.md).

## Assess an Odoo migration

Run `eoc compare method purchase.order button_confirm --from 19.0 --to 20.0`
to inspect pinned public metadata in a directory without a migration config.
For an authorized project, review both endpoints with `eoc migration init` and
`eoc migration validate`, then run `eoc migration analyze`. No database is accessed.
See the [assessment guide](docs/phase-11b-guide.md), [optional migration tools](docs/phase-11b-mcp.md)
and [local acceptance](docs/phase-11b-acceptance.md).

## Validate a disposable Community runtime

Use `eoc runtime list` to inspect exact public source and image pins.
Read the [English](docs/phase-11c-quick-start.md) or [Myanmar](docs/phase-11c-quick-start-my.md)
quick start before granting any runtime authorization. The matrix runs on local
POSIX Docker hosts with the `qa` or `full` managed profile. Run `eoc platform doctor`
for host prerequisites. Use `eoc runtime report --format html` for the offline
dashboard. Review [execution and recovery](docs/phase-11c-runtime.md),
[reconciliation](docs/phase-11c1-reconciliation.md) and
[CI preparation](docs/phase-11c1-platform.md). Use the
[Phase 11C.1 procedure](docs/phase-11c1-runtime.md) for serial browser stability
cohorts and the [readiness profiles](docs/phase-11c1-readiness.md) for separate
release decisions. This unsigned alpha is for local evaluation.
Production release remains blocked.

## Install EOC 0.2.0a4 locally

Start with the [English quick start](docs/phase-10-quick-start.md) or the
[Myanmar quick start](docs/phase-10-quick-start-my.md). On macOS and Linux,
use a reviewed checkout or an extracted local bundle with Python 3.11+.

```sh
./install.sh --profile developer --dry-run
./install.sh --profile developer --non-interactive --shell
```

Use the reported executable path. In an authorized project run `eoc init --dry-run`
and `eoc setup --interactive`. Then run `eoc doctor --offline`. See the
[distribution guide](docs/phase-10-distribution.md), [application lifecycle](docs/phase-10-lifecycle.md),
[project and organization settings](docs/phase-10-projects.md), [Codex and manual ChatGPT setup](docs/phase-10-platforms.md)
and [acceptance report](docs/phase-10-acceptance.md).
This is an unsigned local build. Production release is blocked.

## Available capabilities

| Available | Planned |
| --- | --- |
| Manual host workflows, offline rules and knowledge, dynamic static source discovery, a private SQLite index, 48 Odoo skills, 18 specialized roles with deterministic selection and handoffs, bounded portable context, project-local workflow execution, event hooks, incremental quality profiles, an authorized local Odoo test runner, reviewed project memory, session checkpoints and optional read-only MCP server and client | Managed runtime orchestration, hosted connectivity and broader multi-agent coordination |

Phase 0 accepts Odoo 20.0 as a target. Each project still needs evidence for its actual edition, revision, effective addons paths, and runtime before EOC makes a claim about its behavior.

## Local MCP integration

Start with `python3 -B -m eoc mcp status` and the [quick start](docs/phase-9-operations.md).
The default profile offers four tools. The [base catalog](mcp/README.md) describes
47 tools, eight resource patterns and 13 prompts. [Connector mappings](docs/phase-9-connectors.md)
are explicit and disabled by default. See the [fictional threshold ticket](docs/phase-9-demonstration.md),
[Codex and ChatGPT guide](docs/phase-9-platforms.md) and [Phase 9 acceptance](docs/phase-9-acceptance.md)
for measured results and remaining live-system limits. Production release remains blocked.

## Use EOC

1. Choose the [ChatGPT setup](adapters/chatgpt/README.md) or [Codex setup](adapters/codex/README.md). Both use native host capabilities and the same [command protocol](commands/README.md).
2. Start with `EOC INIT` and identify the project, target version and edition, and any authorized evidence available. If you have no project source, start with the [fictional examples](examples/README.md).
3. Work through `SPEC → DISCOVER → PLAN` before requesting implementation. Use the [templates](templates/README.md) to carry ticket and evidence context across stages.

For local repository validation, use Python 3.11 or newer from the checkout root. The validator and tests run with the standard library and require no service credentials, Docker daemon, or OpenAI API key.

```sh
python3 scripts/validate_repository.py
python3 -m eoc rules validate
python3 -m eoc rules select --task backend --version 20.0 --edition community
python3 -m eoc knowledge validate
python3 -m eoc knowledge search "purchase approval" --version 20.0 --edition community
python3 -m eoc skills validate
python3 -m eoc agents validate
python3 -m eoc commands validate
python3 -m eoc workflows validate
python3 -m eoc workflows plan "Implement purchase approval by amount"
python3 -m eoc agents select "Create a purchase approval requirement" --explain
python3 -m eoc skills select "Add a computed field to purchase.order" --task backend --explain
python3 -m eoc context build --task backend --query "purchase approval based on amount" --version 20.0 --edition community --budget 8000
python3 -m unittest discover -s tests -v
```

For an authorized Odoo project, follow the [source discovery setup](docs/source-engine.md).

```sh
python3 -m eoc source detect --project "$PROJECT"
python3 -m eoc source scan --project "$PROJECT"
python3 -m eoc discover "purchase approval by amount" --project "$PROJECT" --format json
python3 -m eoc context build --task backend --query "Add a computed field to purchase.order" \
    --version 20.0 --edition community --include-source --project "$PROJECT" \
    --include-skills --budget 8000
```

## Phase 8 memory and learning

Review [project memory](memory/README.md) before enabling capture or retrieval. The offline engine uses SQLite and requires no provider key. These commands use disposable examples without touching a customer store.

```sh
python3 scripts/demonstrate_memory_lifecycle.py
python3 scripts/evaluate_phase_8.py
```

The [workflow demonstration](docs/phase-8-demonstration.md) separates generated context from one hosted QA assessment. See [Phase 8 acceptance](docs/phase-8-acceptance.md) for the compatibility and privacy limits. Production release remains blocked.

## Phase 7 local verification

```sh
python3 -m eoc hooks validate
python3 -m eoc hooks run after_python_edit --file models/asset.py --project "$PROJECT"
python3 -m eoc quality check --changed --project "$PROJECT"
python3 -m eoc quality check --staged --project "$PROJECT" --format json
python3 -m eoc runner preflight
python3 scripts/evaluate_phase_7.py
```

See the [hook catalog](docs/phase-7-hooks.md), [quality profiles](docs/phase-7-quality.md), [controlled runner](docs/phase-7-runner.md), [workflow enforcement](docs/phase-7-workflow.md), [platform setup](docs/phase-7-platforms.md) and [Phase 7 acceptance](docs/phase-7-acceptance.md).

## Repository guide

| Area | Entry points |
| --- | --- |
| Project policy and design | [Master instructions](AGENTS.md), [Architecture](docs/architecture.md), [Source discovery](docs/source-discovery.md), [Phase 0 acceptance](docs/phase-acceptance.md), [Phase 1 acceptance](docs/phase-1-acceptance.md), [Phase 2 acceptance](docs/phase-2-acceptance.md), [Phase 3 acceptance](docs/phase-3-acceptance.md), [Phase 4 acceptance](docs/phase-4-acceptance.md) |
| Skill library | [Architecture and host scope](docs/skill-architecture.md), [Registry](skills/README.md), [Authoring guide](docs/skill-authoring.md), [Selection](docs/skill-selection.md), [CLI](docs/skill-cli.md), [Local extensions](docs/skill-extensions.md) |
| Workflow contracts | [Agents](agents/README.md), [Skills](skills/README.md), [Rules](rules/README.md), [Hooks](hooks/README.md), [Commands](commands/README.md), [Workflows](workflows/README.md) |
| Evidence and integration | [Knowledge](knowledge/README.md), [Project memory](memory/README.md), [MCP](mcp/README.md), [Adapters](adapters/README.md), [Configuration](configurations/README.md) |
| Agent library | [Architecture](docs/agent-architecture.md), [CLI](docs/agent-cli.md), [Capabilities](docs/agent-capabilities.md), [Phase 5 acceptance](docs/phase-5-acceptance.md) |
| Local workflows | [Architecture](docs/workflow-architecture.md), [CLI](docs/workflow-cli.md), [Approvals](docs/workflow-approval.md), [Phase 6 acceptance](docs/phase-6-acceptance.md), [Phase 6.1 stabilization](docs/phase-6-1-acceptance.md), [Phase 6.1 remediation](docs/phase-6-1-remediation.md), [Native addon completion](docs/phase-6-1-native-completion.md) |
| Validation and delivery | [Scripts](scripts/README.md), [Tests](tests/README.md), [Evaluations](evaluations/README.md), [Roadmap](ROADMAP.md), [Changelog](CHANGELOG.md) |

See [Contributing](CONTRIBUTING.md), [Security](SECURITY.md), and the [Apache 2.0 license](LICENSE). The distribution includes EOC materials and synthetic examples. Licensed Odoo Enterprise source remains in separately authorized project environments.

The [ChatGPT instructions](adapters/chatgpt/instructions.txt) and [worked prompts](examples/eoc-prompts.md) carry forward the original EOC v0.1 manual workflow. Use the current specifications for this repository and its distributable scaffold.
