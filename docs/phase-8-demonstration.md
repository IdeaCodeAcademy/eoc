# Phase 8 incident recall and module design

## Six historical cases

The [candidate inputs](../examples/phase-8-incidents/README.md) cite redacted engineering reports. Each draft is evidence for review. None carries an approval or grants runtime authority. The [recorded replay](../evaluations/phase-8-demonstration.json) observed all six as `CANDIDATE` and excluded them from ordinary retrieval.

A second, disposable store exercised review, approval and activation on separate fixture copies. With one result requested, the expected case ranked first on six of six scoped queries. These queries test the recorded incidents and share vocabulary with the summaries.

| Recorded incident | Similar request | First match |
| --- | --- | --- |
| [Access declaration](../examples/phase-8-incidents/01-access.json) | Design a company-specific addon with access declarations | Legacy access file |
| [Overflow](../examples/phase-8-incidents/02-context.json) | Review stage context overflow and budget | Design and review packet size |
| [Timeout](../examples/phase-8-incidents/03-timeout.json) | Completed child after coordinator timeout | Direct child reconciliation |
| [Docker sandbox](../examples/phase-8-incidents/04-sandbox.json) | Docker sandbox socket access denied | Hosted QA access boundary |
| [Runner](../examples/phase-8-incidents/05-runner.json) | Controlled runner request and test counts | Scoped runtime verification |
| [Concurrency](../examples/phase-8-incidents/06-concurrency.json) | Concurrent asset activation retry | Overlapping transactions |

## Two independent local workflows

A developer requests an Odoo 20.0 Community addon for company-specific data. The concrete criteria require one company per record and limit access to a chosen role within selected companies. The business object, group membership and permitted writes are still open. A read-only company note illustrates the security design without deciding those questions for the developer.

The [replay script](../scripts/demonstrate_phase_8.py) uses two separate idempotency keys for the same request. Both runs use the real `module-development` workflow in manual mode. Discovery and gap analysis completed. The design package selected `odoo-architect` and included the required `odoo-module-architecture` procedure. Both runs stopped at `module-design` in `WAITING_INPUT`. The approval and implementation stages stayed `PLANNED`. A completed gap analysis does not establish that a new addon is needed.

| Observed result | Recall disabled | Recall enabled |
| --- | --- | --- |
| Design context under the same 10,000-unit budget | 7,445 | 7,818 |
| Historical section | 0 units | 373 units |
| Retrieved incident | None | Legacy access declaration |
| Required access convention | Present | Present |
| FAST check with legacy filename and current header | FAIL, blocked | FAIL, blocked |
| FAST check with current filename and current header | PASS | PASS |
| Targeted QG-08 static company restriction | PASS | PASS |
| Learning from the negative control | One review candidate | One review candidate |

The counts estimate the UTF-8 bytes of rendered context divided by four, rounded up. Host policy opted into at most one lesson and 1,000 additional units. The memory excerpt included the prior failure despite source links, the manifest and loader checks, and the reason to reject an active legacy file before approval. The original context already carried the corrected convention. The historical observation adds a specific regression recommendation. Keep a negative test with the correct header under the wrong filename, even when a review already checks the columns. Both runs used this identical control. Neither the gate outcome nor the selected role changed.

## Verification against the target

A new index of the authorized sparse checkout at Community revision `3cd2912ec1fd23193316157c1fa0001226b5cda0` reached `CURRENT` with 11 modules, 2,315 files, 31,546 indexed entities and 34 diagnostics. The index identified `ir.access` in the base addon. Coverage remains partial. Unindexed dependencies, custom addons, Enterprise behavior, the running database and project-specific policy remain unverified.

Direct inspection compared four files to their Git blob IDs at that exact revision. The converter came from a separate copy of the same pin. The [Purchase manifest](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/__manifest__.py#L10-L35) and [access data](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase/security/ir.access.csv#L1-L6) agree with the [loader](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/tools/convert.py#L725-L780), [access model](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L61-L80), [permission selection](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L122-L132) and [company context](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/addons/base/models/ir_access.py#L312-L324).

For this pin, load the group before `security/ir.access.csv`. The header is `id,name,model_id,group_id/id,operation,domain`. Use the technical model name and qualified group XML ID. The read-only example grants `r` to the chosen group and adds a separate groupless `crud` restriction with `[('company_id', 'in', company_ids)]`. Require a company on the model. The typed design check passed against the exact [security profile](../configurations/odoo-security-conventions.json). A changed pin needs renewed verification.

The static controls run outside the waiting workflow on temporary sample files. Each legacy failure yields an unapproved `review_finding` tied to the local quality ledger. No design approval, installation, upgrade or access test occurred. Follow-up runtime coverage would need ordinary members and nonmembers, one and two selected companies, search and direct ORM access, missing-company rejection, denied writes and repeat upgrade.

## Separate native QA observation

One [native QA assessment](../evaluations/phase-8-native-qa.json) ran through an existing authenticated ChatGPT session in a disposable Git project. The coordinator received a bounded excerpt from the memory-enabled package, supplied source observations and a candidate containing the legacy filename despite a current header. It delegated to the rendered `odoo-qa-engineer` role. The sandbox was read-only, with shell and web search disabled. The host warned that it omitted skill descriptions and 203 skills during automatic discovery. The selected custom role completed.

The [host verifier](../eoc/native_validation.py) checked the dedicated workspace, unique direct child, role, completed turn, positive usage and output structure. The workspace Git snapshot was unchanged. The child used 22,025 input and 659 output tokens as reported by Codex. It rejected the mismatched filename, cited the incident and scoped source, required rechecking after pin changes and identified ordinary-user coverage as pending. Its message grants no approval. The retained evidence omits raw logs and replaces session identifiers with digests. Child message transport was encrypted, so exact forwarding of the coordinator input could not be established.

This was a single native review with memory. The two deterministic workflows generated packages without invoking an architect. The observations cannot establish a change in model accuracy.

## Reproduction

The offline suite exercises candidate capture, retrieval, version drift, existing-store refusal and static gates with no external checkout.

```sh
python3 -B -m unittest discover -s tests -p test_phase_8_incidents.py
```

For the full design replay, supply a clean authorized Git checkout at the recorded revision. A sparse checkout must include base and Purchase and enough version metadata for source detection. Use the second option if the converter is present only in another same-pin tree. All project state and simulated decisions remain in temporary directories. The script writes its report to standard output and never starts a hosted model or Docker.

```sh
python3 -B scripts/demonstrate_phase_8.py --source-root "$COMMUNITY" --loader-root "$SAME_PIN_TREE"
```
