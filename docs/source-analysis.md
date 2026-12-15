# Relationships, feature fit, and impact

The relationship explorer combines declaration evidence with typed edges
between module dependencies, inherited models, fields, methods, XML IDs,
actions, menus, access groups and assets. Forward and reverse traversal are
bounded and cycle-safe. Several possible targets are reported as ambiguous.
Static declaration order does not determine runtime Python MRO.

Use `source dependencies` to inspect directly declared dependencies and
missing modules in the authorized corpus. Use `source graph` for local
relationship neighborhoods. Direct impact is a graph hop; indirect impact
uses the requested depth. Treat override candidates, button/method links,
access declarations and fixture/test references as review targets. Actual
call order, loaded views, downstream side effects and effective permissions
require separate evidence or an authorized disposable runtime.

## Discovery before fit

Run `source detect`, check `source status`, and scan stale authorized roots.
Then use `discover` and lookup commands to combine Phase 2 knowledge and
SQLite source evidence with deterministic term matching and curated aliases.
English and explicitly curated Myanmar labels are supported.
Rank is retrieval relevance. It does not establish business suitability.
Unscanned standard, Enterprise, OCA or custom sources are coverage gaps.

## Criteria and reviewed decisions

Use JSON or JSON-compatible YAML inside the authorized project. The
[purchase requirement example](../examples/source-purchase-requirement.yaml)
has two criteria and deliberately leaves business approval open. With the
same indexed revision, it connects the first criterion to source while still
reporting UNVERIFIED for business fit.

A fit classification supports `STANDARD`, `CONFIGURATION`, `EXTENSION`,
`OCA`, `CUSTOM`, `DUPLICATE`, and `UNVERIFIED`. For a stronger label,
a criterion must identify a unique indexed source, relative path, exact
symbol and matching revision or file fingerprint, plus a human-reviewed
decision with reviewer, rationale, exact target series and edition. For
dirty evidence use the indexed fingerprint. Configuration and duplicate
labels need associated settings or distinct implementations respectively.
Index freshness, source-scope mismatches, missing evidence and unsupported
editions prevent promotion of uncertain results.

The decision object may record `missing_behavior`,
`recommended_solution`, and `runtime_verification`. Keep approval and
acceptance decisions with the human reviewer. Review native features and
settings before OCA modules or extensions. Propose a new module only when
evidence shows that reuse or extension cannot satisfy the accepted criteria.
Empty search results are not evidence that the feature does not exist.
