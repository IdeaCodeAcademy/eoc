# Static evidence and disposable runtime results

## Interpreting a project report

Use `eoc compatibility reconcile` inside the disposable project described by the
[quick start](phase-11c-quick-start.md). The command only reads local receipts.
It does not trigger Odoo, change the compatibility catalog, change gates, approve a
migration or publish anything. Keep receipts in their original trusted project.
These files are operational evidence, without an independent cryptographic attestation.

The report gives each finding a run ID, series, edition, expected and observed
revision, image ID, runtime details, source reference, test names, observations and
a next action. It prioritizes contradictions and unresolved cases. Identity checks
compare the selected Community profile, the exact source revision, the runtime
series, the release file digest and the inspected container image ID. A configured
series or an unpinned image is insufficient.

| Result | Meaning and review action |
| --- | --- |
| `CONTRADICTED` | A direct, recognized observation disagrees with a prediction at the verified pin. Repeat the case and examine the file, symbol and actual installation. |
| `UNRESOLVED` | Evidence or identity is insufficient, or a failed probe invalidates confirmation. Resolve the failure or obtain a direct observation. |
| `PARTIALLY_CONFIRMED` | Only part of the claim was exercised. Confirm the missing scope manually or add an independent test. |
| `CONFIRMED` | The exact, bounded prediction or requested regression checks passed. Preserve this scope and pin when quoting the result. |
| `NOT_APPLICABLE` | There is no corresponding static claim in scope, such as a release outside a particular comparison. |

The overall result remains `PARTIAL` at best. A contradiction produces `FAIL`.
A project with no runs yields `NOT_RUN`. Static declarations stay separate from
observations throughout.

The fixture reads the installed access model, the user group field, list, form
and search view types and the configured action mode after install and upgrade.
The explicit action mode only supports partial confirmation of the default.
The purchase probe independently observes the catalog model name.
The Phase 11B `purchase.order.button_confirm` body and reference changes give a
reason to exercise purchase regressions. Each report links the exact source and
target method locations for the directions involving that series. Eight cases
and three role or rate controls cover the selected fixture. A passing record on
one endpoint says nothing about equivalence of two databases. The four historical
directions do not include 17.0. Its purchase validation remains visible separately.

For each reported 16.0, 18.0 or 19.0 transfer direction into 20.0, the
reconciliation engine also reviews the synthetic mapping assessment made by
the Phase 11B planner. A confirmation requires the original source receipt
and target receipt, distinct databases, two matching source pins and generated
addon hashes, successful upgrades, the source cleanup receipt, matching plan
checks and the three-record probe. An unavailable source leaves the review
unresolved. A failed direct comparison with valid pins can contradict the
mapping expectation. No synthetic transfer closes a historical Community
source gap.

If a contradiction reproduces independently, use the indicated source path and
rule, knowledge and skill references for scoped review. Test both the corrected
case and unaffected releases. Revalidate the relevant quality gates, migration
guidance and catalogs before changing a recommendation. A synthetic discrepancy
exercises the engine only. It never updates a real fact.

## Coverage replay

