# Phase 11C.1 offline platform validation

Each kit contains the reviewed 0.2.0a3 and candidate 0.2.0a4 portable
distributions, an offline lifecycle probe, this guide and a launcher for
one target. The installer uses only the bundled core wheel. No account, key,
Docker daemon, Odoo source, external package index or customer project is
required. Optional MCP transport stays `NOT_RUN` in these kits.

## Prepare a target

Use a private, disposable local directory on a native 64-bit machine. Install
a trusted CPython 3.11–3.14 with venv, ensurepip and SQLite. For Windows use
a short, user-private NTFS temp path, an ASCII base interpreter path, and
Windows PowerShell under the normal execution policy. The project inside the
probe has a Unicode name and spaces. Use an ordinary account without elevated
privileges. Close other installers before running the probe.

Obtain the archive digest separately from a trusted reviewer. On Windows use
`Get-FileHash .\eoc-0.2.0a4-windows-amd64-validation.zip -Algorithm SHA256`.
On Linux use `sha256sum` and on macOS `shasum -a 256`. Review the digest and
kit contents before running any included script. These builds are unsigned.
Extract into an empty folder and run from there. The inner `SHA256SUMS.txt`
covers both releases and all other members. An internal digest cannot
authenticate an untrusted archive.

## Run the kit

These are independent commands for the corresponding target. Use a new file
for each invocation. Omit `-ConfirmNative` or `--confirm-native` for a host
check without installation. That diagnostic returns `BLOCKED` with exit 3.
Confirm native only after checking the physical host and interpreter.
Do not confirm on a container, virtual machine, translated CPU or WSL.

Windows AMD64, in PowerShell

```powershell
.\validate.ps1 -ConfirmNative -OutputFile ..\windows-result.json
Get-Content -Raw ..\windows-result.json | ConvertFrom-Json
```

Linux x86-64, in a POSIX shell

```sh
sh ./validate.sh --confirm-native --output ../linux-result.json
```

Intel Mac, in a POSIX shell

```sh
sh ./validate.sh --confirm-native --output ../intel-result.json
```

For another interpreter set `EOC_PYTHON` to its full trusted path in the
current shell. The PowerShell wrapper otherwise tries `py.exe -3` followed
by `python.exe` when the launcher is absent. The POSIX wrapper uses `python3`.
The wrappers isolate Python imports and do not alter system settings.

## Read results and clean up

The output is a bounded synthetic operations report. Host diagnostics include
the system, machine, Python, SQLite, pointer size and CPU hints. WSL, container
markers and incompatible CPUs block the requested native run. Checks cannot
identify every virtual machine or emulation layer. Execution mode requires
independent operator review in addition to these hints.

| Exit | Expected output | Meaning |
| --- | --- | --- |
| 0 | `status=PASS`, `phase=complete` | All required local checks ran and the temporary folder was removed. |
| 1 | `status=FAIL` | Review the failed phase and cleanup state. Preserve this result before further tests. |
| 2 | Input error or missing prerequisite | Review the console diagnostic. A file may not exist if the driver could not start or the output path was occupied. |
| 3 | `status=BLOCKED`, `phase=host` | Missing confirmation or mismatched environment. No lifecycle claim. |

A successful run reports four filesystem checks, both wheel digests, operating
times and a positive count of preserved project files. It verifies a2 install,
CLI and offline doctor, a3 update, record preservation, repair, rollback to a2
and uninstall. It also verifies source indexing, reviewed synthetic memory,
workflow history and preferences. `qualification=UNVERIFIED` remains even
after a successful run. The receipt is a local, unsigned observation.

The probe creates its own temporary `eoc-` directory. Normal exit removes
only that folder. If interrupted, isolate the worker, identify the exact
temporary directory using its creation time and synthetic project, verify
ownership and close related processes. Retain failed receipts. Delete only
the confirmed disposable directory and extracted kit after review. Never
remove a shared temp tree, a wildcard match, user project or held lock.

## Review a returned JSON file

From a trusted matching source checkout run the following command. Use the
target name `windows-amd64`, `linux-x86_64` or `macos-intel` and the original,
independently reviewed a3 wheel. Do not execute a script sent back with a
result. The importer checks build and probe identities, platform consistency,
positive preservation counts, required operations and cleanup. It emits only
the bounded decision, hashes and version identifiers. It does not activate a
profile, change the dashboard or turn a simulated test into native evidence.

```sh
python3 -I -B scripts/phase_11c1_platform_kit.py inspect \
  --receipt "$RESULT" --target linux-x86_64 --wheel "$WHEEL"
```

## Build reproducible kit contents

From the reviewed source checkout, point the first two flags to the
independently verified, unpacked portable kits. Choose a new output folder.

```sh
python3 -I -B scripts/phase_11c1_platform_kit.py build \
  --previous "$REVIEWED_A2" --current "$REVIEWED_A3" --output "$NEW_FOLDER"
```

Each output ZIP is reopened and compared to its input bytes. Historical wheel
pins prevent accidental substitution. Only release inventory members and
the named validation assets are copied. No build step tests the native OS.

## Windows implementation review

| Boundary | Implementation and verification scope |
| --- | --- |
| Locking | The Windows lifecycle lock uses exclusive creation and delete-on-close. The kit verifies second-writer refusal and reacquisition after release. POSIX uses nonblocking flock. |
| Paths and storage | The private ACL and path checks reject reparse points and unsafe names. The probe uses a Unicode path and spaces. Actual ACL inheritance and sharing behavior remain host-dependent. |
| PowerShell and executable discovery | The probe launches the bundled installer with Windows PowerShell and supplies the trusted base Python executable. It does not change execution policy or user PATH. |
| Activation and replacement | The managed launcher uses the selected generation's copied venv. The kit exercises stable CLI startup and same-directory replacement. |
| SQLite | A competing write transaction must return SQLITE_BUSY. A second transaction must succeed after rollback. The source, memory and workflow databases are separately checked and fingerprinted. |
| Rollback and uninstall | Activation changes the current generation after preview. The stable external launcher permits generation removal. Unexpected files, held locks and private storage requirements still apply. |

## CI inventory

The source repository contains `.github/workflows/eoc-matrix.yml` and
`.gitlab-ci.yml`. Manual dispatch and web pipelines respectively are the only
configured triggers. The offline jobs cover CPython 3.11–3.14, nine structural
checks and synthetic regression tests. Package jobs target Linux AMD64,
Linux ARM64, macOS and Windows. They run `scripts/evaluate_phase_11c.py
--ci-package` to build, install into a fresh venv, invoke the installed CLI,
verify offline doctor and compare packaged coverage and dashboard output.

The protected `runtime` job requests one serial five-series matrix with
browser checks. The independent `browser_stability` job requests repeated
browser checks with `--stability`. GitHub offers separate default-off boolean
inputs. For GitLab web pipelines on protected refs, set `EOC_RUNTIME=true`
or `EOC_BROWSER_STABILITY=true` to expose the corresponding manual job.
Leave both unset for offline and package validation only. An explicitly
selected job requires manual start and its failure blocks that pipeline.
The two jobs share a single disposable runner group within each provider.
Use only a trusted pre-provisioned worker
with local Docker, reviewed cached images, approved Community archives under
`EOC_SOURCES`, the required wheel overlays, Chrome and Playwright. Each job
runs doctor first, writes its own private receipt and leaves review and
disposal of that worker to its owner. No artifact upload or publication is
configured. YAML and shell parsing cannot qualify a provider, runner,
browser, platform or release. Hosted execution remains `NOT_RUN`.
