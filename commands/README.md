# Commands

`EOC <VERB>` is chat shorthand for requesting a stage. An ordinary language request can select the same stage. The user can include a ticket ID, target, evidence, and operation scope in the request. Phase 0 defines the protocol and supplies no command executable.

| Command | Result |
| --- | --- |
| `EOC INIT` | Target, capabilities, available evidence, and missing inputs. |
| `EOC SPEC` | Actors, business rules, assumptions, and numbered acceptance criteria. |
| `EOC DISCOVER` | Source-backed fit and gaps for each criterion. |
| `EOC PLAN` | Selected approach, scope, risks, verification, and rollback. |
| `EOC BUILD` | Verified configuration steps or a complete proposed change. Apply changes when the request explicitly authorizes applying them. |
| `EOC REVIEW` | Findings tied to the actual diff and criteria, including any unreviewed areas. |
| `EOC TEST` | A test matrix and evidence from checks actually performed, with unexecuted checks labeled. |
| `EOC FIX` | Failure analysis, the smallest correction, and relevant regression coverage. |
| `EOC HANDOFF` | A redacted checkpoint with decisions, revisions, changes, evidence, and the next prompt. |
| `EOC DRYRUN` | A separately labeled simulation using an explicitly supplied fictional fixture. |

The response includes the stage status, blockers, and one next prompt. A suggested next prompt does not run another stage. Use `EOC BUILD` with a selected plan ID when the conversation contains several candidate plans. A `TEST` request to execute Odoo tests identifies the authorized disposable target, including service and database.

An example request is `EOC DISCOVER for PO-001. Use the attached manifest and model excerpts. Report fit and missing evidence for AC-01 through AC-03.`

See the [master instructions](../AGENTS.md), [worked prompts](../examples/eoc-prompts.md), and [workflow](../workflows/README.md).

## Phase 6 command catalog

The [canonical registry](registry.yaml) defines 20 commands. Run
`python -m eoc commands list` to see their IDs and actions.
`python -m eoc commands show eoc-develop` shows accepted inputs, evidence,
outputs, role assignments, approvals and side-effect classification. Invoke a
canonical alias with `python -m eoc commands invoke eoc-plan 'Implement purchase approval by amount'`.
Use `commands guide eoc-develop --host chatgpt --format markdown` or
`--host codex` to generate portable instructions. The registry does not install
slash commands into a host. See the [working CLI examples](../docs/workflow-cli.md).
