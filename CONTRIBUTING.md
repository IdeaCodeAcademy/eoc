# Contributing to Everything Odoo Code

Use English for repository documentation, identifiers, test fixtures, and commit messages. Before editing, read the [master instructions](AGENTS.md), review the available project files, and check the [phase acceptance criteria](docs/phase-acceptance.md). Keep changes scoped to the requested phase and preserve unrelated work.

## Local contributor installation

From a reviewed checkout, use Python 3.11+ with venv and ensurepip.

```sh
python3 -m venv .venv-eoc
.venv-eoc/bin/python -m pip install --no-index --no-deps --no-build-isolation -e .
.venv-eoc/bin/eoc doctor --offline
python3 -B scripts/evaluate_phase_10.py
```

Update [distribution.json](distribution.json) when changing the set of public modules or runtime assets.
Follow the [build and verification checklist](docs/phase-10-distribution.md) before circulating any local artifact.

## Propose a change

1. Explain the problem, the intended result, and how a reviewer can verify it. Link a ticket or issue when one exists.
2. For claims about Odoo behavior, identify the edition and source revision, then cite the relevant files, symbols, or observed runtime results. Apply the [source discovery specification](docs/source-discovery.md) and check standard functionality before proposing a new extension.
3. Keep shared behavior in provider-neutral contracts. Put host-specific setup in [adapters](adapters/README.md). Update the specification, schema, fixtures, or tests affected by the change.
4. Use fictional or redacted examples. Keep proprietary source, credentials, customer data, and project memory out of patches, logs, recordings, and archives.

## Validate changes

Run these checks from the checkout root with Python 3.11 or newer.

```sh
python3 scripts/validate_repository.py
python3 -m eoc rules validate
python3 -m eoc knowledge validate
python3 -m unittest discover -s tests -v
git diff --check
```

Record the Python version, commands, outcomes, and any checks left `NOT RUN`. For a regression in the validator or configuration, add a targeted test that fails before the fix. Odoo installation, upgrade, and functional checks require a separately identified disposable system and are distinct from these repository checks.

For rule entries, follow the [authoring guide](docs/rule-authoring.md).
For knowledge entries, follow the [knowledge authoring guide](docs/knowledge-authoring.md).
