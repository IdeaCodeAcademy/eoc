# Phase acceptance criteria

## Phase 0 criteria

| ID | Acceptance criterion | Evidence |
| --- | --- | --- |
| P0-01 | The requested directory and top-level file layout exists. Each documented directory explains its purpose, current scope, and how to use its contents. | Repository inventory and structural validator |
| P0-02 | Master instructions and architecture define a source-first, model-independent workflow for Odoo 20.0 Community and Enterprise, with progressive context loading, project isolation, and human-controlled production operations. | Review [master instructions](../AGENTS.md) and [architecture](architecture.md) |
| P0-03 | Agent, skill, rule, hook, workflow, memory, and source discovery specs define their inputs, outputs, scope, and current availability. | Review [repository guide](../README.md) and linked specs |
| P0-04 | Configuration has a schema and a valid example for local use without provider credentials. | Inspect [configuration](../configurations/README.md) and validate the repository |
| P0-05 | Manual ChatGPT and Codex instructions, reusable templates, and fictional examples support the same workflow stage contracts. | Inspect [adapters](../adapters/README.md), [templates](../templates/README.md), and [examples](../examples/README.md) |
| P0-06 | The offline Python validator accepts the scaffold and tests demonstrate that invalid inputs or incomplete structure are rejected. | Run validator and automated tests |
| P0-07 | The roadmap distinguishes later phases. The release contains EOC materials and synthetic examples. Existing license and completed local work are preserved. | Review [roadmap](../ROADMAP.md), [license](../LICENSE), and the delivery inventory |
| P0-08 | The release archive, when supplied, opens successfully and an extracted copy passes the same offline checks. | Archive inventory, integrity check, and clean extraction validation |

## Running the checks

Run these checks from the checkout root with Python 3.11 or newer.

```sh
python3 --version
python3 scripts/validate_repository.py
python3 -m unittest discover -s tests -v
git diff --check
```

Record the environment, exact command, exit status or observed evidence, and outcome for each claim. Use `PASS` for satisfied checks, `FAIL` for observed deviations, `BLOCKED` when prerequisites prevent a check, and `NOT RUN` for unexecuted checks. Repository checks exercise EOC files and fixtures. Odoo Community and Enterprise install, upgrade, and runtime tests are separate, and require their own evidence.

## Phase 0 verification record

| Criteria | Result | Observed evidence |
| --- | --- | --- |
| P0-01 | PASS | Checked the 40-file distribution inventory and the documentation in all 19 component directories. |
| P0-02 to P0-03 | PASS | Reviewed master instructions, architecture, component contracts, and the source discovery and memory boundaries. |
| P0-04 to P0-05 | PASS | Validator accepted schema and config; reviewed shared stages across both manual host guides, templates, and synthetic examples. |
| P0-06 | PASS | Validator and all 10 tests exited successfully on CPython 3.11.15, 3.12.13, 3.13.16, and 3.14.8 on macOS arm64. |
| P0-07 | PASS | Verified roadmap, compared original license and both legacy local notes by SHA-256, and checked the distribution inventory. The two original local notes were preserved outside the archive. |
| P0-08 | PASS | Verified ZIP integrity and byte-for-byte inventory, then ran the validator and all 10 tests successfully from a clean extraction without Git metadata. |

- Repository whitespace check (`git diff --check`) exited successfully.
- Odoo Community and Enterprise runtime, Docker execution, and hosted model
  evaluations were **NOT RUN**. These checks do not certify the target Odoo
  environment.

The [roadmap](../ROADMAP.md) defines exit conditions for subsequent phases. Phase 0 closure does not begin subsequent work.
