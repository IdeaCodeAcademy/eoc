# Author a knowledge entry

1. Inspect the ticket, exact target source, and related Phase 1 rules.
   Confirm which sources and edition are authorized.
2. Search the catalog for duplicate concepts. Use a new entry only when
   the new claim, evidence, or workflow warrants a separate retrieval unit.
3. Write useful claims with claim-local source pointers. Keep explanations,
   examples, and source evidence distinct. For workflows, describe
   prerequisites, roles, configuration, transitions, effects, extension
   points, limitations, and practical test scenarios.
4. Add technical identifiers, short keywords, and deliberate aliases. Avoid
   asserting that a present addon is installed or interpreting absence from
   a partial source view as absence from Odoo.
5. Register the path and coverage. Mark missing topics planned or blocked;
   add a coverage rationale instead of an empty placeholder.
6. Validate the catalog and check actual retrieval. Rebuild or synchronize a
   local index when needed.

```sh
python -m eoc knowledge validate
python -m eoc knowledge search "computed fields" --version 20.0 --edition community
python -m eoc knowledge related EOC-KB-ORM-001 --format json
```

Compare the [computed fields entry](../knowledge/core/fields/computed-fields.md)
and [amount approval workflow](../knowledge/functional/purchase/amount-approval.md).
They address different scopes and should lead to different implementation
and runtime checks. Keep private material in the authorized project and
retain only suitable public or redacted references in shared artifacts.
