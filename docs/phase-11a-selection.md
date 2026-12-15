# Selecting rules, knowledge, skills and agents for an Odoo target

Use the project's exact series and edition before selecting a technical procedure.
An explicit `--project` selects the authorized project. An initialized project supplies
its configured target. If project evidence contradicts the requested target, inspect
`eoc versions detect --project PATH` and resolve the discrepancy before proceeding.
Outside a configured project, supply both flags for technical work. The historical
selection defaults are provisional.

## Compatibility matrix

The bundled catalog contains 71 rules, 31 knowledge records, 48 skills and 18 agents.
Counts below are **per series**, before task ranking, capability checks, project
extensions and additional policy. They describe eligibility at the recorded source
pins. They do not establish runtime, installation, upgrade or vendor support.

| Series | Edition | Applicable rules | Eligible knowledge | Skills | Agents |
| --- | --- | ---: | --- | --- | --- |
| 20.0 | Community | 71 | 30 verified | 48 applicable | 18 applicable |
| 19.0, 18.0 | Community | 70 | 18 partially verified, 3 unverified | 47 guides | 18 guides |
| 17.0, 16.0 | Community | 70 | 18 partially verified, 3 unverified | 47 guides | 18 guides |
| 20.0 | Enterprise | 71 | 1 unverified | 47 guides | 18 guides |
| 19.0, 18.0, 17.0, 16.0 | Enterprise | 70 | 1 unverified | 47 guides | 18 guides |
| 15.0, 14.0, 13.0, 12.0, 11.0 | Either | 27 shared | 0 | 0 | 0 |
| Unregistered series | Either | 27 shared | 0 | 0 | 0 |

`APPLICABLE` permits consideration. `GUIDE_ONLY` limits use to analysis with
explicit evidence gaps. `EXCLUDED` prevents selection for the target. The
knowledge labels retain the Phase 2 meanings. A verified source claim applies
only to its documented edition and revision. Enterprise-specific coverage
requires authorized evidence. No public pin establishes Enterprise behavior.

To inspect each individual ID from a checkout or installed package, use the
same function as the automated matrix checks.

```python
from eoc.distribution import resource_root
from eoc.target_selection import matrix

table = matrix(resource_root(), "17.0", "community")
print(table["rules"]["EOC-V20-001"])                  # EXCLUDED
print(table["knowledge"]["EOC-KB-SEC-001"])           # PARTIALLY_VERIFIED
print(table["skills"]["odoo-module-scaffolding"])     # EXCLUDED
print(table["agents"]["odoo-frontend-developer"])     # GUIDE_ONLY
```

Pass the observed Community Git revision as `revision=` when available. The
matrix describes the bundled catalog. A project can impose additional constraints.

## How selection works

1. Validate the catalog, source identity, target and requested scope.
2. Keep common engineering requirements. For earlier reviewed series, use
   shared principles and attach only matching [compatibility facts](../versions/facts.json).
   A fact must name the requested series, edition and pinned revision and meet
   the static evidence threshold.
3. Match questions and facts to the existing knowledge IDs before search.
   Rebuild cached terms for changed records and remove incompatible records.
4. Check agent scope, required skills, conditional dependencies, evidence and
   capabilities. Selecting a role cannot authorize a source read or execution.
5. Load selected procedures after checking file fingerprints. The 16–19
   guides remove native examples, inline implementation claims and the native
   reference section. Target facts supply conditional references. Unsupported
   resources remain unavailable. Project extensions keep their declared scopes.
6. Reserve space for mandatory rules, warnings, required procedures and the
   compact historical evidence layer. Pack optional evidence within the budget.
   An overflow reports the required budget and withholds the context.

For example, a 17.0 XML view request selects `odoo-xml-views` and
`odoo-frontend-developer`. Inspect `views.list.17` and `views.modifiers.17`
together. The appropriate root and modifier conventions change at different
series boundaries. See [source differences](phase-11a-differences.md).

