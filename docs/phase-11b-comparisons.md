# Comparing two Odoo source snapshots

A comparison runs from the source installation toward the intended target.
Reversing the endpoints reverses the evidence and the coverage needed to
classify an absence. A declaration is evidence about files at one revision.
It cannot establish that a module is installed, a method executes, a view
composes correctly or a user has permission.

## Read the result

1. Check both coverage records, revisions, editions and diagnostics. An omitted
   root, dynamic declaration, dirty checkout or stale file can change the answer.
2. Locate an entry by module, declaration, model and name. A result includes
   the changed attributes and before/after references. Inspect the relative file,
   symbol, line and digest at each pinned revision. Resolve duplicate declarations
   by hand when class, file or declaration order changed.
3. Review proposed mappings, callers, test references and dependent custom
   modules. Treat an unresolved target reference as a lead to investigate.
   Verify business behavior on a separately authorized isolated runtime.
4. For data risks, confirm actual persisted values and a reconciliation plan with
   the owner. No comparison generates data updates or schedules a migration.

| Status | Evidence boundary |
| --- | --- |
| `UNCHANGED` | Compared static attributes agree. Unresolved references or a changed override set can still require review. |
| `MODIFIED` | A matched declaration differs in at least one compared attribute. |
| `ADDED` | Target declaration only, with complete source coverage in scope. |
| `REMOVED` | Source declaration only, with complete target coverage in scope. An absent custom or OCA port stays unverified. |
| `RENAME_CANDIDATE` | A technical binding or structural match connects distinct names. Verify the business meaning. |
| `MERGE_CANDIDATE`, `SPLIT_CANDIDATE` | Model and member identities connect multiple source or target modules. |
| `EDITION_RESTRICTED` | The observed provider crosses an Enterprise boundary requiring review. Entitlement remains unknown. |
| `UNVERIFIED` | Coverage or provenance is insufficient. One-sided values describe observations only. |

Removing a declaration from an inspected file set does not establish a dropped
database column. A data-loss warning indicates a need to protect values. Its
presence on an unverified row expresses a conditional risk.

## What is compared

The Phase 3 index supplies identities, paths, literal references and parser
diagnostics. `eoc.migration_extract` uses the supplied scoped file reader and
checks indexed fingerprints before enriching parsed declarations. It imports
no inspected addon. Expression bodies, labels, default text and domain operands
are represented by digests where comparison requires them. Keep these records
project-local. Technical names, paths and low-entropy hashes can still reveal
information.

- **Manifests** compare dependencies, external requirements, selected manifest
  flags, data and demo ordering, license, version and asset declarations.
  A module match requires two shared model definitions or one shared definition
  with a shared member. Custom and OCA declarations have separate identities
  from stock addons, even when the technical names collide.
- **Models and fields** compare model type, inheritance, delegation, table,
  description, ordering, constraints, company settings and indexed field
  options. Review relation mappings, required-value backfills, selection
  keys, defaults, computation and storage separately. Selection labels are
  excluded. A shared table or matching member set can suggest a model rename.
  A field candidate needs a declared old name or a matching compute or related
  binding with compatible type and relation. Similar spelling alone is insufficient.
- **Methods** compare signatures, default fingerprints, decorators, return and
  body ASTs, super calls and name references. Matching a unique nontrivial body
  and signature can suggest a rename. The AST excludes source offsets and the
  leading method docstring. Method assessments distinguish a syntactic change,
  API risk and potential behavior change. Verified behavior always needs
  independent evidence. Observed provider changes are unordered declarations.
  Only the runtime registry can establish the effective resolution order.
  Attribute calls may use unrelated receivers. The comparison retains a count,
  up to 12 representative caller references and the affected custom module names.
- **XML** compares external identifiers, view architecture, inheritance, XPath,
  fields, buttons, modifiers, groups, actions, menus and templates. A change
  in the identifier with matching structure can suggest a rename. Parent checks
  cover declared identifiers and a simple `//field[@name='…']` locator. General
  XPath, final inheritance order and translated views require runtime checks.
  Syntax review compares selected list, action and modifier conventions with
  exact target examples. A different convention alone cannot prove rejection.
- **Security** compares declared access models, CSV filenames, columns, operation
  encodings, permissions, group references, rules and domains. Check manifest
  loading and company filtering separately. The Phase 6.1 regression compares
  `ir.model.access.csv` and `ir.access.csv` at the [reviewed Community
  revisions](../versions/migration-samples.json). Phase 11A facts attach only
  to matching Community revisions. No facts are borrowed from another series.
  Effective grants, denials and multi-company behavior require role tests.
- **Frontend** retains the indexer's heuristic limits for JavaScript imports,
  OWL components, templates, registries, client actions, services and patches.
  File digests and test paths surface edits. Template span hashes can change
  with formatting. Check dynamic imports, bundle membership, patch signatures
  and rendered behavior in the intended browser and asset configuration.

Candidate links retain both declarations for independent review. Ambiguous
one-to-one anchors are suppressed. Multiple declarations with the same key
are paired by class, path and location. Unresolved dynamic expressions and
generated declarations may escape these comparisons.

## Replay the evaluations

Run the fixture evaluation in the repository with Python 3.11 or later.

```sh
python3 -B scripts/evaluate_phase_11b.py
python3 -B -m unittest discover -s tests -p test_phase_11b_diff.py
```

[The recorded evaluation](../evaluations/phase-11b-results.json) separates
the twelve scenarios from ten binary predictions. Positives mean the proposed
rename edge exists or the compared field changes. Five positives and five
negatives test these narrow cases. The counts cannot estimate error rates
for unseen repositories.

To reproduce the [Community demonstrations](../evaluations/phase-11b-community.json),
supply approved local copies laid out as `SOURCE_DIR/<series>/<relative path>`
using the file paths and SHA-256 values in the sample manifest. Choose an unused
output directory with an existing parent.

```sh
python3 -B scripts/demonstrate_phase_11b_community.py --sources SOURCE_DIR --output NEW_OUTPUT
```

The script reindexes allowlisted files in temporary storage. It fails on a
digest mismatch or changed compact sample. The output includes exact file
hashes and declaration locations in `community-inventory.json`, four
directional assessments in `phase-11b-community.json`, and a technical HTML
report and JSON export for 19.0 to 20.0. The versions in the report headings
give the comparison direction. Each extraction retains its original capture
side when reused as an endpoint.

The seven planning roots are purchase, sale, stock, account, mrp, hr and
project. The full technical report also contains supporting files and matched
Phase 11A facts. The summary counts only the seven roots' declarations.
Each comparison is partial. Additional 17.0 evidence contributes to the
five-version security sample. A purchase access row illustrates each version.
Those rows do not establish identity across different external IDs.
The Community demonstration contains no customer customization. Its risk
estimates and review plan require project-specific verification.
