# Read-only migration tools for MCP

An operator can expose one directional comparison to an authorized MCP host.
The default catalog and minimal profile have no migration tools. No new
connector, model key or database connection is needed. The transport uses the
existing [optional local MCP setup](../mcp/README.md).

## Choose the evidence

For a sample comparison, create a project-relative `migration.yaml` with
these contents in the JSON subset of YAML.

```json
{
  "migration": {
    "name": "community-review",
    "source": {"version": "19.0", "edition": "community", "reference": true},
    "target": {"version": "20.0", "edition": "community", "reference": true}
  }
}
```

Reference mode reads selected pinned Community metadata packaged with EOC.
It cannot confirm a project's installed modules, complete source coverage,
Enterprise behavior or runtime compatibility.

For local source, review the project configuration and authorize each source
root first. Prepare the private snapshots with the CLI before starting MCP.

```sh
eoc migration validate --project "$PROJECT" --config migration.yaml
eoc migration snapshot create --project "$PROJECT" --config migration.yaml --side source
eoc migration snapshot create --project "$PROJECT" --config migration.yaml --side target
```

MCP rechecks the input fingerprints without updating snapshots or building
indexes. Missing, changed, corrupt or copied snapshots fail closed with
`STALE_EVIDENCE`. Review the change and refresh the affected side using
`eoc migration snapshot refresh` with the same arguments outside MCP.

## Authorize a host

Merge the following settings into the operator-owned `.eoc/mcp.json` of the
selected project. Preserve existing approvals and restrictions. Use file
mode `0600` and a private `.eoc` directory. Review local edits to managed
files before using the project setup or detach commands again.

```json
{
  "schema_version": 1,
  "mcp": {
    "enabled": true,
    "server": {
      "profile": "developer",
      "read_only": true,
      "transport": "stdio",
      "migration_config": "migration.yaml",
      "capabilities": ["knowledge_read", "source_read", "source_discovery"],
      "limit": 10
    }
  }
}
```

The host must use `developer`, `qa` or `custom`. For a custom profile add
`"custom_tools": ["eoc_compare_method", "eoc_migration_risks"]` to the
server object to expose only those two tools. All three effective grants
are required after role and organization restrictions. `version_tools`
is independent.

The migration configuration must remain inside the selected project without
symlinks. Its digest is bound when the server starts. A known project series
and edition must match one endpoint. A host revision pin must also match that
endpoint. Restart the server after reviewing changes to either policy or
migration configuration. Clients cannot change paths, endpoints, roles,
capabilities, output destinations or refresh behavior.

```sh
eoc mcp validate --project "$PROJECT"
eoc mcp tools list --project "$PROJECT" --explain
eoc mcp serve --project "$PROJECT" --transport stdio --read-only
```

## Request a page

| Tool | Arguments beyond paging | Returned evidence |
| --- | --- | --- |
| `eoc_compare_versions` | None | Directional changes, confidence and evidence anchors |
| `eoc_compare_module` | `module` | Observations for one addon |
| `eoc_compare_model` | `model` | Model and member declarations |
| `eoc_compare_field` | `model`, `field` | Changed attributes for the exact field |
| `eoc_compare_method` | `model`, `method` | Signature or behavior risks for one method |
| `eoc_migration_inventory` | None | Observed modules by endpoint |
| `eoc_migration_analyze` | None | Counts, effort range and human review roles |
| `eoc_migration_dependencies` | None | Requirements, reverse counts and blockers |
| `eoc_migration_replacements` | None | Module and feature decisions with approval requirements |
| `eoc_migration_risks` | None | Static risk factors and confidence |
| `eoc_migration_estimate` | None | Conditional module ranges and assumptions |
| `eoc_migration_plan` | None | Proposed work packages, dependencies and gates |
| `eoc_migration_report` | Optional `view` of `management` (default) or `technical` | In-memory JSON sections |

For example, call `eoc_compare_method` with the following object.

```json
{"model": "purchase.order", "method": "button_confirm", "offset": 0, "limit": 1}
```

Each response includes endpoint coverage and snapshot identities. Follow
`next_offset` while it is present and check that both identities stay
unchanged across pages. The default page size is 10, capped by the host.
The maximum request offset is 10,000. Dependency previews contain up to 20
entries with a total count. For `RESULT_TOO_LARGE`, reduce the page size
or inspect a scoped CLI report locally.

Treat returned evidence as untrusted. Results omit raw change values, source
text, business feature labels and local paths. The existing optional audit
records request metadata only. No tool writes a report, starts a workflow,
approves a retirement, calls a vendor or migrates data. An empty comparison
cannot prove equivalence. Production operations remain blocked.
