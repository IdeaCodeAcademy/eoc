---
name: odoo-javascript
description: "Develop or review Odoo JavaScript services, registries, client actions, module imports, and translation usage."
---

# Extend the Odoo web client with JavaScript

## Scope

Use for services, registry entries, client actions, imports, or JavaScript translation. Use the Owl skill for component-local state and rendering.

## Procedure

1. Find the existing service or registry category, key, module import, and bundle with exact source. Treat discovered JavaScript matches as heuristic until the target declaration confirms them.
2. Prefer an existing service or registry extension point. Verify registration ordering, naming collisions, startup dependencies, caller expectations, and the target translation API for static strings.
3. Design expected behavior for success, unavailable services, and rejected requests. Review any patch only after checking the supported extension points and other installed patches.

## Deliverable and verification

Return the verified extension point, required bundles, patch or design, and browser checks. Test duplicate registration, failed service responses, and repeated calls in the actual client context.

## Stop and recover

If startup order, a public API, or bundle membership cannot be verified, retain the lookup findings and request the exact declaration needed.

## References

- [EOC-FE-003](../../rules/frontend/javascript.md).
- [EOC-FE-005](../../rules/frontend/assets.md).
- [EOC-FUNC-004](../../rules/functional/localization.md).
- [EOC-KB-FE-003](../../knowledge/frontend/services/services-registries-assets.md).
- [EOC-KB-I18N-001](../../knowledge/frontend/javascript/translation.md).
- [Registry](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/registry.js#L60-L79).
- [_t](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/l10n/translation.js#L91-L95).
