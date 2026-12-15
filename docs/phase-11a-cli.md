# Use one EOC installation with multiple Odoo projects

This local build keeps product version 0.1.0. If an older build has the same
version, use a fresh installation root. Compare checksums before installing.
See the installation quick start in this bundle. With an authorized project
at `./team19` containing `odoo/odoo/release.py` and `custom-addons/`, run the
following from the extracted directory on macOS with Python 3.11+.

```sh
APP="$HOME/.local/share/eoc-phase-11a"
./install.sh --install-root "$APP" --profile developer --non-interactive
export PATH="$APP/bin:$PATH"
eoc version
eoc versions list
eoc versions validate
eoc versions detect --project ./team19
eoc init --project ./team19 --odoo-version 19.0 --edition community \
  --community odoo --custom-addons custom-addons --non-interactive
eoc scan --project ./team19
eoc compatibility report --project ./team19 --format json
```

Use another project directory and its own target for a second initialization.
Never copy `.eoc` between projects. Do not use the unqualified `--version`
for initialization. An application version range belongs in `--requires-eoc`.

## Inspect references

```sh
eoc versions show 20.0
eoc versions show 19.0
eoc versions support
eoc versions support 17.0 --edition enterprise
eoc versions evidence 18.0
eoc compatibility explain security.access.19
```

`eoc version` describes the product, Python interpreter and machine. The
`odoo_target` field records the legacy default and `odoo_profiles` lists
registered series. Neither identifies the running Odoo service.
`eoc versions detect` examines only the chosen project. The optional
`--runtime-metadata runtime.json` and `--mcp-metadata peer.json` files must
be authorized, minimal project-relative JSON. For example, use
`{"version":"19.0","edition":"community"}`. An optional
`installed_enterprise_modules` list records reported module names.
Supply no credentials, connection details or customer records. Detection does
not connect to a service. Inspect the returned evidence and missing fields.

## Compare and select

Run each example in an independent project with a matching target. A request
can select a static comparison on an addon-only project. It cannot establish
the runtime or override conflicting source declarations.

```sh
eoc compatibility check --version 20.0
eoc compatibility check --module purchase --version 19.0
eoc compatibility report --format json
eoc rules select --task backend --version 16.0
eoc knowledge search "access rights" --version 20.0
eoc skills select "Create a model" --version 18.0
eoc agents select "Create an XML view" --version 17.0
eoc context build --task backend --query "Create an asset register" \
  --version 19.0 --edition community --include-source --include-skills \
  --include-memory --budget 8000
```

`check` and `report` accept `--project`, `--config`, `--version`, `--edition`,
`--revision`, `--module` and the two metadata flags. `report` also describes
catalog eligibility and support where resolved. Inspect the JSON status.
A confirmed incompatibility exits 1 and a conflict exits 3. A successful
inspection can still report missing evidence, potential incompatibility or
unsupported validation. An absent purchase addon gives missing evidence.
Verify the module path and refresh the authorized index after changes.

## Optional read-only MCP

Install the full profile with the reviewed SDK dependency wheelhouse for the
current Python and platform. This step is optional for ordinary CLI use.
The wheelhouse must be provided locally for an offline SDK installation.

```sh
eoc init --project ./team19 --profile full --mcp local --version-tools \
  --odoo-version 19.0 --edition community --community odoo \
  --custom-addons custom-addons --non-interactive
eoc mcp serve --project ./team19 --transport stdio
```

The server uses one authorized root. `eoc_versions_list` lists series.
`eoc_version_support`, `eoc_version_profile` and `eoc_version_evidence`
accept a comparison version and edition. `eoc_compatibility_explain`
requires a fact `id`. Use offset and limit for paged responses.
`eoc_version_detect` reads local evidence. `eoc_compatibility_check` accepts
a module name and requires source discovery. Other project reads supporting
optional target arguments require a match. Omitted targets use project policy
or authorized observations. Resolve unknown or conflicting targets locally.
The original 47-tool catalog and minimal profile remain available. A custom
profile can explicitly name individual tools. No tool grants runtime access.
