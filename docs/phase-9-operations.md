# Local MCP quick start and CLI

Run commands from the checkout root. Python 3.11 or later is required. Existing offline tools and the local registries have no third-party dependency. Use a new virtual environment for the protocol tests. The [MCP extra](../pyproject.toml) pins the direct dependencies. The [tested requirements](../mcp/requirements.txt) also pin their dependency closure across the six observed Python builds.

```sh
python3 -B -m eoc mcp status
python3 -B -m eoc mcp tools list
python3 -m venv .venv-mcp
. .venv-mcp/bin/activate
python -m pip install -r mcp/requirements.txt
python -B -m eoc mcp doctor
python -B -m eoc mcp test --transport stdio
python -B -m eoc mcp test --transport streamable-http
```

Run both probes in a clean checkout without a pinned local transport. Each launches a disposable server, negotiates the protocol, pings it, verifies the filtered tool set, invokes status and knowledge search if available, lists resources and prompts and disconnects. The HTTP probe creates a temporary local token and port. No model, Docker, cloud account or project database is needed. On a host without pip use `uv venv .venv-mcp` and `uv pip install --python .venv-mcp/bin/python -r mcp/requirements.txt`. Keep temporary environments outside any archive.

## Serve a session

A local client can spawn the first command with its standard streams attached. STDIO reserves stdout for newline-delimited protocol traffic. Close stdin to stop. For a controlled HTTP test, run the second command with a unique secret supplied independently to the server and test client. Stop it with Ctrl-C.

```sh
python -B -m eoc mcp serve --transport stdio --project "$PROJECT"
python -B -m eoc mcp serve --transport streamable-http --host 127.0.0.1 --port 8765 --project "$PROJECT"
```

Set `PROJECT` to the authorized local project directory. The HTTP process requires `EOC_MCP_HTTP_TOKEN` with 32–256 visible ASCII characters. Use a secret manager or prefer the automatic probe. An authenticated client must send the matching bearer to `http://127.0.0.1:8765/mcp`. The server requires the exact Host header and accepts no Origin or an exact same-origin value. It rejects other interfaces, queries, paths and unauthenticated requests. HTTP permits 32 sessions with 120-second idle expiry. Do not proxy this development process or share the token across connectors.

## Profiles and policy

Without a policy file, the host defaults to `minimal` with `knowledge_read` and `connector_read` grants, no connectors, no audit and no access to project ledgers. An operator may choose a different launch profile. A private file can pin the transport and profile and narrow CLI limits. MCP arguments cannot change them. Use only an operator-reviewed checkout. Create an owner-controlled `.eoc` directory and owner-only `.eoc/mcp.json` regular file (0600, no links). An existing file must explicitly enable MCP. A disabled policy denies launch. Here is a developer example for an already indexed project.

```json
{
  "schema_version": 1,
  "mcp": {
    "enabled": true,
    "server": {
      "profile": "developer",
      "transport": "stdio",
      "read_only": true,
      "version": "20.0",
      "edition": "community",
      "source_config": "eoc.local.yaml",
      "revision": "3cd2912ec1fd23193316157c1fa0001226b5cda0",
      "capabilities": ["knowledge_read", "source_read", "source_discovery", "quality_read"],
      "timeout": 15,
      "limit": 10,
      "max_bytes": 98304,
      "audit": true
    },
    "connectors": {}
  }
}
```

The [source config](source-engine.md) must exist under the project. A source read never initializes a missing index. Omit source settings and source grants for knowledge-only use. `agent` can bind one applicable role. `capability_policy` can select a project-relative Phase 5 policy. `organization_memory` defaults to false and requires independent Phase 8 sharing approval. Audit creates a private `.eoc/mcp-audit.jsonl` receipt file. Keep it local.

| Profile | Possible operations after grants |
| --- | --- |
| `minimal` | Project status, knowledge search, discovery and context |
| `developer` | Project, knowledge, rules, source, gaps, impact, skills, agents, context, workflow, quality, approved memory |
| `business_analyst` | Project status, knowledge, discovery, gap, skill and role selection, context and allowed ticket |
| `qa` | Project status, quality, test results, review memory, workflow report, rules and context |
| `administration` | Project status, effective capabilities and connector health |
| `custom` | Nonempty `custom_tools` list of exact registered names |

The [service table](phase-9-services.md) lists grants. Source discovery needs both source rights. `workflow_read`, `quality_read`, `test_read`, `memory_read` and `memory_review` are separate. Connector metadata uses `connector_read`. Connection attempts require `external_read` and a configured tool. Administrative CLI list/status checks can read local registration summaries under `connector_read`. Live `inspect` also requires the capabilities tool in the effective profile. Review the [disabled example](../examples/phase-9-connectors/mcp.example.json) and [client guide](phase-9-connectors.md) before enabling any peer.

## Operator commands

Append options to the selected action. `--project` defaults to the current directory. `--profile` accepts the table values. `--transport` selects `stdio` or `streamable-http`. `--timeout` allows 0.05–120 seconds. `--limit` accepts 1–100 and the policy may lower either value. `--read-only` affirms an invariant. `--format json` emits compact JSON, `--format text` indents it and `--explain` expands status or tool metadata. Formatting never changes the wire protocol.

```sh
python -m eoc mcp status --explain
python -m eoc mcp doctor
python -m eoc mcp validate --profile developer
python -m eoc mcp tools list --explain --read-only
python -m eoc mcp resources list
python -m eoc mcp prompts list
python -m eoc mcp connectors list
python -m eoc mcp connectors status --connector github
python -m eoc mcp connectors inspect odoo
python -m eoc mcp connectors inspect github
python -m eoc mcp connectors inspect gitlab
python -m eoc mcp report --format text
```

`status` and `report` describe local configuration and estimated schema size. `validate` checks registrations and performs full Draft 2020-12 schema checks when the pinned SDK is present. `doctor` requires that SDK. Neither makes a live connection. Use `test` for liveness. The inspection commands require explicit peer authorization and fail safely in the default checkout.

## Troubleshooting

- Exit 0 means the requested check completed. Exit 1 covers service failures or timeouts. Exit 2 indicates usage or validation errors. Exit 3 indicates a missing prerequisite or denied grant. Inspect stderr for the safe code.
- For missing tools, compare the [reference catalog](../mcp/README.md) with the filtered list, review the policy, restart and refresh the client. If STDIO fails, check the absolute interpreter, working directory, startup timeout and stdout purity.
- For HTTP 401 verify the bearer without printing it. For 403 verify the loopback host and origin. Use the exact `/mcp` route. The input frame limit is 65,536 bytes, tool arguments 16,384 bytes. Structured result limits default to 98,304 bytes and can be set from 2,048 through 524,288. A tool response also carries a text rendering for clients. Reduce page size or narrow the query on overflow.
- For unavailable or stale evidence consult the [service guide](phase-9-services.md). Keep offline work available when a peer fails. Do not update a revision pin or grant rights to clear a diagnostic.

Run `python -B -m unittest discover -s tests -q` for offline checks, `python -B -m unittest discover -s integration -q` for local SDK sessions and `python -B scripts/evaluate_phase_9.py` for observed scenarios. See [platform tests](phase-9-platforms.md) for the separate native and hosted boundaries.
