# Recompute stored fields during an upgrade

Use when a stored computed field is added, its formula changes, or the
dependencies of an existing field change. Inspect the affected module's
upgrade conventions, the exact target computation, and the available test
records before designing the rollout.

| Check | Evidence to retain |
| --- | --- |
| Existing records | A synthetic record present before upgrade receives the intended new value through the chosen upgrade path |
| New records | Creation and updates resolve each declared dependency and assign a value to every record |
| Company and currency | Two companies and an exchange-rate or rounding boundary produce the intended values under the eligible roles |
| Load and rollback | Representative recompute volume and timing are measured on a disposable target, with the original revision and restore procedure identified |

For an optional dependency, test both the minimum installed addon set and
the integration combination if the project supports both. Compare values
from before and after the upgrade and inspect stale fields. Record `NOT RUN`
for each check without a disposable target or observed result.

See [computed-field engineering rules](../../../rules/odoo/computed-fields.md)
and [upgrade safety](../../../rules/migration/upgrade-safety.md).
