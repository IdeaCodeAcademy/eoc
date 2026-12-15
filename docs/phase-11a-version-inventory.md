# Phase 11A baseline version dependency inventory

This inventory uses **Phase 10, EOC 0.1.0**. All line numbers address that
713-file source distribution before the Phase 11A edits. The branch name,
an EOC package version, a project target and a running server version each
answer a different question.

The literal `20.0` occurs 1,163 times in 323 files. Including release tuples,
the pinned revision, the version rule ID, the unified access model and the
runner pin constant yields 2,702 matches across 375 files. Many hits are
citations or historical measurements. One dependency often accounts for
many hits. The tables separate behavior from those repetitions.

## Defaults, constraints and diagnostics

These are all 20 Phase 10 Python modules with literal `20.0` plus the
associated pin, parser and search dependencies. Locations under `eoc/`
are relative to that directory.

| Phase 10 location | Dependency | Phase 11A disposition |
| --- | --- | --- |
| `eoc.yaml:10`, `configurations/eoc.schema.json:25` | The original scaffold target and schema constant are 20.0. | Preserve the historical scaffold contract. Use the version registry for available profiles and project configuration for the requested series. |
| `doctor.py:30`, `scripts/build_release.py:70` | Product and release identities report one `odoo_target`. | Preserve that field for old consumers. `odoo_profiles` enumerates available series, including detection-only entries. Read capability status separately. |
| `project_setup.py:164,239` | The organization default validator supplies 20.0 for an absent option. Setup considers CLI, saved settings, project and organization defaults, then a detected Community series or 20.0. | Treat a setup suggestion as provisional. Preview the plan and resolve conflicting roots before choosing a project target. An Enterprise root is only a source hint. |
| `platform_setup.py:141` | Hook configuration has a 20.0 Community fallback. | Keep the fallback for older policies. Explicitly configure version and edition for each installed project. |
| `source_project.py:433–446,461–469` | Legacy source loading uses 20.0 if neither a declared target nor a unique source series is available. The report also records discrepancies. | Use `versions detect` for evidence resolution. A provisional target amid missing evidence or a conflict cannot establish source identity. |
| `source_index.py:425–434` | Missing manifest `installable` defaults to true only for 20.0. | Keep this narrow default. Other series can return unknown. Installation state still requires independent evidence. The original 20.0 Community index location is retained for compatibility. |
| `skill_cli.py:45`, `agent_cli.py:59`, `context.py:632` | Selection, dependencies, planning and context parsing default to 20.0. | Keep backward-compatible defaults. Supply the resolved version and edition for a targeted selection. Never promote an omitted argument to detection evidence. |
| `knowledge_cli.py:21` | The help text gives 20.0 as an example. | Documentation only. Set the series when searching for applicable technical guidance. |
| `workflow_catalog.py:338`, `workflow_engine.py:70`, `workflow_adapters.py:152` | Planning, task normalization and the adapter default to 20.0. | Carry explicit target and edition through the task, handoff and checks. Review saved tasks with missing fields before reusing them. |
| `quality_scope.py:217` | A scope without requested or configured version falls back to 20.0. | Request the resolved target explicitly. Require matching source evidence to make a pin-specific claim. |
| `mcp_contract.py:45`, `mcp_policy.py:91` | Host construction and policy parsing have a 20.0 default. | Preserve legacy fallback. Respect project selection and permitted source evidence. MCP request parameters can scope analysis but cannot prove the running series. |
| `mcp_client.py:55–68`, `mcp_connectors.py:15` | Rehearsal connectors bind the sample Purchase path to branch 20.0 and the fixed SHA. | Keep the fixture isolated. Its output cannot establish another project's branch or runtime. |
| `runner_contract.py:15,85–86`, `local_runner.py:17,189,198,280`, `runner_runtime.py:1,16,19–30,96,100,160,362` | The local Docker runner fixes Community 20.0, source SHA, tree digest, image digests, addon snapshot and QA oracle hashes. | Retain all restrictions. Static analysis adds no authorization to execute this runner for another series. Select Python and PostgreSQL for each Odoo runtime independently of the EOC interpreter. |

## Security and source-sensitive behavior

