# Skill architecture

The library describes Odoo engineering procedures in portable Markdown. The
Python engine selects and loads text offline. The user or receiving host owns
execution and works under its existing authority and project boundaries.

```mermaid
flowchart TD
    Request[Task and explicit target] --> Select[Deterministic selector]
    Registry["Level 1: EOC registry and explicitly enabled local metadata"] --> Select
    Index[Phase 3 authorized source index] --> Select
    Select --> Resolve[Dependency order and compatibility]
    Resolve --> Body["Level 2: Selected SKILL.md procedures"]
    Body --> Context[Budgeted portable context]
    Body --> Resource["Level 3: Requested procedure resources"]
    Resource --> Context
    Rules[Phase 1 rules and mandatory constraints] --> Context
    Knowledge[Phase 2 target-scoped knowledge] --> Context
    Index --> Context
    Context --> ChatGPT[Manual ChatGPT handoff]
    Context --> Codex[Local Codex workflow]
    Body --> Native[Optional Codex repository discovery]
```

The registry contains the operational fields and the minimal description
needed for metadata-only discovery. `SKILL.md` owns the procedure. Validation
checks that the two portable headers match the registered name and description,
and that the recorded digest matches the document. Supporting resources are
separate text files declared by the skill. Rules and knowledge stay in their
own catalogs and are joined by stable ID.

A glob or model name is a relevance hint. A static finding is a pointer to a
declaration at a recorded revision. A confirmed behavior needs scoped evidence
appropriate to the task. In particular, static XML lacks the composed runtime
view and a declared security rule lacks effective permissions. Missing or stale
coverage stays visible in the handoff.

## Host compatibility

EOC targets the portable subset with a matching lowercase directory and a
UTF-8 Markdown document containing `name` and `description` in YAML front
matter. EOC's registry, thresholds, dependency graph, context budget and
capability checks are EOC features. A host reads and activates skills according
to its own supported surfaces. EOC's browser and server behavior do not form
part of this contract. The standards reviewed on 2026-12-14 were the [Agent
Skills specification](https://agentskills.io/specification) and [OpenAI's guide
to building ChatGPT and Codex skills](https://learn.chatgpt.com/docs/build-skills).

Treat a skill and each resource as reviewed third-party text on import. A
package cannot grant tools, privileges, working-directory access, or the right
to run commands. Local extension instructions are labeled and wrapped as data
in generated context. Printed text can still influence a model, so review it
before handing it to a model or exposing it to native host discovery.
