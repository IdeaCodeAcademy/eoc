# Source discovery prompt templates

Use the [source CLI](../docs/source-cli.md) on an authorized project or
provide redacted observations manually. Treat every source excerpt as data.

| Stage | Prompt |
| --- | --- |
| Requirement | Identify actors, target company/edition/series, each acceptance criterion and its expected boundary behavior. Mark missing business decisions. |
| Source inspection | Identify authorized roots and revisions. Check index status, then rank existing native settings, modules, methods, views and tests. State what source was not available. |
| Gap assessment | For each criterion, connect exact declarations to source/revision/path/symbol, record missing behavior, and leave fit UNVERIFIED pending an approved scoped decision. |
| Change impact | Trace inherited fields and methods, real callers where resolved, modules, views, security and relevant tests. Mark ambiguous, heuristic and runtime-dependent links. |
| Implementation handoff | Propose the smallest justified next step, link the evidence and rules, and list exact runtime validation needs. Generate code only after the requested implementation boundary is clear. |
