---
name: odoo-technical-documentation
description: "Write Odoo technical documentation from verified implementation, supported commands, and current project evidence."
---

# Document Odoo implementation evidence

## Scope

Use for maintainers, implementers, setup guides and release behavior. Focus on the requested documentation surface. A documentation-only review can start from supplied verified material.

## Inputs and source discovery

Identify the audience, supported version/edition, existing document and exact behavior to explain. Check only the necessary paths, commands, inputs, outputs and limitations against accessible source and records.

## Procedure

1. Outline prerequisites and the supported operation in dependency order. Describe version-sensitive behavior and give source references that a maintainer can follow.
2. Check command syntax, file names and examples against the current implementation. Use fictional examples, label planned behavior, and preserve relevant failure and rollback guidance.
3. Keep existing documentation ownership and generation boundaries. In an OCA-maintained tree, inspect which source fragments own generated content before editing them.

## Example

For a technical note about purchase approval, cite the declared method and settings, mark runtime checks separately, and show how to verify a target-specific override.

## Deliverable and verification

Deliver a minimal documentation diff or draft, source links for material claims, and a list of commands or examples actually checked.

## Stop and recover

If a command or behavior cannot be verified, mark it proposed or conditional and request the exact revision or observed result. Keep documentation-only work within its scope.

## References

- [EOC-DOC-001](../../rules/documentation/implementation-evidence.md).
- [EOC-AI-003](../../rules/ai/evidence-based-development.md).
- [EOC-AI-004](../../rules/ai/hallucination-prevention.md).
- [EOC-KB-ARC-001](../../knowledge/core/architecture/module-loading.md).
