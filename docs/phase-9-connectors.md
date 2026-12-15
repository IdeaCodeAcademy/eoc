# MCP client and connector guide

The [client manager](../eoc/mcp_client.py) connects to a named, enabled peer. The [provider adapter](../eoc/mcp_connectors.py) constrains its selectors, translates parameter names and normalizes results. Connector registration and local status need only the Python standard library. Network or process connections require the pinned optional SDK. This guide covers reads only. No connector has a Phase 9 write dispatcher.

## Run the local fixtures

From the checkout root in the environment with the MCP extra, run the following checks. The first suite can also run without the SDK. The second uses real MCP negotiation over isolated local processes and a loopback endpoint.

```sh
python -B -m unittest discover -s tests -p test_phase_9_client.py
python -B -m unittest discover -s integration -p test_phase_9_client.py
```

This self-contained example reads a fictional ticket, a synthetic source file and a fictional merge request. It does not use the developer's private configuration.

```python
import asyncio
from eoc.mcp_client import fixture_connectors, inspect_connector, read_connector

async def example():
    peers = fixture_connectors()
    print(await inspect_connector(peers, "odoo"))
    for name, operation, arguments in (
        ("odoo", "ticket", {"ticket_id": "EOC-MCP-DEMO-001"}),
        ("github", "file", {"path": "addons/purchase/__manifest__.py"}),
        ("gitlab", "merge_request", {"number": 8}),
    ):
        result = await read_connector(peers, name, operation, arguments)
        assert result["fixture"] and result["trust"] == "UNTRUSTED_DATA"
        print(name, result["sha256"])

asyncio.run(example())
```

The [fixture server](../scripts/phase_9_fixture_server.py) implements nine read operations per provider, one resource and one prompt. Its methods use a `sample_` prefix. Their existence establishes local interoperability only. Provider-specific names and result shapes must be verified separately.

## Private registration and credentials

Review the [disabled sample](../examples/phase-9-connectors/mcp.example.json) before configuring an authorized project. The project operator owns the `.eoc` directory and the regular, non-linked `.eoc/mcp.json` file with permissions `0600`. Keep this directory out of source control. Never load credentials or client configuration from someone else's checkout. The local operator and OS account are trusted. An enabled STDIO executable has that user's filesystem permissions. The process environment and working directory controls below are not an OS sandbox.

- `mcp.enabled` enables the host. Each `mcp.connectors.NAME.enabled` defaults to false. Administrative inspection of local registrations requires `connector_read`. An actual connection through the EOC CLI or server additionally requires the operator to grant `external_read` for the appropriate profile. The business analyst ticket tool requires an enabled Odoo ticket mapping and a selected ticket ID.
- Configure `type` as `odoo`, `github`, `gitlab` or `generic_mcp`. The host requires `read_only` to be true. Supply logical `mappings` and explicitly list each permitted remote tool in `allowlist`. A mapping alone cannot authorize a tool. Denied targets and unrecognized operations fail before invocation.
- `streamable-http` accepts a trusted HTTPS URL or literal loopback HTTP URL. Userinfo, query strings, fragments, redirects, proxy inheritance and compressed responses are refused. An optional `token_env` names an environment variable containing an already authorized bearer credential. Each connector needs a distinct reference and value. The inbound `EOC_MCP_HTTP_TOKEN` is reserved. No OAuth application is registered, refreshed or prompted for by EOC.
- `stdio` uses an absolute `command` plus a fixed `args` array. Review and pin that executable and all referenced scripts. The process starts in a temporary directory with an isolated home, a minimal path, language settings and the selected credential only. A configured `token_env` is passed as `MCP_ACCESS_TOKEN` unless the operator sets `token_target`, for example `GITHUB_PERSONAL_ACCESS_TOKEN`. Never put tokens in commands, arguments or URLs. The SDK is not used to import other clients’ server lists.
- `timeout` bounds each connection attempt to 0.05–60 seconds, default 8. `retries` allows zero to two retries, default zero. Only timeouts and connection failures retry. Process shutdown can add cleanup time. `limit` defaults to ten entries and accepts 1–100. `max_bytes` defaults to 65,536 and accepts 256–1,048,576. The client also limits each STDIO line or HTTP response stream to 2 MiB and each discovery category to 12 pages and 2 MiB.

