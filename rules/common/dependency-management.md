---
{
  "id": "EOC-COM-005",
  "title": "Admit only justified and compatible dependencies",
  "category": "common",
  "severity": "high",
  "enforcement": "MUST",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "manual",
  "status": "active",
  "authority": "eoc",
  "evidence": "NOT_APPLICABLE",
  "layer": "general",
  "global": false,
  "sources": [],
  "related": [
    "EOC-ODO-002",
    "EOC-AI-002"
  ],
  "extensions": [
    ".py",
    ".yaml",
    ".yml",
    ".toml",
    ".txt",
    ".json"
  ]
}
---

# Admit only justified and compatible dependencies

## Purpose

Keep projects installable, maintainable, and distributable on their supported targets.

## Applicability

New, changed, or removed addon, Python, JavaScript, system, and service dependencies.

## Requirement

Record the requirement served by a dependency, its supported target and edition, its provenance and license, and how the deployment supplies it. Declare a dependency on the owner of APIs or data the addon requires. Test the install and upgrade paths that consume it.

## Rationale

Undeclared imports and references work by accident on developer databases. Incompatible versions or distribution terms block reproducible deployment.

## Compliant example

Declare the addon that owns an inherited view. Record the version and license of its optional bridge where the project uses one.

## Non-compliant example

Import a package provided by one developer's machine and rely on an unrelated installed addon to make its XML ID resolve.

## Exceptions

A genuinely optional feature can be placed in a bridge addon or use the verified host's supported discovery mechanism. Verify both paths.

## Verification procedure

Inspect manifests, lockfiles or environment declarations, and exact target dependencies. Check dependency availability and license evidence before recommending reuse.

## Related rules

See `EOC-ODO-002`, `EOC-AI-002`.

## Source references

- [EOC dependency discovery and licensing](../../docs/source-discovery.md).
- [EOC distribution boundaries](../../SECURITY.md).

## Version applicability

Applies to all supported series and both editions.
