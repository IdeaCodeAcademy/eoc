---
name: odoo-wizards
description: "Build or review temporary Odoo wizards, their action context, transient fields, and authorization of durable effects."
---

# Design an Odoo wizard

## Scope

Use to collect temporary input for a business operation. Gather how the wizard opens, selected records, defaults, user roles, and the persistent effect.

## Procedure

1. Find the action, view, transient model, and call that applies the change. Verify context keys and selection scope using the target.
   Re-resolve selected records at confirmation because data or permissions can change while the dialog is open.
2. Keep wizard inputs temporary and call the owning model for durable validation, authorization, and auditing. Keep confirm and cancel paths clear and handle an empty or invalid selection.
3. Check view and server authorization independently. Test different roles, selection changes, and canceling without a business transition.

## Deliverable and verification

Return the wizard action and input contract, persistent effects, and role tests. Keep durable audit requirements with the owning record because transient records can be cleaned up.

## Stop and recover

A missing ownership or permission decision prevents applying a persistent effect. Keep the wizard UX and validation plan separate while resolving it.

## References

- [EOC-ODO-014](../../rules/odoo/wizards.md).
- [EOC-ODO-011](../../rules/odoo/environment.md).
- [EOC-SEC-004](../../rules/security/input-validation.md).
- [EOC-KB-BE-002](../../knowledge/backend/wizards/transient-records.md).
- [TransientModel and vacuum behavior](https://github.com/odoo/odoo/blob/3cd2912ec1fd23193316157c1fa0001226b5cda0/odoo/orm/models_transient.py#L10-L34).
