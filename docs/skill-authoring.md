# Skill specification and authoring

Use the [custom skill template](../templates/custom-skill.md) for a procedure
with one clear engineering outcome. Place it under a directory whose lowercase,
hyphenated name matches `name` in `SKILL.md`. Front-load what it does and when
to use it in `description`. EOC keeps host-neutral metadata in the registry.

1. Name the engineering task and the point where the procedure hands off to
   another skill. Choose one recognizable, testable trigger. Add narrow
   negative phrases for work that should remain outside the procedure.
2. State the exact Odoo edition, series, project authorization and source
   needed to support the procedure. Identify the evidence that is expected at
   the decision point. A compatibility declaration describes applicability.
3. Use a source-first check matched to the task. Search the active project,
   upstream and extensions before selecting a change. Documentation edits
   may only need the supplied public contract and checked references.
4. Give observable steps and expected outputs. Cover at least one Odoo-specific
   decision, common error, small example, verification and stop or recovery
   condition. Record installed-runtime dependencies as pending when untested.
5. Reference rule and knowledge IDs. Keep decision tables and larger examples
   in topical, registered resources. A body should explain the case in which
   a resource is needed and reference its relative file.
6. Register required dependencies only for procedures that must be read first.
   Prefer optional or related links for additional work. Add complete English
   and Myanmar trigger phrases where they can be maintained.
7. Record a stable identifier, revision and a SHA-256 of the raw `SKILL.md`
   bytes. Recompute the digest and bump the revision when changing procedure
   text. Run `python -m eoc skills validate` and test the expected decision and a
   near-miss with `skills select --explain`.

Use a pinned public declaration or clearly synthetic task. Record the exact
revision and distinguish static, proposed, generated, executed, blocked and
unexecuted checks. Avoid private source, secrets, company procedures, user
identifiers, invented XML IDs and unverified Odoo imports. Skill packages are
instructional artifacts. Higher-priority instructions and production approval
apply wherever the procedure is read.
