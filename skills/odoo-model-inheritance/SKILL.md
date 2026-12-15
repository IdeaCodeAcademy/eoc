---
name: odoo-model-inheritance
description: "Trace existing extensions and method overrides before selecting Odoo model inheritance, dependencies, and super-call behavior."
---

# Extend an existing Odoo model

## Scope

Use to extend a verified model or resolve override interactions. Start with the model, requested behavior, target source, effective addon precedence, and known installed addons.

## Procedure

1. Run `source model` and `source overrides` for the target method. Open the original and relevant extensions. Check data ownership before choosing extension inheritance, a separate named model, or delegation.
2. Compare caller contracts, signatures, batch decorators, and return values across overrides. Preserve the parent behavior and make the `super()` path explicit where appropriate. Declare dependencies on owning addons and required integration points.
3. Review install and upgrade combinations with other extensions. Label the static override chain and potential conflicts. Establish runtime MRO only if authorized runtime evidence is available.

## Deliverable and verification

Return the mechanism, dependencies, observed declarations, and proposed regression checks. The public `purchase_stock` approval extension calls its parent before creating receipt-related effects. Trace both surfaces if altering that path.

## Stop and recover

An unresolved model parent, incompatible override, or unverified runtime order limits conclusions. Request the candidate source or installed-addon stack needed for the decision.

## References

- [EOC-ODO-007](../../rules/odoo/inheritance.md).
- [EOC-ODO-002](../../rules/odoo/manifest.md).
- [EOC-MIG-002](../../rules/migration/backward-compatibility.md).
- [EOC-KB-INH-001](../../knowledge/core/inheritance/extension.md).
- [EOC-KB-REG-001](../../knowledge/core/registry/model-registration.md).
- [PurchaseOrder.button_approve](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/addons/purchase_stock/models/purchase_order.py#L211-L215).