| Phase 10 location | Dependency and treatment |
| --- | --- |
| `configurations/odoo-security-conventions.json:5–22,26–40` | Phase 10 already had distinct 20.0 and 19.0 Community samples. Preserve both revisions. The expanded catalog has separately inspected 16.0, 17.0 and 18.0 samples. See [the differences report](phase-11a-differences.md). |
| `quality_operations.py:81–94` | The warning about an unverified `self._lock_for_update` call depends on the 20.0 profile. Keep it narrow. An unresolved extension method is a review item. |
| `quality_operations.py:383,411,470–485` | ACL checking recognized both access models. The company restriction path assumed a 20.0 `ir.access.csv` operation/domain row and otherwise looked for rule domains. Select the profile and inspect the corresponding declarations. Runtime isolation needs separate tests. |
| `source_parsers.py:26`, `source_xml.py:296–297,415` | The static parsers recognize `ir.access`, `ir.model.access`, groups and rules across files. Keep both formats readable so a wrong-target file remains visible to validation. |
| `memory_search.py:42` | Search aliases associate the two access filenames. Preserve discoverability while filtering applicable lessons by project, version, edition and evidence. The alias grants no compatibility. |
| `configurations/quality-registry.yaml:4,10`, `hooks/environment/source-version.yaml:28`, `hooks/security/access-control.yaml:33` | QG-01, QG-07 and their hooks reference `EOC-V20-001`. Resolve rule applicability for the target. Catalog references alone cannot authorize the 20.0 file layout. |

## Catalogs, instructions and shipped examples

| Phase 10 location | Scope and treatment |
| --- | --- |
| `AGENTS.md:25`, `README.md:3,29`, `rules/README.md:9`, `adapters/chatgpt/instructions.txt:3` | The original instructions describe 20.0 as the primary or provisional target. Establish the actual project separately. Adapter examples in `adapters/chatgpt/README.md:55` and `adapters/codex/README.md:20,67` illustrate one request. |
| `rules/**/*.md:8–10`, `rules/registry.yaml:142`, `distribution.json:279` | 44 of 71 rules specify exactly 20.0. The other 27 use a wildcard. Preserve mandatory principles, scope technical references to the selected target and keep `rules/versions/20.0/access-declarations.md:3–10` specific to 20.0. |
| `rules/database/concurrency.md:26`, `rules/integration/webhooks.md:26`, `rules/security/input-validation.md:23`, `rules/testing/regression-testing.md:23`, `rules/testing/test-data.md:23`, `rules/migration/backward-compatibility.md:23` | These six wildcard rules cite 20.0. A general requirement can travel between versions. Its specific example needs matching evidence. |
| `knowledge/registry.yaml:6–7,437–448`, `knowledge/**/*.md:7–9` | All 31 documents target 20.0. Thirty have Community scope. `knowledge/editions/enterprise/source-access.md:8` addresses Enterprise source access. `knowledge/security/access-rights/access-domains.md:30,161` references the version rule. Keep technical bodies bound to their source. Use separately verified facts or discovery questions elsewhere. |
| `skills/registry.yaml:10` and each subsequent `versions` field, `:1798,1831,3625` | All 48 skills declare 20.0. Twenty-three Markdown files under skills include the Community pin. The registry also has a filename trigger and version-rule links. Use target-specific guidance for reviewed procedures. Recheck local extensions independently. |
| `skills/odoo-access-rights/SKILL.md:14–15,31`, `skills/odoo-module-architecture/SKILL.md:17,32–33`, `skills/odoo-module-scaffolding/SKILL.md:16,32,37`, `skills/odoo-version-migration/SKILL.md:24,39` | These four procedures explicitly name 20.0 security conventions or the access rule. Keep scaffolding restricted and avoid transferring 20.0 instructions to other targets. |
| `agents/*/agent.yaml:9`, `agents/odoo-migration-engineer/agent.yaml:70`, `agents/odoo-migration-engineer/AGENT.md:33` | All 18 canonical roles specify 20.0. The migration role also names the version rule. Reuse reviewed responsibilities with compatible skills and references. Do not infer migration execution rights. |
| `templates/memory-lesson.yaml:7`, `templates/memory-decision.yaml:14`, `templates/learning-observation.json:8` | Each template illustrates a 20.0 record. Supply the actual version scope and revision before accepting a lesson. |
| `examples/phase-10-organization/organization.yaml:6–7`, `examples/skill-extension/*/registry.yaml:10`, `examples/skill-extension/agent-*/*/agent.yaml:9` | The sample organization restricts both allowed and default versions. Local extensions have their own scopes. Keep intentional policy and extension restrictions. |
| `examples/discovery-project.yaml:4`, `examples/source-purchase-requirement.yaml:6,18,25`, `examples/phase-5-task.yaml:4`, `examples/phase-6-synthetic-task.yaml:4`, `examples/phase-9-connectors/mcp.example.json:33–34,50–51` | Explicit discovery, task and connector examples. Replace project-specific values together when adapting a sample. |
| `examples/phase-6-1-asset-register/compose.yaml:18`, `task.json:5,7`, `eoc_demo_asset_register/__manifest__.py:5` under the same example | The reference fixture fixes the image tag, source revision and addon version. Preserve its historical acceptance boundary. The cross-version demonstration requires separate fixtures. |
| `examples/phase-6-1-native-qa/` files `verify_source.py:11`, `runtime.py:52,131`, `oracle.py:205,295`, `concurrency.py:179`, `browser/browser_runtime.py:89` | The original QA fixtures depend on the pin and the unified model. Their observations do not extend to other series or revisions. |
| `examples/phase-8-incidents/01-access.json:5–19` and sibling incidents | The 20.0 incident records its revision, names and applicability. Retain the original evidence and exclude its implementation recommendation from incompatible projects. |

