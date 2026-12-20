# Phase 11C.1 readiness profiles

[The repository evaluator](../scripts/phase_11c1_readiness.py) assesses one
reviewed candidate and its complete, ordered stability cohort offline. It
starts no services, changes no release state and grants no access, deployment
or phase transition authority. Report each profile's result separately.

| Profile | Required evidence beyond the preceding profile |
| --- | --- |
| `COMMUNITY_LOCAL_ALPHA` | Clean package lint, offline regressions, core installation, documented limitations and the complete five-series Community runtime and browser matrix |
| `COMMUNITY_CROSS_PLATFORM` | Reviewed native host, installation and rollback evidence per target |
| `ENTERPRISE_READY` | Authorized Enterprise source, Enterprise runtime evidence and relevant business workflow validation |
| `PRODUCTION_READY` | Release integrity, authenticity, production recovery, required approvals, required integrations and clearance of critical findings |

An unmet prerequisite blocks each dependent profile. Missing Enterprise
authorization has no effect on either Community result. A release checksum
alone cannot establish publisher authenticity. Existing production blockers
remain open until separately reviewed and cleared.

## Evaluate a candidate

Use the complete JSON output from the authorized `runtime validate` command
with `--browser --stability`. Keep evidence private and use a new report
filename. The following command only reads the chosen evidence.

```sh
python3 -I -B scripts/phase_11c1_readiness.py \
  --matrix matrix.json --evidence review.json --output readiness.json
```

Repeat `--matrix` in execution order for multiple validation outputs. Each
must include its overall `status` and complete `runs` array. Retain each
attempt, including unsuccessful attempts. Fix the candidate and select its
cohort before execution. Preserve preceding investigations and unsuccessful
cohorts in the acceptance history. Never trim a cohort to a passing suffix.
The evaluator cannot discover an omitted file. Check the submitted inputs
against the independent run ledger before using the result.

The JSON output records SHA-256 digests for the exact input files, each
profile's `status` and `checks`, and per-series counts, attempt outcomes,
fresh databases and consecutive successes. An exit of 0 means a report was
produced. Inspect `profiles` to determine readiness. Invalid input or an
unavailable output path exits 2. The evaluator refuses duplicate JSON keys,
existing output files and input files larger than 32 MiB.

## Browser stability CI check

Use `--require-stability` with the same arguments to check the complete
serial Community cohort. Supply an empty JSON object as the review file
when no independent human evidence is available. The top-level `stability`
field combines the matrix status, unique run IDs and all five series checks,
including cleanup and browser replay. A missing or nonpassing cohort exits
1 after writing the report. Invalid inputs still exit 2. Without the flag,
report generation retains its usual exit behavior. Stability alone cannot
approve a release or satisfy the independent readiness profiles.

## Review file

The JSON object uses the following keys. Omitted observations become
`NOT_RUN`. A review row contains `status` and, for any `PASS`, the lowercase
64-character `sha256` of the reviewed artifact. A nonpassing row may also
include a digest. Reviewers must verify that the artifact matches the
candidate and supports the claim. The script validates the reference format
and hashes its inputs. It cannot authenticate the reviewer or inspect an
artifact from a digest alone. Keep credentials, private source and customer
data outside the evidence file.

| Key | Review rows |
| --- | --- |
| Top level | `lint`, `offline`, `installation`, `limitations` |
| `platforms` | Each of `macos-arm64`, `macos-intel`, `windows-amd64` and `linux-x86_64` contains `native`, `installation` and `rollback` |
| `enterprise` | `authorization`, `runtime`, `workflows` |
| `production` | `integrity`, `authenticity`, `recovery`, `approvals`, `integrations`, `critical_clear` |

These four native targets define the proposed cross-platform claim.
Keep Linux ARM64 VM, emulation and WSL2 observations separate. Use the
[platform kit procedure](phase-11c1-platform.md) to review actual execution.
An unverified import cannot establish a native result.

For example, this incomplete review records an outstanding permission gap.

```json
{
  "enterprise": {"authorization": {"status": "BLOCKED"}},
  "production": {"authenticity": {"status": "UNVERIFIED"}}
}
```

Allowed observations are `PASS`, `FAIL`, `PARTIAL`, `BLOCKED`, `NOT_RUN` and
`UNVERIFIED`. A failed direct check yields `FAIL`. Missing, blocked or
unverified prerequisites yield `BLOCKED` while retaining the underlying
observations. A mix of `PASS` and `PARTIAL` alone yields `PARTIAL`.

## Runtime checks

| Community series | Minimum consecutive successful iterations | Minimum fresh databases |
| --- | ---: | ---: |
| 16.0 and 20.0, each | 3 | 1 |
| 17.0, 18.0 and 19.0, each | 10 | 2 |

Each run must have a distinct ID and owned database identity, serial
execution, the current product version, exact Community pin and matching
archive, release and loaded module evidence. Check every required stage,
the named addon tests on install and upgrade, preserved records, probe
assertions, cleanup and the three selected transfers into 20.0. Each transfer
must identify a source run in the supplied cohort.

The evaluator replays the [browser checks](../eoc/runtime_browser.py) against
every iteration. It checks dispatch order, save and transition identity,
selected state, independent ORM observations, reload, reopening, permissions,
company isolation, search results and the controlled delay. A repeated
database, reused record within a database, missing iteration, timeout, retry
or contradictory pass evidence prevents promotion. A final passing streak
cannot erase a preceding failure. The counts describe this sample only.

[Offline policy tests](../tests/test_phase_11c1_readiness.py) use synthetic
receipts. Keep their results separate from host and runtime qualification.
