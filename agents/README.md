# Specialized agents

EOC includes 18 canonical Odoo roles. The [registry](registry.yaml) points
at one `agent.yaml` and `AGENT.md` per role. Validate with `python -m eoc
agents validate`, inspect with `agents list` or `agents show`, and recommend
with `agents select`. One role or a proposed multi-role plan may be handed off
for human-controlled work. The repository agent definitions are role contracts.

| Team | Canonical roles |
| --- | --- |
| Business analysis and discovery | Business Analyst, Functional Consultant, Gap Analyst, Source Researcher |
| Engineering | Architect, Backend Developer, Frontend Developer, Report Developer, Integration Engineer, Performance Engineer |
| Assurance | Code Reviewer, Security Reviewer, QA Engineer, Debugger |
| Operations and communication | Migration Engineer, DevOps Engineer, Documentation Writer, Release Manager |

The [architecture](../docs/agent-architecture.md) defines the internal format
and provider boundary. The [agent CLI](../docs/agent-cli.md),
[capability guide](../docs/agent-capabilities.md), and
[authoring and extension guide](../docs/agent-authoring.md) describe how to use
the library. Role selection and planning stay offline. A host can follow the
[ChatGPT](../adapters/chatgpt/README.md) or [Codex](../adapters/codex/README.md)
manual adapter.