```sh
eoc rules select --task backend --version 16.0 --edition community --json
eoc knowledge search "access rights" --version 19.0 --edition community --json
eoc knowledge coverage --version 19.0 --edition community
eoc skills select "Create a model" --version 18.0 --edition community --explain
eoc skills show odoo-xml-views --version 17.0 --edition community
eoc agents select "Create an XML view" --version 17.0 --edition community
eoc context build --task backend --query "Create an asset register" \
  --version 19.0 --edition community --include-source --include-skills \
  --include-memory --budget 8000
```

The asset example reserves exact access, company and list-view observations
for the earlier sampled Community series. The original 20.0 Community packet
retains its existing evidence format. A missing local index remains a gap.
Static references cannot establish the actual database state.

## Authoring rules and scoped policy

Follow [rule precedence](rule-precedence.md) and the existing
[selection contract](rule-selection.md). Use `["*"]` only for principles that
apply across targets. Keep version-specific implementation details in the
evidence catalog. Link each verified observation to its applicable rule IDs.
The `CANONICAL_ONLY` exclusion protects the 20.0 access rule. Review that set
when introducing another native-only rule. Keep titles usable as principles
where earlier targets share the requirement.

The CLI allows scoped decisions for the current invocation. Specify the
exact target, use a known active rule ID and preserve every mandatory rule.

```sh
eoc rules select --task backend --version 16.0 --edition community \
  --organization-require EOC-FE-003 --project-exclude EOC-ODO-001 --json
```

The Python API also accepts inclusive numeric ranges, edition lists and
explicit version exclusions for organization and project decisions.

```python
from eoc.distribution import resource_root
from eoc.rules import load_catalog
from eoc.selection import Criteria, select

policy = {
    "id": "EOC-FE-003", "action": "require",
    "minimum": "16.0", "maximum": "19.0",
    "editions": ["community"], "exclude_versions": ["17.0"],
}
criteria = Criteria("18.0", "community", tasks=("backend",), organization=(policy,))
result = select(load_catalog(resource_root()), criteria)
```

A matching `require` adds a reason. An `exclude` can remove an advisory rule.
Opposed decisions, removal of an explicit or mandatory rule, incompatible IDs
and conflicts with registered exceptions raise an error. A range cannot grant
technical support to a series lacking evidence.

## Authoring knowledge and maintaining freshness

Keep canonical IDs stable and follow the [knowledge authoring guide](knowledge-authoring.md).
For another series, inspect the exact Community source and record the revision,
relative path, line, symbol, verification method and limits. Link the observation
to the existing topic through its `knowledge` list. Maintain the source inventory
and its file hashes. Use `CONCEPTS` for reviewed discovery questions only.
A question has no implementation evidence and cannot satisfy `--verified-only`.
An absent topic remains excluded. Targeted coverage reports identify gaps by topic.

Use `--source-revision odoo-community=REVISION` to compare historical references
against a supplied Git hash. A historical record may retain its recorded verification
label while freshness is `STALE`. An observed project checkout that differs from
the pin suppresses technical examples and returns unverified investigation questions
with the historical pin. A conflicting manual revision is rejected. With no checkout,
`CURRENT` means the source reference agrees with the bundled registry.
Recheck the exact project before relying on a sample.

## Authoring skills and roles

Follow [skill selection](skill-selection.md) and [agent routing](agent-cli.md).
Keep procedures focused on analysis. Put native-only examples under `## Example`
and links under `## References`. Link facts to the relevant skill names and
knowledge IDs. Agent guides derive evidence from those topics. Review inline
claims separately and exclude an entire skill through `NON_PORTABLE` if it cannot
be used safely. An example is `odoo-module-scaffolding`, whose native layout
requires exact target validation. Update file fingerprints after any procedure edit.

When adding a reviewed series, extend `REVIEWED` in
[the target selector](../eoc/target_selection.py) only after updating evidence
and checking every shared procedure. Test positive and negative cases, stale
revisions, capability denial and budget behavior. Run the offline validators
and the fixed selection tests before accepting the change.

```sh
python -m eoc versions validate
python -m eoc rules validate
python -m eoc knowledge validate
python -m eoc skills validate
python -m eoc agents validate
python -m unittest discover -s tests -p 'test_phase_11a_selection.py'
```
