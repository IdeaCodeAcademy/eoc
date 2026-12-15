# Host adapters

The adapters are manual instructions for using the same EOC contracts
in two hosts. Basic use requires access to the chosen host and no API key
in the EOC repository.

| Host | Phase 0 entry point |
| --- | --- |
| ChatGPT | [Project instructions and setup](chatgpt/README.md) |
| Codex | [Workspace instructions and setup](codex/README.md) |

Both hosts use the same [stages](../commands/README.md),
[evidence rules](../rules/README.md), and [handoff](../templates/handoff.md).
Each turns a user request into stage inputs and returns the stage output in
the available conversation or authorized workspace. Tool availability and
write authorization come from the host and user. In Phase 0 the adapters
provide no Python provider client, background worker, or tool dispatcher.

Use the [offline rule selector](../docs/rule-selection.md) to produce IDs and
paths when shell access is available. Otherwise, use the registry and follow
the manual procedure. Report rule violations with observed evidence and
what remains unverified. See the [conflict policy](../docs/rule-precedence.md).
Hosts receive selected rule text through their current context.

Phase 2 also supplies [portable knowledge context](../docs/context-builder.md).
The packet preserves scope and evidence flags across both manual adapters.
Phase 4 adds opt-in skill procedures to this handoff. Codex may also discover
selected canonical files staged in its local repository skill directory.

Future adapters should translate host-specific messages and tool calls at
this boundary while preserving project identity, stage, permissions,
evidence provenance, and validation status. Shared specifications must
work without provider IDs or prompt-format dependencies.
