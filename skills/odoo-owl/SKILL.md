---
name: odoo-owl
description: "Build or review an Owl component with verified Odoo APIs, template and prop contracts, lifecycle behavior, and accessibility tests."
---

# Develop an Odoo Owl component

## Scope

Use for a component with interactive UI behavior. Collect target Web source, host page, required state and events, and accessibility behavior.

## Procedure

1. Find related components, imports, templates, and bundle declarations. Verify APIs against exact target source. Treat Phase 3 JavaScript results as heuristic candidates until inspected.
2. Define the component props, state ownership, and event boundaries before choosing lifecycle APIs. Keep server effects in authorized services or model actions. Scope asynchronous work and subscriptions to the component lifecycle.
3. Check template translation, control labels, keyboard interaction, and focus. Verify component behavior in the target asset bundle, including pending or failed requests and teardown.

## Deliverable and verification

Return the component and template contract or change, version evidence, and browser checks. The pinned Community `CheckBox` source is a reference for verifying current syntax and behavior before reusing its patterns.

## Stop and recover

If effective Owl APIs or template registration are unclear, request the target web source and keep the design conditional. A heuristic hit is insufficient to establish runtime behavior.

## References

- [EOC-FE-002](../../rules/frontend/owl.md).
- [EOC-FE-007](../../rules/frontend/accessibility.md).
- [EOC-FE-005](../../rules/frontend/assets.md).
- [EOC-KB-FE-002](../../knowledge/frontend/owl/components.md).
- [CheckBox component](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/web/static/src/core/checkbox/checkbox.js#L19-L43).
