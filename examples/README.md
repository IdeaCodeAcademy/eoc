# Examples

[ChatGPT and Codex prompt examples](eoc-prompts.md) demonstrate the manual
workflow. They are English examples derived from the original EOC v0.1
prompt guide. The approval example below is fictional and demonstrates
reasoning when no Odoo project evidence is available.

## DEMO-01

The fictional rule R1 lets a buyer confirm totals below 5,000,000 MMK and
requires a manager at or above the boundary. A fictional setting S1 enables
R1 and is currently off. No checkout, revision, or database is supplied.

With S1 enabled, a buyer can confirm 4,999,999 MMK and requires a manager
at 5,000,000 or 5,000,001 MMK. A manager can confirm all three totals in the
fixture. An evidence-based dry run identifies `CONFIGURATION` within the
fixture and marks all runtime checks `NOT RUN`.
