# Example Orchard Cooperative

This [fictional policy](organization.yaml) distributes an Odoo 20.0 baseline, required rule references, suggested quality settings, approved Codex roles and skills, review guidance, a documentation template and a disabled connector declaration. It contains no operational credentials.

Validate the policy against the local registries before initialization. Review which project files would be created.

```sh
eoc init --project "$PROJECT" --organization examples/phase-10-organization/organization.yaml --dry-run
```

See the [project integration guide](../../docs/phase-10-projects.md) for scope, enforcement, local overrides and detachment.
