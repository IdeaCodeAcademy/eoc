# EOC 0.2.0a2 platform operations

This development kit is unsigned. Use an independently reviewed, local copy on a private
filesystem. Python 3.11+ with SQLite, venv and ensurepip is required. Use a supported,
patched CPython release. Python packages, profiles, hooks, shell startup files and
global Git configuration on the host are left alone by the installer.

## What is observed

Run `eoc platform detect --json` and `eoc platform doctor --json` from the selected installation.
Detection reports the process OS, architecture, Python, SQLite, launcher and lock mechanism.
A Microsoft kernel string and a Docker marker are hints. They cannot establish WSL generation,
the physical CPU or emulation. Doctor tests prerequisite availability only. Verify actual
startup and resource loading separately with `eoc doctor --offline --json`.

Keep test results tied to the exact wheel digest, CPython version, OS and execution context.
A Linux container on Apple Silicon is a Linux container result. An emulated x86-64 process
cannot qualify a physical x86-64 workstation. CI configuration and mocked Windows APIs count
as preparation and isolated tests. Windows native, Git for Windows, PowerShell execution and
WSL2 qualification require records from those environments. This guide makes no native
Windows or WSL2 runtime claim.

## Windows implementation and remaining checks

The Phase 10 activation path used a POSIX directory descriptor with nonblocking `flock`.
It also assumed `bin/python`, a shell launcher, POSIX permissions and unlinking a running
interpreter. The shared bootstrap and package now select OS-specific behavior.

| Boundary | Behavior and limits |
| --- | --- |
| Lifecycle lock | POSIX retains directory `flock`. Windows creates a new exclusive `.eoc-lifecycle.lock` inside the private root with `O_TEMPORARY` and `O_NOINHERIT`. The last handle close removes the file. Contention, inaccessible files and missing lock support stop writes. Never delete another process's lock. |
| Private storage | Windows checks the owner and access control list using Win32. Only the current user, local SYSTEM and built-in Administrators may have allow entries. Unsupported access entries and missing ACLs fail closed. Use a private local NTFS directory with matching inheritance. POSIX keeps each store's mode and owner checks. |
| Paths | Spaces and Unicode are supported by the implementation. Windows device names, alternate data streams, UNC roots and reparse points are rejected for managed local paths. Prefer a short base directory to leave room for long dependency paths. The installer does not change Windows long-path policy. |
| Activation | A generation uses a copied venv and its own `Scripts\python.exe`. The wrapper verifies the active receipt and uses isolated Python. It does not run an activation script. A closed, flushed temporary file in the same directory replaces each receipt. Review any sharing violation before retrying. |
| Uninstall | Stop EOC, MCP and processes using the target installation first. Use the reviewed external installer or stable launcher. Direct removal from the running generation is blocked on Windows. Only inventoried files are eligible. Unexpected files or modifications halt removal. Locked files can interrupt deletion. Review and retry from the trusted bundle with the original root. |
| Update and rollback | Use a newer independently reviewed local bundle and matching data schemas. Preview with `update --check`. A retained generation can be selected with `rollback --to VERSION`. Rollback switches code and leaves the project's data alone. The POSIX-only Phase 11B bootstrap cannot establish a prior native Windows generation. A native Windows upgrade rehearsal requires two compatible kits. |
| SQLite | Memory, workflow and source stores keep SQLite's own transaction locks. Private files and sidecars are checked. Avoid shared drives, synchronized folders or concurrent access through both WSL and Windows. |
| Git hooks | Explicit project hook management uses Git's shell, including Git for Windows. It writes LF scripts with quoted forward-slash paths, rejects redirected hook directories and preserves user hooks. Windows discovery looks under Program Files for Git. Setup does not install hooks implicitly. Remove managed hooks before replacing an interpreter. |
| Other runners | The POSIX operator lock and controlled Docker runner have separate runtime requirements. A successful platform check grants no runtime or production authority. |

Implementation references are [Python file flags](https://docs.python.org/3/library/os.html#os.O_TEMPORARY),
[Python directory modes](https://docs.python.org/3/library/os.html#os.mkdir),
[Windows file security](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getfilesecurityw)
and [Windows ACL entries](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getace).

## PowerShell project-local rehearsal

Use an empty disposable project. Run these commands from an unpacked, reviewed kit.
Choose the intended Python executable with `EOC_PYTHON` in the current shell if necessary.
The script respects execution policy. A non-ASCII base interpreter path needs a working
console code page switch. For headless use select an ASCII base interpreter path.

```powershell
$kit = (Get-Location).Path
$project = Join-Path $env:LOCALAPPDATA 'EOC Labs\Sample Project'
New-Item -ItemType Directory -Path $project -ErrorAction Stop
$root = Join-Path $project '.eoc\toolkit'
$eoc = Join-Path $root 'bin\eoc.cmd'
& "$kit\install.ps1" install --scope project --project $project --offline --non-interactive --dry-run
& "$kit\install.ps1" install --scope project --project $project --offline --non-interactive
& $eoc platform detect --json
& $eoc platform doctor --json
& $eoc init --project $project --non-interactive --dry-run
& $eoc init --project $project --non-interactive
& $eoc doctor --offline --json
& $eoc repair --dry-run
& $eoc rollback --list
& "$kit\install.ps1" uninstall --install-root $root --dry-run
```

Review each result and stop on errors. Confirm removal only for this disposable root with
`& "$kit\install.ps1" uninstall --install-root $root --yes --non-interactive`. Project files,
private memory and preferences remain in place. No system-wide PATH changes are needed.
WSL2 requires its own Linux Python, private Linux filesystem, POSIX installer and separate kit.

## Independent probe

Run from the source repository using unpacked local kits. The script uses a temporary
home containing Unicode and spaces. Its child commands run from an isolated synthetic
project. It checks release files and wheel identity, CLI startup, initialization, offline
doctor, rules, knowledge, source indexing and discovery, skill and agent selection,
reviewed synthetic memory, workflow rows, repair of one removed managed resource,
uninstall and byte preservation of private state and user preferences.

```sh
python3 -B scripts/validate_phase_11c_platform.py \
  --previous "$REVIEWED_11B_KIT" --current "$REVIEWED_11C_KIT" \
  --wheelhouse "$LOCAL_PLATFORM_WHEELS"
python3 -B -m unittest discover -s tests -p 'test_phase_11c_platform.py'
```

The previous kit is checked against the reviewed Phase 11B wheel digest. Omitting it
reports update and rollback as `NOT_RUN`. This is the initial Windows probe path.
Omitting the optional pinned SDK wheelhouse reports MCP stdio as `NOT_RUN`.
A supplied compatible wheelhouse enables an actual local MCP stdio knowledge call.
A successful JSON result covers only executed checks. A nonzero exit requires investigation.
Run the probe separately per platform and record whether execution was native, in a
container or under emulation. The script performs no network installation and never
executes an Odoo environment.
