# Rule precedence and conflicts

The host system and developer constraints, user authorization, and repository instructions govern access and operations. EOC rule metadata cannot grant access or override the host.

For applicable active rules, use these layers in descending precedence.

1. `safety` contains mandatory safety and data integrity controls.
2. `organization` contains approved organization-wide policies.
3. `project` contains approved project policies.
4. `version` contains series-specific rules.
5. `odoo` contains framework rules.
6. `general` contains general engineering guidance.

`MUST` and `MUST_NOT` define requirements. `SHOULD` and `SHOULD_NOT` define defaults with a reason to depart. `MAY` is permissive. Severity describes impact. It does not change enforcement. Applicable active global mandatory rules remain in the selection when other filters narrow the result.

The validator detects conflicts declared by ID and opposing obligations on a shared `conflict_key` when their series and editions overlap. A rank guides review and consistent ordering. An overlap requires an explicit resolution; reading order and category filters do not silently settle it. This is structural conflict detection. Reviewers still look for contradictions in prose that have not been declared.

A registry exception names the preferred and waived rule, version and edition scope, approver, and rationale. Apply it only within coverage and record it in the ticket outcome. A global mandatory rule or mandatory safety rule cannot be waived by the registry. An exception records a policy decision and cannot authorize a production operation.

For example, a project may require translated operator help on all settings while a general rule recommends minimizing help text. If the scopes conflict, record the approved project decision and scope instead of silently discarding the lower-ranked rule. See [organization customization](rule-customization.md).
