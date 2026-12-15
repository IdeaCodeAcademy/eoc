# Skill CLI reference

Run these commands from the EOC checkout with Python 3.11 or newer.

```sh
python -m eoc skills list
python -m eoc skills validate
python -m eoc skills search 'computed field'
python -m eoc skills show odoo-computed-fields
python -m eoc skills select 'Add a computed field to purchase.order' --task backend --explain
python -m eoc skills select 'Fix an inherited form view' --task frontend --format json
python -m eoc skills select 'Analyze purchase approval by amount' --task discovery --explain
python -m eoc skills dependencies odoo-computed-fields
python -m eoc skills graph odoo-model-inheritance --format mermaid
python -m eoc skills coverage
python -m eoc skills export --format json
```

`list`, `search`, `coverage`, `export` and `select` are metadata operations.
`show` opens one procedure and any explicit registered resources. `validate`
checks the catalog on disk, including procedures and resources. Dependency
and graph commands explain structure without reading skill bodies.

`--version` defaults to `20.0` and `--edition` to `community` for selection.
Use `--task`, `--module`, `--model`, `--file`, `--changed-file` and `--error`
to supply ranking signals. Use `--capability` to report an available capability.
A claimed capability does not establish permission to use it. `--limit` bounds
candidate output, and `--explain` includes selection reasons in text output.

A budget and profile apply to context rendering, where the complete packet can
be measured. The following command uses the discovery configuration you have
explicitly authorized in the target project.

```sh
python -m eoc context build --task backend \
  --query 'Add a computed field to purchase.order' --version 20.0 --edition community \
  --include-source --project "$PROJECT" --config eoc.local.yaml \
  --include-skills --profile balanced --budget 8000
```

Use `--format json` for stable machine-readable EOC output. The transmitted
JSON and Markdown sizes differ. See the [budget guide](context-builder.md) and
[extension guide](skill-extensions.md) for the opt-in flags.