Check the local registry first. Run `inspect` only when the target, credential and effective capability have been explicitly authorized.

```sh
python -m eoc mcp connectors list --project "$PROJECT"
python -m eoc mcp connectors status --project "$PROJECT" --connector github
python -m eoc mcp connectors inspect odoo --project "$PROJECT"
```

`CONFIGURED` describes local state. `AVAILABLE` requires a successful initialize exchange and discovery. Each inspection or read opens a fresh connection, negotiates the SDK-supported protocol, filters advertised tools, discovers resource and prompt names on inspection where offered and closes the connection. No resource link, prompt or server instruction is followed automatically. No SDK sampling or client-side action grant is provided. Discovery can show an empty list if the peer offers no authorized compatible tools.

## Provider matrix

| Provider | Logical reads | Host-owned boundary |
| --- | --- | --- |
| Odoo | `server`, `version`, `model`, `fields`, `modules`, `project`, `ticket`, `criteria`, `stages` | Explicit model, project or ticket IDs. Selected columns, record limit, no arbitrary search or HR record method. |
| GitHub | `repository`, `branch`, `commit`, `file`, `compare`, `issue`, `pull_request`, `changed_files`, `ci` | One repository, branch and exact revision. Only approved relative files. |
| GitLab | `project`, `branch`, `commit`, `file`, `issue`, `merge_request`, `diffs`, `pipeline`, `test_report` | Trusted instance, project path including subgroups, branch, revision and file grants. |
| Generic MCP | `metadata`, `status` | Only mapped parameterless metadata operations. Activepieces stays disabled pending an independently reviewed contract. |

Each row describes the adapter vocabulary. The installed server determines the intersection actually available. No client-supplied server URL, command, token, model search domain or revision is accepted. The Python API accepts `{"ticket_id": "..."}`, `{"model": "..."}`, `{"project": "..."}`, `{"number": 1}` for issue or review selectors, `{"path": "..."}` for files, or `{"base": "..."}` for an exact comparison base. Use an empty dictionary for a fixed scope. Only a narrowed subset of these operations is exposed to AI clients by the EOC server.

### Odoo

