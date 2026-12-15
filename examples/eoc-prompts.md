# EOC stage prompts

Use these in the same ticket context. Replace the example project and ticket
with your own and provide the smallest relevant authorized evidence.

1. **`EOC INIT`** — The target is Odoo 20.0 Community in Docker, pending
   verification. Show available evidence, unknowns, and the smallest source
   request. Read only.
2. **`EOC SPEC`** — Company A requires a manager at or above 5,000,000 MMK
   in tax-inclusive PO total. Company B keeps its current process. Define
   criteria and flag currency, rounding, and self-approval decisions.
3. **`EOC DISCOVER`** — Trace configuration, model methods, roles, company
   access, and tests from authorized target source. Evaluate the exact
   boundary and state gaps per criterion.
4. **`EOC PLAN`** — Compare verified configuration, reuse, and inheritance.
   Choose one approach with an ID, criteria mapping, tests, and rollback.
5. **`EOC BUILD`** — Use the selected plan. Propose the smallest complete
   change in the conversation. For a settings-only solution, give verified
   setup and verification steps.
6. **`EOC REVIEW`** — Review the actual proposal for boundary, permission,
   company isolation, and alternate entry points. Cite findings.
7. **`EOC TEST`** — Map roles, company, amount, channel, and expectations to
   observed evidence. Mark unexecuted checks `NOT RUN`.
8. **`EOC FIX`** — Inspect the redacted failure and current diff. Propose the
   smallest correction and a regression check. State which checks ran.
9. **`EOC HANDOFF`** — Summarize revision, criteria, decisions, changes,
   test evidence, rollback, and the next stage using the handoff template.

To practice without source, use `EOC DRYRUN` with [DEMO-01](README.md)
as the sole fixture.
