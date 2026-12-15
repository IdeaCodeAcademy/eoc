# Architecture

EOC separates the host that supplies model and tool capabilities from the Odoo workflow that governs stages, evidence, and decisions. The same [command protocol](../commands/README.md) can be followed manually in ChatGPT and Codex. Python is the tooling language and Docker is the target test environment.

Phase 3 adds the [dynamic source engine](source-engine.md) and project-bound
static evidence. Phase 4 adds a [version-aware skill library](skill-architecture.md)
whose deterministic selector and progressive loader feed the same portable
context. Phases 5 through 7 provide role selection, local workflows and
controlled quality checks. Phase 8 adds [project memory](phase-8-architecture.md).
Phase 9 adds a [local MCP server and independent client](phase-9-architecture.md).

```mermaid
flowchart TB
    human["Human operator"]
    subgraph p0["Phase 0 available"]
        hosts["Manual ChatGPT and Codex workflows"]
        workflow["Commands, workflow stages and role contracts"]
        context["Rules and task-selected skill documents"]
        evidence["Source discovery, evidence and handoff formats"]
        validation["Offline Python validator and basic tests"]
        repo["Scaffold, config schema and synthetic examples"]
        hosts --> workflow
        workflow --> context
        workflow --> evidence
        validation --> repo
    end
    subgraph p1["Phase 1 available"]
        catalog["Canonical registry and rule documents"]
        selector["Offline Python rule CLI"]
        selected["Ordered rule IDs, reasons and evidence labels"]
        catalog --> selector --> selected
    end
    subgraph local["Local execution and recall"]
        adapters["Provider-neutral capability adapters"]
        engine["Workflow executor and agent coordination"]
        memory["Project-isolated memory store"]
        boundary["Operation scope and authorization checks"]
        tools["Scoped hooks and authorized local test tools"]
        memory --> context
        adapters --> engine
        engine --> memory
        engine --> boundary
        boundary --> tools
    end
    human --> hosts
    context --> selector
    human -. "explicit authorization for production operations" .-> boundary
    workflow -. "specifies" .-> engine
    evidence -. "Phase 3" .-> static_source["Authorized source detection, parsers and index"]
    static_source --> context
```

## Rule catalog boundary

Each rule carries applicability, authority, and evidence metadata beside its
human-readable guidance. The repository-owned registry defines the inventory,
profiles, and scoped exceptions. The CLI checks metadata, paths, references,
and declared conflicts, then selects references using the task and target.
See [rule selection](rule-selection.md) and [precedence](rule-precedence.md).
Source registration is separate from verifying an external claim or executing
an Odoo test. Hosts can load rule text and knowledge manually using the
[Phase 2 evidence engine](knowledge-architecture.md). Its SQLite index is
local and derived from the catalog. The context builder produces a portable
packet and preserves mandatory rules or reports explicit overflow.

## Provider boundary

An adapter reports only the host capabilities available to the current task. Shared contracts speak in terms of a task, authorized scope, evidence, artifact, and result. Future adapters can translate model or tool requests into those concepts without changing Odoo business logic. In manual mode, the human selects the host and provides the authorized files or working directory. A capability unavailable on that host is recorded as unavailable, with the minimum evidence request for the next step.

Keep decisions deterministic where an ordinary validator can settle them. A future tool result needs a status, summary, artifact references, and a next action when appropriate. Record the observed error and retry condition before attempting recovery. Tool names and schemas should express the requested operation and target explicitly.

## Evidence and extension ordering

Establish the Odoo series and edition, actual source revisions, and effective addons before relying on a field, method, XML ID, or command. Review standard behavior and settings before evaluating installed extensions, authorized OCA candidates, or custom work. Bind each finding to a ticket criterion and the evidence revision, and recheck findings affected by source or environment changes. Follow the [source discovery procedure](source-discovery.md).

## Context and project boundaries

Start with the governing instructions and current ticket. Load only the stage contract and relevant skill documents. Search by symbol or module, retrieve the smallest useful excerpt, and reference its location and revision. Keep a compact record of criteria, supporting evidence, decisions, and test results. Carry it between stages through a redacted handoff. The [skill](../skills/README.md) and [memory](../memory/README.md) contracts define selection and project boundaries.

The planned runtime separates task scheduling, execution, and artifact verification so that roles can later move across providers or workers. A worker receives only the task scope, authorized source references, and relevant evidence. Shared state and independent verification remain project-scoped.

## Operational control

Repository structure tests run locally. An Odoo test run requires an identified disposable Docker service and database and an authorized command. Future production operations require an explicit human decision tied to the environment, action, scope, and revision. A successful plan, model decision, hook, or test run grants no production authorization.

Phase 0 supplies structural checks. Phase 3 provides a read-only local source
index and context export. Local workflows, hooks, controlled tests and
scoped MCP reads now have separate evidence. Hosted operation and concurrent
worker orchestration still need separate review. See the [roadmap](../ROADMAP.md).