The [Odoo 20 AI MCP server guide](https://www.odoo.com/documentation/20.0/applications/productivity/ai/mcp_server.html) describes the database's `/mcp` endpoint and authentication through OAuth for approved internal clients or a configured API key. Confirm that the host can use an already authorized bearer credential. Installed applications, permissions and the actual tools advertised for the authenticated user determine what is available. No universal model or ticket schema is assumed. The example has no live tool mapping. A fixture-compatible host can register the following subset after confirming its implementation.

```json
{
  "mappings": {"ticket": "sample_odoo_ticket"},
  "allowlist": ["sample_odoo_ticket"],
  "tickets": ["EOC-MCP-DEMO-001"],
  "fields": {"ticket": ["ticket_id", "title", "description", "acceptance_criteria", "stage"]},
  "limit": 5
}
```

The adapter sends a selected field list and a bounded limit. Metadata can include a model's field names, installed-module evidence and a version. No model metadata proves record access or a company's current settings. Use `compare_odoo(project, result)` on a Phase 3 project and a `model` result. It reports static index state, sampled runtime fields, undeclared names, coverage limits, installation status, permissions and company configuration separately. A missing or stale index does not establish that a feature is absent. Before connecting an HR, Community or Enterprise environment, review the exact ticket and metadata permissions with the operator. Exclude personnel, payroll and unrelated records. If a peer requires dynamic OAuth registration or incompatible tool parameters, leave it disabled.

### GitHub and self-hosted GitLab

The [official GitHub MCP server](https://github.com/github/github-mcp-server) documents `get_file_contents`. The [remote configuration](https://github.com/github/github-mcp-server/blob/main/docs/remote-server.md) supports a read-only toolset. The sample maps owner, repo, path and SHA explicitly. It preserves the public Odoo pin `3cd2912ec1fd23193316157c1fa0001226b5cda0`. Only returned text or an embedded file is used. A download link is insufficient evidence. GitHub permissions depend on the client, server configuration and token scopes.

For a [self-managed GitLab MCP server](https://docs.gitlab.com/user/model_context_protocol/mcp_server/), confirm that the administrator has enabled the endpoint and relevant tool groups. GitLab documents an OAuth token with the MCP scope or a compatible fine-grained token with MCP execute and resource permissions. Check the deployed version. The [GitLab tool catalog](https://docs.gitlab.com/user/model_context_protocol/mcp_server_tools/) lists `get_repository_file`, whose project ID, file path and ref differ from GitHub identifiers. The sample uses the instance's `/api/v4/mcp` endpoint, a fictional group/project and an operator-reviewed commit. Replace its target and pin only after source verification. Unsupported response formats, unavailable report metadata and unadvertised operations fail closed.

Each file result carries a provider, repository, branch, expected pin, path, content digest, retrieval timestamp and evidence class. `revision_evidence` separates an explicitly returned revision from a requested pin. A reported mismatch fails with `STALE_EVIDENCE`. `compare_repository(project, file_result, source_name)` compares the file hash to a current authorized Phase 3 index without importing or modifying files. A matching hash cannot establish trust in the peer or branch alone. Treat file bodies as sensitive. Never ship customer or Enterprise sources in reports.

## Extend a reviewed mapping

1. Register a new name under the private connector map. Initially leave it disabled. Review the endpoint, least-privilege credential, exact read tool and its arguments outside the model request.
2. For a compatible provider, use `mappings` from logical operation to remote tool. Use `parameters` from remote argument name to internal selector name. The sample translates `sha` and `ref` to the same internal `revision`. A restricted `fixed` mapping can supply a read-only method selector. Optional `columns` maps normalized field names to source field names in a flat result.
3. Enable the connector only after review, then inspect the advertised capabilities. The client validates the actual input schema with a local-only reference registry. SDK structured output validation runs when the tool advertises an output schema. EOC then projects bounded fields, redacts credential values and stamps each observation `UNTRUSTED_DATA`. Upstream errors are converted to safe codes. Tool annotations can narrow the admitted set but cannot grant authority.
4. Test a positive read and an out-of-scope selector on synthetic data. For an incompatible provider, add a narrow operation and codec in [the adapter](../eoc/mcp_connectors.py), extend the synthetic peer and tests, and document the evidence shape. Preserve the read-only operation set, pinned targets and no ambient credential inheritance. Do not register a write operation or a workflow trigger. Future branches, draft reviews and ticket updates remain [proposals](../eoc/mcp_proposals.py) only.

## Troubleshooting

| Observed code | Operator action |
| --- | --- |
| `MISSING_CONFIGURATION` | Check the exact SDK version, connector name and presence of the dedicated secret reference. |
| `PERMISSION_DENIED` | Check profile, effective host grants, allowed selectors and endpoint constraints. |
| `UNSUPPORTED_CAPABILITY` | Recheck advertised operations, read-only annotations and the host allowlist. |
| `VALIDATION_FAILED` | Compare field projections, parameter names, structured schemas and fixture identity. |
| `TIMEOUT` or `CONNECTOR_UNAVAILABLE` | Check reachability, peer lifecycle and the bounded retry policy. Offline EOC still works. |
| `RESULT_TOO_LARGE` | Narrow the field list or requested records. |
| `STALE_EVIDENCE` | Reconcile the configured revision and source index with an operator. Never silently move the pin. |
