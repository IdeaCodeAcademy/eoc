# Hooks

Phase 7 ships a [declarative registry](registry.yaml) with 15 validation
hooks for 25 EOC events and all 12 quality gates. A hook observes an EOC
event, calls one registered validator, and records the result in the
selected project's history. Its result supplies no authority to edit files,
execute a runtime request, or publish a change.

| Check family | Definitions |
| --- | --- |
| Environment | [Source and target](environment/source-version.yaml), [installation and upgrade](environment/install-upgrade.yaml) |
| Discovery | [Existing-feature discovery](source/existing-feature.yaml) |
| Backend | [Python](python/python-quality.yaml), [ORM](orm/model-review.yaml), [manifest](manifest/manifest-dependencies.yaml), [performance](performance/performance-review.yaml) |
| Data and frontend | [XML and CSV](xml/xml-and-csv.yaml), [frontend](frontend/frontend-review.yaml) |
| Security | [Access control](security/access-control.yaml), [multi-company](security/multi-company.yaml) |
| Testing | [Runtime test observations](testing/runtime-tests.yaml) |
| Git | [Merge and commit review](git/git-review.yaml) |
| Completion | [Completion observations](completion/observe-completion.yaml), [release readiness](completion/release-readiness.yaml) |

The [event and authoring guide](../docs/phase-7-hooks.md) documents scope,
policy extensions, cache invalidation, timeout behavior, and checkpoint
enforcement.
