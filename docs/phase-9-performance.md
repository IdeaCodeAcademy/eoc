# Local MCP performance

[Recorded observations](../evaluations/phase-9-performance.json) cover the
direct services, the local dispatcher and two real client/server transports.
The [benchmark](../scripts/benchmark_phase_9.py) uses the optional MCP SDK.
Run it from the repository root on macOS or Linux in the isolated SDK
environment.

```sh
python -B scripts/benchmark_phase_9.py --count 20 --starts 5
```

A fresh temporary project contains one synthetic purchase module, a Phase 3
static index and one approved Phase 8 lesson from the repository template.
The script initializes a private developer profile for that disposable project.
It uses the bundled EOC catalogs. The addon is never imported. The measured
work excludes fixture creation, scanning, model inference, Docker, remote
services and external network latency.

## How to read the observations

Every latency summary contains the measured sample count, median and
nearest-rank p95 in milliseconds. The script records one warm-up per service
case and excludes it from the summary. Startup uses fresh processes. With
five starts, p95 equals the slowest start. Samples are sequential, fixed
order and subject to concurrent machine load. Repeat the run before using a
tail estimate for a capacity decision.

| JSON field | What the timer covers |
| --- | --- |
| `hardware`, `sdk`, `protocol` | Measured host details, pinned SDK and verified negotiated protocol |
| `direct` | In-process EOC invocation including service authority and input checks |
| `dispatch` | In-process asynchronous MCP dispatcher including validation, response redaction and evidence digest |
| `stdio` | SDK client over local subprocess pipes, including serialization and client processing |
| `streamable-http` | SDK client against the authenticated server on a temporary loopback port |
| `startup` | Process launch until SDK streams are open. The HTTP probe waits for a listening socket |
| `initialize` | SDK initialization through negotiation. STDIO can still be importing server libraries when this timer begins |
| `ready` | Full spawn-to-initialization interval. Compare this value across transports |
| `tools_list` | Local registry and descriptor generation or complete SDK discovery across all pages |
| `project_status` | A small tool dispatch with the current project identity |
| `knowledge_search`, `source_model`, `discover` | Purchase knowledge, model lookup, then combined feature discovery |
| `agents_select` | Selection of a backend role for an ORM task |
| `memory_search`, `context_build` | Retrieval of an approved lesson and assembly of a source- and memory-assisted context |
| `connector_normalization` | Local normalization, filtering and digest of one synthetic Odoo ticket |
| `median_over_dispatch_ms` | Difference between each transport median and the local dispatcher median for the same case |
| `peak_rss_mib` | OS high-water resident set size for the driver and child processes via `getrusage`. Values are separate high-water marks and cannot be summed to obtain concurrent memory usage |
| `schema` | Descriptor counts, compact UTF-8 JSON bytes and estimated context units for the full catalog, measured developer profile and minimal profile |

The benchmark checks for matching tool names and successful responses.
Retrieval cases require nonempty results. Role selection must return a
primary agent. Context assembly must include source evidence and a lesson.
A failed check aborts the measurement.

## Interpreting cost

The full catalog size is a reference calculated from every descriptor.
The active developer profile exposes only authorized tools. A minimal host
can keep just the project, knowledge, discovery and context entry points.
Estimated units use UTF-8 bytes divided by four, rounded up. Actual provider
tokenization, tool selection, caching and wire framing vary.

On a memory-constrained laptop, keep the selected profile small, reuse the
initialized connection for related reads and request source or memory only
when needed. Measure again on representative authorized data. This small
fixture cannot predict large source graphs, high concurrency, remote latency
or production capacity. Median differences include scheduler noise and
client overhead. No performance improvement over a previous release was
measured.
