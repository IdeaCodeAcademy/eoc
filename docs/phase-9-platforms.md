# Codex and ChatGPT

Reviewed on 2026-12-15. Both platforms can use manual context. Verify the active account, client version and workspace controls before requesting an integration.

## Local Codex

The [Codex MCP guide](https://developers.openai.com/codex/mcp/) and [configuration reference](https://developers.openai.com/codex/config-reference/) describe local STDIO servers, Streamable HTTP, environment-based authorization, tool filtering and timeouts. The reproducible example uses STDIO. A client-side tool list only narrows the server's grants.

1. Prepare the [isolated SDK environment](phase-9-operations.md). Select an authorized project. Review [the four-tool TOML example](../examples/phase-9-connectors/codex.toml.example), replacing the interpreter, working directory and project with absolute paths.
2. Use a trusted project-local `.codex/config.toml` or an isolated `CODEX_HOME`. Do not overwrite global settings. Keep credentials and private host policy outside version control. A trusted working directory is required for project configuration.
3. Check `codex mcp list --json` locally. A listed process definition alone is insufficient evidence of initialization. In a new client session inspect available tools, then request a scoped read. For example, ask Codex to use `eoc_knowledge_search` with `{"query":"purchase approval","limit":2}` and report matching IDs.
4. In an authorized synthetic environment, run the following probe. It generates a temporary project with a private source index, one reviewed synthetic memory, a saved quality report and a seven-tool operator allowlist. It deletes the workspace after checking the observations.

```sh
python -B scripts/check_codex_mcp.py
# Only for an explicitly authorized native turn with existing authentication
python -B scripts/check_codex_mcp.py --native
```

The first command validates configuration and invokes tools through an independent SDK client. Only the second asks a hosted model to call them. The native command uses ephemeral read-only `codex exec`, ignores user configuration for the run and disables shell, apps and web search. It uses existing client authentication, with no credential export into the project. A hosted turn can consume account quota. No model account is needed for ordinary EOC use.

| Check | Recorded result |
| --- | --- |
| Isolated configuration | PASS, `codex-cli 0.166.0` reported the enabled server |
| SDK protocol | PASS, initialized `2025-11-25` and verified seven nonempty reads |
| Native discovery | PASS, observed completed native MCP events identifying this server |
| Model invocation | PASS, seven completed tool events matched seven successful server receipts and zero command executions |

The [receipt](../evaluations/phase-9-codex.json) records knowledge, purchase model, skill, agent, memory, context and quality reads. The [probe](../scripts/check_codex_mcp.py) checks both event and audit names. It retains no raw model transcript. This is local interoperability with synthetic inputs. No live company data was used. Native prompt picking and resource browsing were not tested. Use the tool path or manual fallback if those surfaces are absent.

## Hosted ChatGPT preparation

**NOT RUN.** No hosted server, OAuth client, tunnel, workspace registration or publication was created. A local loopback probe verifies a protocol endpoint on this machine. ChatGPT cannot use this check as a hosted connection.

- The [workspace administration guide](https://help.openai.com/en/articles/12584461-developer-mode-and-full-mcp-connectors-in-chatgpt-beta) describes full custom MCP access on the web for Business and Enterprise/Edu. Business owners or administrators manage custom servers. Enterprise/Edu can delegate creation and testing through role permissions. Workspace publication is an administrator or owner decision. Check account eligibility and the current Plugins interface. The documented direct add flow uses a server-specific risk acknowledgement.
- The [connection guide](https://developers.openai.com/apps-sdk/deploy/connect-chatgpt/) requires a reachable public HTTPS endpoint or a separately authorized Secure MCP Tunnel for private access. The proposed transport is Streamable HTTP. A local subprocess is insufficient. No such connectivity is authorized for Phase 9.
- The [developer guide](https://platform.openai.com/docs/guides/developer-mode) describes OAuth, mixed authentication and public connections where available. For private EOC data require a separately reviewed identity layer, per-user project grants, audience checks, expiry and revocation. Check discovery and refresh-token support. The local static test bearer does not provide those controls.
- For future review only, use the [worksheet](../examples/phase-9-connectors/chatgpt-review.example.json) to compare the intended server, authentication and exposed read tools with the approved configuration. It is not an import format. Use the custom MCP server option in Plugins, review the warning, inspect discovered tools and keep access private pending review. Refresh metadata after approved changes. Publication and refresh permissions can differ.
- Clients may retain a tool snapshot. Review names, arguments, annotations and effective scope. Require an observed call before claiming success. Support for displaying EOC prompt lists and resource templates is unverified in hosted ChatGPT. Use tool equivalents. Client confirmations and read-only hints cannot substitute for server checks or Phase 6 approvals.

### Manual fallback

Run the following locally. Review the packet for scope, confidentiality and freshness before sharing an approved excerpt in a separate ChatGPT project or other authorized session.

```sh
python -B -m eoc context build --task discovery --query "purchase approval" --version 20.0 --edition community --budget 8000
```

Keep private memory, raw connectors, local paths, Enterprise bodies and credentials out of the handoff. Record the response as an unverified recommendation until checked against current evidence.
