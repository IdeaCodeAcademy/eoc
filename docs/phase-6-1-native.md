# Phase 6.1 native execution and approval boundary

This opt-in evaluation uses Codex CLI 0.166.0 with an existing ChatGPT login. It uses the native custom definitions in a fresh project's `.codex/agents`, `codex exec --sandbox read-only --json`, and `spawn_agent` with the exact EOC `agent_type`. The host described parent/child isolation, including its current `fork_turns: none` option, through `codex debug prompt-input`. Authentication status was checked with `codex login status`. Native configuration discovery, hosted coordinator execution, child execution, output validation, and EOC ledger admission are distinct checks. [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) · [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode) · [Codex authentication](https://learn.chatgpt.com/docs/auth)

The first ephemeral analyst request reached the hosted model. The coordinator reported a missing parent rollout and there was no child execution proof. The persisted read-only request created a separately identified native analyst child with its own model attribution, token report, completion event and original output hash. The child returned structurally valid Burmese text despite the English artifact request. That result was passed unchanged inside the disposable ledger, with an English scope summary in the repository.

The source researcher completed its own hosted turn and returned a valid artifact before its coordinator reached the 160-second deadline and exited 124. A concurrent standalone probe saved its expected evidence during that request. The operator rechecked all six generated role definitions, task and workflow definitions before importing the source artifact. The architect then returned a valid design with a successful coordinator exit and an unchanged Git-visible file snapshot. The run reached `WAITING_APPROVAL` with two stored Phase 5 incoming handoffs and zero approval decisions. [Pending design](phase-6-1-pending-design.md) · [Ledger audit](../evaluations/phase-6-1-workflow-audit.json)

The shell and web tools were disabled by process-local CLI options. The analyst nevertheless used a host-provided tool to read its synthetic workspace inputs and role definition. The observed calls were checked for their scope. They stayed in the dedicated workspace, and there were no observed file writes by the child. The shell option does not disable host-provided tools. The source researcher, architect, developer, reviewer and QA children did not call auxiliary tools in their observed turns.

The verifier queries the local Codex state index read-only for the exact dedicated workspace and reads only matching child rollouts. It checks the parent-child relationship, role, workspace identity, started and completed turn records, nonzero platform-reported input/output tokens within that observed turn, and output shape. The local rollout format is host-specific and version-dependent. An unsupported format remains blocked. Host session logs, configuration, credential material and the private SQLite stores are outside the delivery. [Observed native evidence](../evaluations/phase-6-1-native.json)

The backend developer was invoked as a read-only capability probe and proposed file boundaries. The reviewer inspected the actual standalone fixture diff in a separate native child with a distinct identifier and no developer self-assessment. The QA child proposed applicable checks. The independently authored fixture and operator-run Odoo tests have their own provenance. The native QA session did not run Docker. [Native review record](phase-6-1-native-review.md) · [Independent collaborator review](phase-6-1-independent-review.md) · [Docker validation](phase-6-1-module.md)

## Observed workflow

```mermaid
flowchart LR
    A["Native Analyst"] -->|"Phase 5 handoff"| B["Native Source Researcher"]
    B -->|"Phase 5 handoff"| C["Native Architect"]
    C --> D["Waiting for human design approval"]
    D -.-> E["Development → Review → QA"]
```

The dotted transition is the planned approval-dependent path. The separate native role probes and Docker fixture results are outside this path.

## Reproduction

Run the isolated configuration check without signing in or making a model request.

```sh
python3 scripts/check_codex_agents.py
python3 -m unittest discover -s tests -p test_native_validation.py -v
```

Only use the following procedure when the operator has authorized hosted use of an existing ChatGPT entitlement for synthetic evaluation. The dedicated Git repository contains generated project definitions and test evidence. Process-local project trust is limited to that directory. The script requires authentication with ChatGPT and builds its subprocess environment from a limited set of host variables. Global configuration is outside its scope.

```sh
trial=$(mktemp -d)
git init -q "$trial"
mkdir -p "$trial/.codex/agents"
for role in business-analyst source-researcher architect backend-developer code-reviewer qa-engineer; do
  python3 -m eoc agents codex "odoo-$role" --project "$trial" > "$trial/.codex/agents/odoo-$role.toml"
done
python3 scripts/evaluate_phase_6_1_native.py \
  --workspace "$trial" \
  --research-brief examples/phase-6-1-asset-register/native-source-brief.txt \
  --allow-hosted-chatgpt
```

The workflow stage package selects EOC rules, knowledge and skills through the regular workflow context path. Phase 3's current, authorized Community source search and exact Git-tree inspection supply the public source brief. Native outcomes admitted through the portable manual import retain the ledger generation label `MANUAL_PROVIDED`. Phase 5 generates and validates incoming handoffs. The native call records separately identify the role, input hash, output hash, and child session. The approval stage accepts only an authorized human decision for the exact artifact. The trial ends at that stage or an earlier evidenced blocker.

Token counts are those reported by Codex for each coordinator and, separately, the cumulative child session at completion. Cached input is included in input counts. EOC context units, Codex tokens, and subscription billing are independent measurements.
