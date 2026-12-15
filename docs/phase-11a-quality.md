# Static compatibility checks for addons

Use the requested series to compare an addon with the reviewed Community sample.
Inspect detection and resolve source conflicts before relying on a comparison.
A project checkout, the [sampled revision](../versions/sources.json) and an
installed module answer different questions.

```sh
eoc versions detect --project ./project
eoc compatibility check --project ./project --module example_asset --version 19.0
eoc compatibility explain security.access.19
eoc quality check --project ./project --module example_asset --version 19.0 --profile FAST --no-store
```

The compatibility command evaluates visible declarations with the static Phase 7
operations. It never runs the addon, executes an external linter, writes a quality
report, refreshes indexes or starts an Odoo runner. A missing or ambiguous module
produces a missing-evidence result. Omitting the module includes all visible
addons, subject to the existing quality file, byte and dependency limits.

## Reading the result

The first applicable row in this table determines the summary. Reports include
at most 100 findings in priority order. Check the total and truncation flag.
A conflicting detection result stops comparison before these verdicts.

| Verdict | Interpretation |
| --- | --- |
| `CONFIRMED_INCOMPATIBILITY` | The declaration violates a checked constraint such as the selected access schema or a view root. |
| `POTENTIAL_INCOMPATIBILITY` | A difference needs review. An override, a local extension, a custom action or a conditional rule can affect the result. |
| `MISSING_EVIDENCE` | A source, method, field dependency or exact revision could not be resolved. |
| `UNSUPPORTED_VALIDATION` | The series has no implementation coverage, or the requested check falls outside the static analyzer. |
| `VERIFIED_COMPATIBILITY` | The examined declarations satisfied the named static checks. This result carries no install, upgrade, permission or runtime guarantee. |

The source revision is a clean observed Community checkout when available.
The requested revision and the evidence revision remain separate. Supplying
an unreviewed revision cannot select facts from another commit. Without a
checkout the comparison can use a requested series and the corresponding
bundled sample. A dirty or conflicting core prevents that comparison. Enterprise
implementation coverage remains unverified.

## Checked declarations

| Gate | Scope and limits |
| --- | --- |
| QG-01 | Check target, source revision and index freshness before using local source conclusions. |
| QG-03 | Parse and compile Python with the host interpreter. A successful compile covers syntax on that interpreter only. |
| QG-04 | Compare local fields and compute dependencies, model inheritance and selected ORM calls. Check argument names and positional bounds against sampled signatures. Local overrides, decorators, aliases, dynamic APIs and defaults require source review. |
| QG-05 | Check XML, list elements, legacy modifiers, action modes and recognized JavaScript patch calls. Skip QWeb bodies when checking backend view conventions. Resolve inherited locators and run frontend tests separately. |
| QG-06 | Inspect the manifest dictionary, target prefix, data files, group loading order, assets and available dependencies. Missing dependency evidence remains visible. |
| QG-07 | Validate exact access dialect, group references, operation encoding, model references and loaded declarations. Review changed group and user field names. |
| QG-08 | Recognize a simple active-company restriction over all operations. Group-limited and partial rules need separate review. A restriction alone supplies no grant on the sampled unified model. |
| QG-10 | Compare selected test imports with declarations in the sampled test file. Runtime results still require a scoped runner. |

The dedicated compatibility report includes unknown model references and calls
without inferring absence from the reviewed subset. Test absence is handled by
the quality profile. Phase 7 severity and required checks remain separate from
the static compatibility verdict. Cache identity includes project, source roots,
target, edition, revision, branch, dirty state, input hashes, parser version,
selected checks, implementation and evidence resources. A prior project or
series cannot supply the current result.

### Access incident regression

The [reviewed source differences](phase-11a-differences.md) link each pin to
its Purchase security example. The [security profiles](../configurations/odoo-security-conventions.json)
must match the corresponding [facts](../versions/facts.json) before QG-07
uses an access dialect.

| Target | Purchase access file and representation | Company restriction | List and modifier convention |
| --- | --- | --- | --- |
| 16.0 | `ir.model.access.csv`, model and group external IDs, four flags | Separate `ir.rule` | `tree`, legacy `attrs` |
| 17.0 | `ir.model.access.csv`, external IDs and flags | Separate `ir.rule` | `tree`, direct expressions |
| 18.0 | `ir.model.access.csv`, external IDs and flags | Separate `ir.rule` | `list`, direct expressions |
| 19.0 | `ir.model.access.csv`, external IDs and flags | Separate `ir.rule` | `list`, direct expressions |
| 20.0 | `ir.access.csv`, technical model, group external ID, ordered CRUD operation and domain | Ungrouped CRUD restriction | `list`, direct expressions |

The examples check a single company-owned model. Alternate valid data layouts
can require manual review. Resolve all external IDs, effective memberships,
per-operation access, allowed companies and actual model behavior in a
separately authorized environment.

### Phase 10 warning investigation

The [distribution fixture](../scripts/demonstrate_phase_10.py) declares a
synthetic Purchase addon that depends on `base`. It supplies no local base
manifest or exact Community source revision. The `manifest-dependency` warning
therefore reports a real evidence gap. The same fixture defines a new regular
model with no access declarations, producing `access-model`. Both warnings
remain covered by [regression tests](../tests/test_phase_11a_quality.py).
The independent asset fixtures supply the missing declarations and retain the
same quality policies.

## Reproduce the five-project demonstration

```sh
python3 -B scripts/demonstrate_phase_11a.py --check
python3 -B -m unittest discover -s tests -p 'test_phase_11a_quality.py'
python3 -B -m unittest discover -s tests -p 'test_phase_11a_isolation.py'
```

The [demonstration](../scripts/demonstrate_phase_11a.py) runs the public CLI
in five temporary projects and checks the [recorded results](../evaluations/phase-11a-projects.json).
Use an installed interpreter with `-I -B` and the absolute script path to
repeat it against packaged resources. Without `--check` the script prints a
new report to standard output.

Each project has synthetic release metadata, a base manifest and an original
asset-register fixture. Detection reports the declared Community layout.
The comparison takes the exact upstream sample from the evidence catalog.
The fixture exercises grants, active-company restrictions, view elements
and server-side draft, active and retired transitions. Static checks inspect
the method declarations. No transition or permission evaluation runs inside
Odoo. The initial automatic routing and the explicitly requested security
review both stay in guidance mode.

For each version the receipt records the actual source matches, selected
rules and knowledge, context units and source references, checked declaration
count and recommendations. The 20.0 packet preserves the native catalog
layout. The 16.0–19.0 packets add compact fact references for their own
targets. Compare the separate recommendation records for all five pins.
The context budget is an estimate of 8,000 units using UTF-8 bytes divided
by four and rounded up. Functional fit and runtime behavior remain unverified.