## Historical workloads

The following files under `scripts/` supply 20.0 inputs or compare
expectations tied to that pin. Preserve those inputs for reproducibility.
Use dedicated multi-version scenarios to measure additional coverage.

| Purpose | Phase 10 file and line references |
| --- | --- |
| Benchmark | `benchmark_agents.py:24,168`, `benchmark_skills.py:52,55`, `benchmark_workflows.py:175,182,228,236`, `benchmark_phase_7.py:22,40,66,121`, `benchmark_phase_8.py:26,36`, `benchmark_phase_9.py:42` |
| Context measurements | `measure_memory_context.py:51,78`, `measure_workflow_context.py:199,205` |
| Evaluation | `evaluate_agents.py:44,54,71,119`, `evaluate_skills.py:19,28,63,103`, `evaluate_workflows.py:25,42`, `evaluate_phase_6_1_rework.py:189,372`, `evaluate_phase_7.py:31`, `evaluate_phase_10.py:65` |
| Demonstration | `demonstrate_memory_lifecycle.py:40`, `demonstrate_phase_8.py:39–40,135–136,168,185`, `demonstrate_phase_9.py:42–43,61,78,244`, `demonstrate_phase_10.py:42`, `demonstrate_phase_10_projects.py:14` |
| Rehearsal | `phase_9_fixture_server.py:10,32,35,41,55`, `check_codex_mcp.py:43` |

The wider search also covers 35 test files, 56 evaluation files, 55 files
under docs and 38 under examples, including the examples above. Preserve
historical results with their original scope. Regression anchors include
`tests/test_source_project.py:28–77`, `tests/test_security_design_revision.py:21–73`,
`tests/test_phase_7_quality.py:18–224`, `tests/test_phase_8_incidents.py:35`
and `tests/test_phase_10_projects.py:139,191`.

## Reproduce the line inventory

Run this read-only scan from an extracted Phase 10 repository ZIP. It
prints every matching file and line, including repeated source URLs and
historical fixtures. The totals count non-overlapping occurrences within
each file. `__pycache__` is excluded. The expression deliberately includes
symbolic pin references and the unified ACL name. An unrelated count such
as a 20-item page size is outside this inventory.

```sh
python3 -B - <<'PY'
from pathlib import Path
import re

paths = sorted(p for p in Path(".").rglob("*")
               if p.is_file() and "__pycache__" not in p.parts)
for pattern in (r"20\.0", r"20\.0|20, 0|3cd2912|EOC-V20|ir\.access|PINNED_COMMUNITY_REVISION"):
    count = files = 0
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        hits = [(i, len(re.findall(pattern, line))) for i, line in enumerate(lines, 1)]
        found = [str(i) for i, n in hits if n]
        if found:
            print(path, ",".join(found))
            files += 1
            count += sum(n for _, n in hits)
    print(len(paths), files, count)
PY
```

The line scan measures textual dependencies. The scope decisions above
come from reviewing their call sites and catalog metadata. Neither source
inspection nor an occurrence count verifies an Odoo installation.
