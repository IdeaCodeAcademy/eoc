---
{
  "id": "EOC-FE-007",
  "title": "Make user actions accessible by keyboard and assistive technology",
  "category": "frontend",
  "severity": "high",
  "enforcement": "MUST",
  "versions": [
    "*"
  ],
  "editions": [
    "community",
    "enterprise"
  ],
  "verification": "hybrid",
  "status": "active",
  "authority": "eoc",
  "evidence": "VERIFIED",
  "layer": "general",
  "global": false,
  "sources": [
    {
      "url": "https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html"
    },
    {
      "url": "https://www.w3.org/TR/WCAG22/#name-role-value"
    }
  ],
  "related": [
    "EOC-FE-002",
    "EOC-FE-006"
  ],
  "extensions": [
    ".js",
    ".xml",
    ".scss",
    ".css"
  ]
}
---

# Make user actions accessible by keyboard and assistive technology

## Purpose

Make changed screens usable without pointer-only interaction or reliance on color alone.

## Applicability

Interactive forms, lists, menus, dialogs, custom components, and status indicators.

## Requirement

Use controls with accessible names, native semantics where practical, visible focus, and a keyboard path for each action. Preserve focus order and restore focus after temporary UI closes. Represent status with meaningful text or another equivalent cue that does not rely only on color. Check contrast.

## Rationale

Keyboard and assistive-technology users need to find controls, operate them, and understand the outcome.

## Compliant example

Use a labeled button for approval, let Enter or Space activate it, and return focus to the triggering control when its dialog closes.

## Non-compliant example

Use an unlabeled icon in a clickable `div`, signal errors only with red text color, and remove the focus indicator.

## Exceptions

An inherently path-dependent input may require pointer interaction. Provide keyboard-accessible alternatives for equivalent operations wherever the workflow supports one.

## Verification procedure

Use the full path with the keyboard and check focus, accessible names, roles, and state in the rendered accessibility tree. Supplement with a contrast check and an assistive-technology smoke test.

## Related rules

See `EOC-FE-002`, `EOC-FE-006`.

## Source references

- [WCAG 2.2 keyboard guidance](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html).
- [WCAG 2.2 on name, role, and value](https://www.w3.org/TR/WCAG22/#name-role-value).

## Version applicability

This EOC requirement applies across Odoo series and editions. Verify the actual rendered components on each supported target.
