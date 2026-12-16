# Native Codex pilot for ten validation pairs

This is a single-pass engineering study of execution and resource usage.
The [operator package](../benchmarks/nativepilot/README.md) uses the task
identities, order, starter bytes and public source pins from the
[frozen experiment](phase-12a.md). It leaves the participant wheel and
offline CLI untouched. Neither package installation nor offline validation
initiates a model call.

## Study design

| Choice | Setting |
| --- | --- |
| Sample | Seed 42, 10 validation tasks, one cold attempt per arm, serial alternating BA and AB |
| Standard Codex (A) | Built-in CLI tools and system skills in an empty project profile |
| Codex + EOC (B) | The same CLI with a verified 0.2.0a4 installation, generated project instructions, roles, skills and a local read-only MCP server |
| Provider | Native ChatGPT login on a reviewed macOS arm64 host, CLI 0.166.0, `gpt-6-luna`, low reasoning, fallback disabled |
| Inputs | Identical visible task, starter, source subset and English task instructions within a pair |
| Environment | Separate private homes, worktrees and ephemeral threads. No prior attempts or shared project memory |
| Resources | Same per-task time, storage and tool ceilings. One external turn, zero operator retries and zero interventions |
| Usage | Uniform 300,000 reported input plus output tokens per attempt. Record any crossing of the original task estimate |
| Endpoints | Execution status, static intake and observed resource use. Correctness, billing and relative quality remain unknown |

The usage override allows repeated context during tool calls. It changes
the design digest. Compare the saved schedule with the original estimates.
Do not cite these results as the default-budget experiment. The visible
task stays frozen, including its original budget metadata. A CLI turn may
contain multiple model requests and internal retries. The selected model ID
cannot establish an immutable backend snapshot. The study offers EOC
resources without requiring a particular skill or tool call. A registered
tool does not prove its use.

## Before running

Use a trusted operator checkout and the matching installation and source
archives from the private Phase 12B.0 guide. Obtain explicit authorization for this exact
subscription-backed pilot. Verify the profile, limits, source pins and
scope before starting. No API key, model catalog copy, account export,
Docker daemon or customer database is needed. The operator must have
sufficient included usage. The controller requires ordinary access and an
account without available credits. It stops dispatch at 99% reported usage
in either window. Other activity on the account can change these readings.

The following checks use offline fixtures and perform no native dispatch.

```sh
python3 -B -m eoc benchmark validate
python3 -B -m unittest discover -s tests -p 'test_nativepilot*.py' -q
```

The next command starts real work. Use absolute paths and a new output
directory on a private local volume outside the checkout and source trees.
Keep operator files off participant search paths. Use an owner-only parent.

```sh
umask 077
python3 -B -m benchmarks.nativepilot.run --authorize-pilot \
  --codex "$CODEX_BINARY" --treatment "$KIT" --sources "$ARCHIVES" \
  --output "$PRIVATE/study"
```

An existing directory cannot be reused. Keep every partial dispatch.
Exit 0 requires all 20 completed responses. Exit 3 indicates incomplete
execution. A nonzero host or controller error requires an operator audit
before continuing. Never replace a disappointing result.

## Host and accounting boundaries

The CLI must reach its provider. The selected permission profile disables
participant network access, denies access to operator and other session
directories, permits only the selected input subset and enables output in
the current workspace and private temporary directory. Local tools run under
the CLI permission profile. The B MCP server uses an independently verified
offline kit. Its connectors are empty. A pre-authentication sandbox probe
checks read denial, input immutability, a local write and a denied socket.
The native server resolves a temporary link to the existing owner's file
login. The controller never parses or copies credential content. The link is
removed during teardown. Keep the host and local CLI trusted. The checks
sample the named policy and do not establish OS-level isolation against
every possible program, a compromised CLI or an abrupt machine shutdown.

Setup includes local provisioning, host inventory and thread startup.
Elapsed time covers dispatch through terminal observation or a stop. It
excludes reporting and teardown. Tool counts are unique reported items.
One shell item can perform multiple actions. A nonzero shell exit can be
an expected negative lookup. Cached input and reasoning output are subsets.
The controller checks usage on reported updates and samples workspace size
and elapsed time. This can observe excess after it occurs. A local interrupt
request and process-group shutdown cannot certify remote cancellation or
an exact provider-side spending limit. Preserve the last observed usage
on interruption. Unreported usage is unavailable.

The final response and changed text files stay in private JSON. No command
logs, hidden reasoning, raw provider events or credential data belong in
reports. Treat proposals as untrusted. Keep randomized review packets
separate from the key and the execution log. Follow the [intake procedure](phase-nativepilot-review.md)
and [paired analysis guide](phase-nativepilot-analysis.md). The prior
27 Phase 12B.1 reference probes tested the fixtures alone. Independent
reviewers, submission-specific collectors and a separately registered
protocol remain prerequisites for formal grading.

## Offline reconciliation

After the controller has closed, run the following command in the same
authorized operator checkout. Use a new, private output directory.

```sh
python3 -B -m benchmarks.nativepilot.audit "$PRIVATE/study" "$PRIVATE/verified"
```

The auditor checks the design, ordering, host inventory, paired inputs,
unique session digests, observations, answer hashes and the recomputed
analysis. The B skill and role counts must agree with both the setup plan
and the catalog entries applicable to the assigned series and edition.
The audit flags gaps larger than ten seconds between wall time and recorded
setup plus execution. Teardown, clock changes and sleep can contribute.
Keep the original measurements and investigate flagged sessions before
drawing any timing conclusions. It writes a summary, CSV and separate
`packets` and `keys` directories.
Never circulate the complete output. Screen every packet before release.
Exit 3 preserves partial observations. A digest verifies agreement with
retained bytes. It cannot identify their author or prove an omitted event.
