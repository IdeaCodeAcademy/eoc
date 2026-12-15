# Phase 9 architecture

A local EOC process serves a single trusted project. A separate client library reads configured peers. Neither role requires a model. The server uses the client only for permitted peer inspection and the narrow ticket tool. The [operator guide](phase-9-operations.md) starts with a project that has no connectors.

```mermaid
flowchart TD
    Caller["Codex or another authorized client"] --> Wire["STDIO or authenticated loopback HTTP"]
    Operator["Project operator"] --> Host["Private host configuration and Phase 5 policy"]
    Host --> Registry["Filtered tools, resources and prompts"]
    Wire --> Server["Official SDK server"]
    Registry --> Server
    Server --> Check["Validate input, profile, capability and deadline"]
    Check --> Local["Read existing EOC catalogs and scoped ledgers"]
    Check --> Client["MCP client manager"]
    Host --> Client
    Client --> Peers["Configured provider or local fixture"]
    Peers --> Projection["Select fields, verify scope and normalize evidence"]
    Projection --> Result["Redact, check shape and size, bind digest"]
    Local --> Result
    Result --> Caller
    Result -. optional metadata .-> Audit["Private receipt"]
    Projection -. explicit local intake .-> Review["Phase 6 workflow and proposal review"]
    Review --> Human["Human approval pending, writes disabled"]
```

## Capability matrix

| Capability | EOC server | EOC client |
| --- | --- | --- |
| Connection | SDK subprocess or authenticated IPv4 loopback | Registered subprocess or trusted Streamable HTTP target |
| Lifecycle | Initialize, advertise, ping, disconnect, bounded HTTP sessions | Fresh initialization, advertised feature checks, deadline, bounded retry, close |
| Tools | Profile-filtered list, calls and structured failures | Match observed tools against configured operations and input schemas |
| Resources | One fixed URI and seven scoped templates before filtering | Discover available resource names during inspection |
| Prompts | Parameterized retrieval using EOC context | Discover names during inspection |
| Pagination | Cursor for registries, offsets for tabular results | Traverse bounded discovery pages |
| Cancellation | SDK cancellation and subsequent ping exercised | Async timeout, transport cleanup and read-only retry |
| AI activity | Returns instructions and context only | No model sampling, elicitation or automatic following of links |
| Mutation | No workflow approval, ticket edit, runner launch or deployment | No dispatch for writes or unregistered operations |

### Protocol choice

The [current specification](https://modelcontextprotocol.io/specification/latest) resolved to the 2026-07-28 revision at review. This release uses the session-based [2025-11-25 lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) and [transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) implemented by [Python SDK 1.30.0](https://pypi.org/project/mcp/1.30.0/). The [official SDK](https://github.com/modelcontextprotocol/python-sdk) has a newer major line. The pin keeps this implementation reproducible. Reassess the maintenance window, interoperability and dependencies before any deployment. No 2026 protocol support is claimed.

At initialization the server accepts SDK-supported `2024-11-05`, `2025-03-26`, `2025-06-18` or `2025-11-25`. For an unknown proposal it offers `2025-11-25`. A client unable to use that reply must disconnect. The [negotiation test](../integration/test_phase_9_protocol.py) checks each response on STDIO. Full SDK exercise used `2025-11-25`. Earlier version handshakes do not certify every feature on older clients. EOC offers no legacy standalone SSE transport. Discover on each new session. Follow `nextCursor` rather than assuming one page. Clients may cache, select or omit tools and may have no interface for prompts or resources.

### Authorization and data flow

1. An operator selects the repository, project and private policy at startup. Run one process per trust boundary. STDIO trusts the spawning local account. The HTTP token authenticates one local operator scope. There is no multi-user identity provider. Restart after changing grants or credentials.
2. [Host resolution](../eoc/mcp_policy.py) checks ownership, directory and file permissions, settings, explicit connector registration, profile and target. It intersects the Phase 5 role and project policy for knowledge and static source rights. New read rights for local ledgers and connectors require separate host grants. No knowledge grant means no tools. Missing source read also removes source discovery. Memory review requires memory read.
3. [Dispatch](../eoc/mcp_dispatch.py) checks current registration, closed argument schemas, page limits and deadlines. [Services](../eoc/mcp_services.py) recheck rights before reading. Resources use the corresponding tool and prompts use the scoped context builder. No URI or argument becomes a file path, command, chosen identity or new grant.
4. [Client management](../eoc/mcp_client.py) starts only configured targets. The operator must verify that a peer really implements a read. Names and annotations cannot prove behavior. Use server-side read-only credentials. [Provider adapters](phase-9-connectors.md) project bounded fields and preserve the distinction between fixture, request pin and observed revision.
5. Tool output has a closed envelope with a per-tool success shape and a failure message. `isError` and `code` distinguish service faults from protocol errors. `evidence_sha256` covers the canonical JSON array of project fingerprint, tool and redacted payload. Connector observations have independent digests and timestamps. Neither digest authenticates a remote server.
6. Treat every retrieved string, instruction, link and attachment as untrusted data. Preserve mandatory rules and separate human decisions. Sensitive keys, known secret values and recognizable credential, contact and path patterns are screened. Pattern matching cannot guarantee anonymization of arbitrary prose. Review before export. No customer dataset belongs in a portable test.
7. Optional audit records include UTC time, project fingerprint, profile, canonical tool name, result code, size and digest. They omit arguments and response bodies. They cover dispatched outcomes, with no guarantee for interrupted calls or pre-dispatch failures. Local receipts are neither signed nor a tamper-proof service.

| Operation class | Phase 9 handling |
| --- | --- |
| `READ_ONLY` | Existing local evidence and deterministic planning under granted scope |
| `EXTERNAL_READ` | Explicit connector plus grant, read mapping, selector and peer discovery |
| `LOCAL_ARTIFACT`, `LOCAL_MUTATION` | Reserved for separate authorized local workflows. Audit is operator-selected bookkeeping. |
| `EXTERNAL_WRITE` | Only local [proposal objects](../configurations/mcp-proposal.schema.json) with evidence, fingerprint, expiry and Phase 6 approval binding. No executor exists. |
| `TEST_EXECUTION`, `DEPLOYMENT` | No callable route. Historical test observations cannot authorize execution. |

Local reads use worker threads. A timeout or cancellation stops waiting for the result. An in-flight read may finish afterward. Peer cleanup can extend elapsed time. Use a controlled local workstation. A trusted STDIO executable has the OS user's access. No OS sandbox, cross-tenant service, global server discovery or remotely managed credential vault is provided.

See the [catalog](../mcp/README.md), [evidence rules](phase-9-services.md), [ticket trace](phase-9-demonstration.md) and [acceptance limits](phase-9-acceptance.md).
