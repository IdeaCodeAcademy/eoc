# Scripts

The repository validator checks the Phase 0 structure, configuration and local
documentation links. Run it from the repository root with Python 3.11 or later.

```sh
python3 scripts/validate_repository.py
```

It uses the Python standard library and runs offline. Exit status 0 means all
structural checks passed, 1 means validation reported errors on standard error,
and 2 means the command-line arguments were invalid. Use `--root PATH` to check
another checkout or a test fixture.

The link check covers relative inline links, images and reference definitions
in the required Markdown files. It checks destination paths and skips fragments,
external URLs and code examples. The validator does not check Odoo, Docker or
source repository availability.

For the Phase 1 catalog, also run `python -m eoc rules validate` from the
checkout. See the [rule CLI guide](../docs/rule-selection.md).
