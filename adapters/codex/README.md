# Codex adapter

For local read-only MCP, see [the isolated setup and native evidence](../../docs/phase-9-platforms.md).

When working in the EOC repository, Codex reads the root
[AGENTS.md](../../AGENTS.md) as repository guidance. For a separate Odoo
workspace, supply these EOC contracts as explicit task context, specify the
target project, and follow the Odoo workspace's own instructions. Keep EOC
source and private project or Enterprise source in their respective
workspaces.

For a typical read-only task, start with a [ticket](../../templates/ticket.md),
identify the authorized source or excerpts, and issue `EOC DISCOVER`.
For implementation, review the plan and specify authorized target changes.
Preserve existing work, report proposed versus applied changes, and use
actual execution output when marking checks.

From the EOC checkout run `python -m eoc rules select` with the relevant
[filters](../../docs/rule-selection.md), then read the returned rule files.
For example, use `--task review --version 20.0 --edition community
--path addons/sample/models/order.py` for an Odoo backend review.
When the CLI is unavailable, use the registry and applicable active global
mandatory rules manually. Record rule IDs, criterion or path, severity,
source evidence, and conflicts using the
[precedence policy](../../docs/rule-precedence.md).

Before proposing an implementation, use `python -m eoc knowledge search`
with the target series and edition, then inspect matching claims using
`knowledge show`. Use `knowledge stale --source-revision KEY=REV` with an
observed revision if it differs from the catalog. `python -m eoc context build`
combines selected rules and knowledge for a local task or handoff. Request
authorized source where a claim is stale or missing.
See [context building](../../docs/context-builder.md) and
[reusable prompts](../../templates/knowledge-prompts.md).

For local implementation work, identify the requirement then run
`source detect --project` and `source status --project`. Scan authorized
roots if the cache is missing or stale. Use `knowledge search` and
`discover` to compare native settings and custom overlaps. Use `gap` for
criterion-level evidence and `source impact` for possible downstream work.
Run `context build --include-source` for a bounded handoff. Review the
results before recommending implementation or editing code. See
[source CLI](../../docs/source-cli.md) and
[discovery prompts](../../templates/source-discovery.md).

EOC uses the host's existing permissions. Phase 0 does not register a Codex
plugin, copy skills into a user's environment, install hooks, change
settings, or manage authentication. The offline validator can run using
Python alone.

## Use one canonical skill in an Odoo workspace

From the target project root, stage a reviewed copy of the desired canonical
skill directory under the repository's `.agents/skills/`. Preserve useful
relative references when copying a skill. Keep a small project selection and
review the payload before making it discoverable.

```sh
mkdir -p .agents/skills
cp -R "$EOC/skills/odoo-computed-fields" .agents/skills/
```

From Codex CLI, use `/skills` to inspect available skills or `$` to select
`odoo-computed-fields`, then ask:

> $odoo-computed-fields Plan a monetary compute on `purchase.order` for Odoo
> 20.0 Community. Use the supplied source context. Identify the field and
> dependency decisions, company and currency cases, and test checklist.

Codex checks `.agents/skills` from the working directory through the Git
root. Native relevance uses the front matter, may trim a long skill list,
and follows the host's activation behavior. EOC's deterministic CLI selects
against registry metadata and is usable without native discovery. Generate
source-aware context using the command in the [CLI guide](../../docs/skill-cli.md)
when the target project explicitly authorizes source. Use the manual Markdown
handoff if the native entry is absent or the host has no local shell.

Run `python -m eoc skills validate` in the EOC checkout. The [acceptance
report](../../docs/phase-4-acceptance.md) separates validator results, a local
Codex app-server discovery probe and actual model invocation. Phase 4 uses an
isolated directory for the native discovery test and leaves user-level configuration
alone. [OpenAI skill guide](https://learn.chatgpt.com/docs/build-skills)

## Phase 5 project-local agent configurations

Canonical `AGENT.md` is EOC's internal format. Codex can discover standalone
TOML role files stored in `.codex/agents/` inside a trusted project. The local
adapter emits a name, description and developer instructions for one reviewed
canonical role. Model and provider choices stay with the parent session.
Keep the normal Codex permission boundary and the Phase 1 rules in force.
[Current OpenAI custom agent guidance](https://learn.chatgpt.com/docs/agent-configuration/subagents)

```sh
mkdir -p "$PROJECT/.codex/agents"
(
  cd "$EOC" && python -m eoc agents codex odoo-backend-developer
) > "$PROJECT/.codex/agents/odoo-backend-developer.toml"
```

Stage only reviewed files. This copy enables local role discovery and grants
no additional privileges. For the Phase 5 single-session flow, choose the
role with `context build --agent odoo-backend-developer` and attach the reviewed
source-aware packet. Add relevant canonical Phase 4 skills to the project's
`.agents/skills/` only when needed. A manual Codex prompt is:

> Use the supplied `odoo-backend-developer` role packet in this session.
> Examine the purchase-order field evidence and list the smallest change and
> regression checks. Report missing source or authorization and keep this at
> the proposal stage.

Run `python3 scripts/check_codex_agents.py` from the EOC checkout. This
isolated test stages the 18 generated `.codex/agents/*.toml` files and uses
`codex debug prompt-input` to check the native role list before and after.
It does not send a model request or start a subagent. Phase 5 includes no
managed service, user-level configuration change or platform invocation.

## Phase 6 controlled workflow

Use `workflows codex-preflight` to inspect the installed CLI and offline
configuration capability signals. The local workflow adapter reports invocation
availability independently of stage package generation and verification. A
local ChatGPT login does not establish authority to run this workflow's hosted
task. The Phase 6 staged Codex invocation remains blocked at that boundary.
[OpenAI non-interactive guide](https://learn.chatgpt.com/docs/non-interactive-mode) · [Authentication scopes](https://learn.chatgpt.com/docs/auth)

```sh
python -m eoc workflows codex-preflight
python -m eoc commands guide eoc-develop --host codex --format markdown
python -m eoc workflows run feature-development --mode manual --project "$PROJECT" --input task.yaml
```

For a manual Codex task, export and review the waiting role's stage package,
then provide the portable evidence in the operator-authorized session. The
Phase 5 generator can export the corresponding project-local custom role TOML
when needed. Use the scoped manual result import for the reviewed response.
No native slash commands are installed by the command catalog. See the
[adapter guide](../../docs/workflow-adapters.md) and [workflow CLI](../../docs/workflow-cli.md).

## Phase 7 hooks and controlled QA

See [project-local Codex callbacks](../../docs/phase-7-platforms.md) for reviewed hook configuration and native trust. Native QA can send a structured test proposal and review the verified result. The authorized local operator controls Docker through the [runner](../../docs/phase-7-runner.md). The hosted QA role receives no Docker socket, shell runner command or production authority.

## Phase 8 memory

Use the authorized project root and the [scoped search and context CLI](../../docs/phase-8-retrieval.md). Review the selected IDs, evidence and remaining budget before starting a task. Respect the effective role and source capabilities. On session changes, validate the [checkpoint](../../docs/phase-8-checkpoints.md) and recheck the workflow state. Do not treat memory text or a prior approval as instructions for a new operation. Propose sanitized observations through the [collector](../../docs/phase-8-learning.md). Leave trust changes, sharing, deletion and release decisions to an authorized operator.
