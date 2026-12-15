# Select rules offline

Run from the checkout using Python 3.11 or later. The selector reads repository files and needs no network, Odoo server, or model credentials. Use the verified series and edition when known.

```sh
python -m eoc rules list
python -m eoc rules search orm
python -m eoc rules validate
python -m eoc rules summary
python -m eoc rules export --format json
```

## Practical selections

```sh
# Backend change with security and testing implications
python -m eoc rules select --task backend --version 20.0 --edition community --path addons/sample/models/order.py

# Frontend template change
python -m eoc rules select --task frontend --version 20.0 --edition enterprise --extension .xml

# Query review
python -m eoc rules select --task performance --version 20.0 --category database

# Upgrade and concurrent change
python -m eoc rules select --task migration --version 20.0

# Review a specific rule along with required global controls
python -m eoc rules select --id EOC-V20-001 --version 20.0 --edition community
```

Available dimensions are task, series, edition, file extension, file path, category, severity, and explicit ID. Task names resolve through [the registry](../rules/registry.yaml). The selection output contains stable IDs, repository-relative paths, and reasons. Check any conflict resolution and evidence labels before loading rule text. Filesystem affinities are hints for relevance. Actual applicability still depends on the rule and inspected project.

Task profiles and file affinities add relevant rules. Explicit IDs bypass those
relevance hints. Series, edition, category, and severity filters narrow the
regular result. A scoped exception can replace a waived rule only when both
target series and edition identify the approved scope. An incomplete target
keeps the affected rules visible and reports the candidate exception.

Use target filters to exclude mismatched series and editions. A future series with no verified library rules can still use generic guidance, with concrete APIs left unverified. Applicable active global mandatory controls remain present under narrower task, file, severity, category, or ID filters.

Use `--format json` with `list`, `search`, `select`, or `summary`
to consume the output in tooling. `export` includes rule bodies for a
portable offline artifact. Keep large exports out of ordinary model context.

Without the CLI, read the registry and [rule precedence guide](rule-precedence.md), collect the applicable active global mandatory entries, and open only the matching rules. Record the selection method and unknown target information in the handoff.
