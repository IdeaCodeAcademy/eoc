---
{
  "id": "EOC-DOC-002",
  "title": "Edit maintained fragments for an OCA-generated README",
  "category": "documentation",
  "severity": "medium",
  "enforcement": "SHOULD",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "source",
  "status": "active",
  "authority": "oca",
  "evidence": "VERIFIED",
  "layer": "general",
  "global": false,
  "sources": [
    {
      "url": "https://github.com/OCA/maintainer-tools/tree/b8311a95009805a6e5593f0390f52c0fa350117f/template/module/readme",
      "revision": "b8311a95009805a6e5593f0390f52c0fa350117f",
      "path": "template/module/readme"
    }
  ],
  "related": [
    "EOC-DOC-001"
  ]
}
---

# Edit maintained fragments for an OCA-generated README

## Purpose

Keep OCA documentation changes in the inputs used by its README generator.

## Applicability

OCA module repositories or projects that have opted into the OCA fragment workflow.

## Requirement

Inspect the target repository's generator configuration and edit the corresponding source fragments. Update generated output according to that repository's policy.

## Rationale

Edits to generated output alone can be overwritten by the next generation run.

## Compliant example

Add a configuration prerequisite to the existing `readme/CONFIGURE.md` fragment when that is the target repository's source file.

## Non-compliant example

Patch only a generated README while leaving the incorrect fragment in place.

## Exceptions

Use the target template when fragment names differ or a repository maintains its README directly.

## Verification procedure

Check that the change survives the configured generation workflow and that the reported generation command actually ran if claimed.

## Related rules

See `EOC-DOC-001`.

## Source references

[Pinned OCA module fragment template](https://github.com/OCA/maintainer-tools/tree/b8311a95009805a6e5593f0390f52c0fa350117f/template/module/readme).

## Version applicability

OCA convention independent of Odoo series. Verify the specific target repository template.
