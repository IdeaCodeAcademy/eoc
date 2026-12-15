# Odoo skill library

There are 48 canonical procedures in `odoo-*/SKILL.md`. Each record in
[registry.yaml](registry.yaml) connects one skill name to its procedure and
reviewed metadata. The registry is JSON-compatible YAML so Python's standard
library reads it deterministically. `SKILL.md` uses portable YAML front matter.

| Metadata | Purpose |
| --- | --- |
| `id`, `name`, `description`, `category`, `revision`, `fingerprint` | Stable identity, authoring revision and integrity check |
| `versions`, `editions`, `capabilities`, `side_effect` | Applicability, execution prerequisites and side-effect classification |
| `triggers`, `negative_triggers`, `aliases`, `tasks`, `extensions`, `models`, `modules` | Deterministic relevance hints, including Myanmar aliases |
| `depends_on`, `optional_dependencies`, `conditional_dependencies`, `related`, `incompatible` | Required order, recommendations and conflicts |
| `rules`, `knowledge`, `evidence`, `inputs`, `outputs`, `verification` | Engineering constraints, evidence and expected deliverables |
| `resources` | Registered relative files for deliberate Level 3 reads |

`skills list` and `skills search` read Level 1 metadata. `skills select` ranks
applicable candidates and reports why. `skills show` and skill-aware context
load Level 2 procedures. Supporting resources require a deliberate request.
`skills validate` performs a full offline check. Selection is procedural
planning and carries no runtime result.

Start with the [skill CLI](../docs/skill-cli.md), [architecture](../docs/skill-architecture.md),
[authoring guide](../docs/skill-authoring.md), and [extension guide](../docs/skill-extensions.md).
The [command protocol](../commands/README.md) still defines stage authorization.
