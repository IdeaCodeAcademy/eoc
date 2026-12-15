# Organization and project skills

Keep shared organization conventions in a reviewed project-local registry.
A project may enable organization and project registries explicitly. These
are the same skill documents and registry schema used by EOC. No Python
registration code or shared service is required.

The extension configuration lives inside the authorized project. For an
example that carries a fictional approval checklist, use:

```sh
python -m eoc skills validate --project examples/skill-extension --skill-config skills.local.yaml
python -m eoc skills select 'review sample approval checklist' --task review \
  --project examples/skill-extension --skill-config skills.local.yaml --explain
```

Use `--project` and `--skill-config` together. EOC resolves the paths within
that project and requires explicit opt-in for every command. Use the same
flags on `context build --include-skills` when handing off reviewed text.

Give each registry a stable namespace and a scope (`organization` or
`project`). Register distinct names with the namespace prefix and use
namespace-qualified IDs such as `SAMPLE-SKILL-001`. An explicit `overrides`
entry lets automated recommendations use a replacement in that registry.
An explicit `--skill` selection keeps the procedure the operator named.
Review the override diff and validate the edition, series, linked rules and
side effects. An extension retains the overridden skill's required rules
and uses the same mandatory rule selection as the canonical library. A name,
ID, registry or override collision is a validation error.

Separate clients by project root. Shared conventions can be vendored as
reviewed files in each participating project. Reject unauthorized paths and
keep real organization procedures out of the public example. An extension
can contain arbitrary prose. Review it before passing it to a model, even
when it has a validated fingerprint. Native Codex staging is a separate manual
operation and should use the same review boundary.