`eoc compatibility coverage` reads the reviewed
[coverage summary](../evaluations/phase-11c-coverage.json). This static measurement
covers the original Phase 11B Community samples and the same selected addon roots.
The earlier [comparison](../evaluations/phase-11b-community.json) remains intact.
The replay reindexed 210 historical files across five pinned series and checked
their complete extracted inventory hash. It then added 50 independently checked
files from the same [public Odoo repository](https://github.com/odoo/odoo).
The additions cover split model files, views and security data in 16.0 (8),
18.0 (14), 19.0 (14) and 20.0 (14). The exact commit IDs, paths and file digests
are in the coverage summary and [sample manifest](../versions/migration-samples.json).

| Direction | Original unverified | Newly paired, unchanged | Newly paired, modified | Original still unverified | All unverified in wider sample |
| --- | ---: | ---: | ---: | ---: | ---: |
| 19.0 → 20.0 | 1,015 | 70 | 8 | 937 | 1,231 |
| 18.0 → 20.0 | 1,539 | 62 | 14 | 1,463 | 2,019 |
| 16.0 → 20.0 | 2,632 | 117 | 173 | 2,342 | 2,967 |
| 16.0 → 19.0 | 1,952 | 104 | 150 | 1,698 | 2,119 |
| **Four directed comparisons** | **7,138** | **353** | **345** | **6,440** | **8,336** |

Only the first four numerical columns share the same denominator. The last
column also includes new one-sided declarations found during expansion. Each
observation belongs to a particular comparison direction. The same declaration
can occur across several directions. These counts cannot measure full repository
coverage. The 698 additional pairs establish static counterparts only.
Zero static findings were resolved solely from runtime behavior.

Each original observation has a stable SHA-256 ID over the two revision pins,
observed side, module, kind, model, name, original path, line, fingerprint and
duplicate occurrence number. The replay rejects population drift and duplicate
IDs. A pair needs one unambiguous counterpart, two concrete references, and an
unchanged original evidence anchor. Assets and suspected renames remain
unverified. The sorted ledger retains the original evidence and records any
new counterpart, status and changed attributes.

### Remaining uncertainty

Each unresolved occurrence receives one primary review reason. Explicit Enterprise,
dynamic and inheritance metadata take precedence. A shared nontrivial method body,
computed or related field anchor or access signature can suggest an ambiguous
rename. Low-confidence parser evidence then precedes the fallback to missing
coverage on the other side. The fallback indicates missing matching evidence.
A changed name, a genuine addition or removal, or parser limitations may account
for that gap.

| Primary reason | 19 → 20 | 18 → 20 | 16 → 20 | 16 → 19 |
| --- | ---: | ---: | ---: | ---: |
| Missing source coverage | 550 | 896 | 1,482 | 1,092 |
| Missing target coverage | 241 | 415 | 685 | 561 |
| Dynamic declaration | 2 | 2 | 2 | 0 |
| Unresolved inheritance | 12 | 18 | 53 | 41 |
| Ambiguous rename | 132 | 132 | 120 | 4 |
| Explicit Enterprise gap | 0 | 0 | 0 | 0 |
| Explicit runtime gap | 0 | 0 | 0 | 0 |
| Explicit unsupported parser evidence | 0 | 0 | 0 | 0 |
| Other | 0 | 0 | 0 | 0 |

The source-only comparison contains no Enterprise records or runtime claims.
Zero explicit parser flags do not imply complete parsing. Manual review of the
remaining entries is required.

### Reproduce without downloading source through EOC

Prepare two read-only directories outside the repository. Place the historical
files under `$SAMPLES/<series>/<path>` and the additional files under
`$ADDITIONS/<series>/<path>` at the recorded revisions. A single directory per
series containing both file sets also works when the two arguments name the
same parent. The tool reads only the reviewed paths and works on temporary
copies. Use fresh private output paths.

```sh
python3 -B scripts/evaluate_phase_11c.py --sources "$SAMPLES" --extra "$ADDITIONS" \
  --ledger "$WORK/ledger.json" > "$WORK/summary.json"
cmp evaluations/phase-11c-coverage.json "$WORK/summary.json"
python3 -B scripts/evaluate_phase_11c.py
```

Repeated local replays produced the same sorted ledger. Its SHA-256 is
`1bd009075a1af5f92d1d1dee5610b11a93009c405d0bfa16e4e06c034143c93e`.
Review the input pins and parser if the digest differs. The last command runs
the [separate synthetic evaluation](../evaluations/phase-11c-results.json).
Its 15 cases check adapter behavior and cohort integrity without running Odoo.

## Enterprise and exports

Enterprise runtime verification is **BLOCKED**. There was no explicitly authorized
Enterprise source and matching runtime for this validation. The synthetic cases
check missing evidence, refusal to borrow a Community pin and isolation when
both editions are represented. Enterprise dependencies, access rights, private
addons and effective behavior remain unverified. No Enterprise source is included.

Generate a local report with `eoc runtime report --format html`. The self-contained
dashboard displays the latest receipt per series and edition. Expand each row
to inspect stage statuses, versions, blockers and structured evidence. Runtime
filters affect rows, with the result filter selecting the overall status.
Platform and search filters also apply to platform entries. Summary metrics
and source comparisons retain the complete population. Print includes the
current selection and open details. JSON retains the redacted structured report.
Markdown and CSV provide tabular views. Review all exports before sharing.
