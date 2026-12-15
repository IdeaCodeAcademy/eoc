# Managed local installations

Use a reviewed checkout or a trusted extracted **installation bundle**. A wheel, a repository snapshot and a managed installation are different artifacts. A plain pip installation supports `eoc` and `python -m eoc`. Its owning package manager handles removal. Only the EOC bootstrap creates a managed root with generation history. The CLI never searches public releases.

## Install and inspect

These POSIX commands run from the checkout or the extracted bundle. Use a new dedicated private directory. On a fresh machine the installer needs Python 3.11 or newer with `venv` and `ensurepip`. Set `EOC_PYTHON` to the absolute interpreter path to choose a particular build.

```sh
ROOT="$HOME/EOC local"
./install.sh --help
./install.sh --install-root "$ROOT" --profile developer --dry-run
./install.sh --install-root "$ROOT" --profile developer --non-interactive --shell
"$ROOT/bin/eoc" version
"$ROOT/bin/eoc" doctor --offline --json
"$ROOT/bin/eoc" update --check
```

Use `sh install.sh` when extraction did not preserve the executable bit. In a release, `python3 -I -B bootstrap.py` runs the same installer. In a checkout the script runs [the lifecycle module](../eoc/installer.py) and builds a temporary local release with [the release builder](../scripts/build_release.py). A checkout preview writes temporary build files only. It leaves the destination unchanged.

| Selection | Behavior |
| --- | --- |
| `--scope user` | Default. macOS uses `~/Library/Application Support/EOC`. Linux uses `$XDG_DATA_HOME/eoc` or `~/.local/share/eoc`. |
| `--scope project --project "$PROJECT"` | Dedicated application under `$PROJECT/.eoc/toolkit`. Project initialization is a separate operation. |
| `--scope venv --install-root "$ROOT"` | Dedicated managed virtual environment under a chosen root. Without the root override, this uses `.venv-eoc` in the current directory. |
| `--scope editable --source "$CHECKOUT"` | Contributor installation using the local PEP 660 backend. Launch from the reviewed EOC checkout and use source control for changes. This profile does not support managed version switching. |
| `--from "$BUNDLE"` | Select a local release directory, manifest or ZIP with a single release root. No download occurs. |
| `--profile custom --components source,skills` | Select registered components in addition to core. No profile grants a project permission. |

A managed root owns its isolated Python environments. It never installs into system Python. The shell entry tests local interpreters. A command collision on PATH blocks installation unless `--allow-command-conflict` is explicitly selected. The existing executable is preserved. A different executable already at the destination is always a conflict. Use an absolute launcher path or opt in to PATH integration for the current shell with `export PATH="$ROOT/bin:$PATH"`. The `--shell` report prints a proposed PATH command and never edits startup files.

### Optional MCP dependencies

`developer` uses no third-party dependencies by default. For `full`, provide a reviewed, compatible local wheelhouse containing the versions pinned in the bundle’s `requirements.txt`. Match the intended interpreter, ABI, CPU and platform. Dependency downloads and trust checks belong to the preparation stage. This installer passes `--no-index` to pip, accepts exact package pins only and uses binary wheels for the optional dependency set. An external wheelhouse has a separate trust boundary.

```sh
./install.sh --install-root "$ROOT-full" --profile full --wheelhouse "$WHEELS" --offline
"$ROOT-full/bin/eoc" mcp doctor
"$ROOT-full/bin/eoc" mcp test --transport stdio
```

`--without-mcp` omits the SDK explicitly. `--with-mcp` opts in to SDK installation on another profile. Presence of the SDK does not enable a peer, grant writes or authorize production activity. A missing wheelhouse is a blocking prerequisite when requested. No dependency fallback to an online registry is attempted.

## Trust and integrity

[Python virtual environments](https://docs.python.org/3/library/venv.html) can contain absolute paths. Build each environment in its final unique directory and keep the root in place. [pip local installation](https://pip.pypa.io/en/stable/topics/local-project-installs/) and [local package selection](https://pip.pypa.io/en/stable/cli/pip_install/) use a reviewed local wheel or a specifically authorized editable checkout.

Before executing a downloaded bootstrap, verify the archive with an independently trusted digest or obtain it through a trusted channel. A trusted existing bootstrap can check a supplied `--manifest-sha256` pin. It verifies tracked files, wheel metadata, archive member paths, package inventory and resource hashes. An attacker controlling both a file and its checksum can replace both. No signing identity or signature is supplied. A future verifier must load its pinned keys outside the bundle, authenticate the exact manifest bytes, check key expiry, allowed product and revocation, and then validate the file inventory before executing any bundled code.

A private `installation.json` records a stable ID, selected profile and components, root, version, scope, interpreter, platform, CPU, schema versions, launcher digest, timestamps and generation history. Each immutable generation retains its local wheel, file digests, resource hashes, directory list, dependency choices and configuration snapshot. This JSON includes local paths. Keep it private. The state digest detects accidental local edits. It cannot authenticate an administrator or protect against a malicious process with the same OS identity.

## Upgrade and roll back

Use two reviewed releases of the same schema family. Set `NEXT` to the path of a different local release and `PREVIOUS_VERSION` to the installed product version. For an SDK-enabled installation pass `--wheelhouse "$WHEELS"` to each update using a new bundle.

```sh
"$ROOT/bin/eoc" update --check --from "$NEXT"
"$ROOT/bin/eoc" update --dry-run --from "$NEXT"
"$ROOT/bin/eoc" update --from "$NEXT" --non-interactive
"$ROOT/bin/eoc" rollback --list
"$ROOT/bin/eoc" rollback --dry-run --to "$PREVIOUS_VERSION"
"$ROOT/bin/eoc" rollback --to "$PREVIOUS_VERSION"
```

`update --check` without a selected bundle reports local state and unknown availability. `--version VERSION` constrains a supplied release or reactivates a retained version. `EOC_RELEASE` optionally selects a local candidate for the caller. No product update changes an Odoo source pin. This initial release requires exact equality of the configuration, project, memory, workflow, index and installation schema versions. No database migration is required or attempted.

One POSIX advisory lock serializes changes. Activation follows staging, package and dependency checks and an offline doctor run. Atomic replacement of `installation.json` switches the stable launcher to a complete generation. Prior configuration stays in the retained generation record. Rollback checks the target inventory, version and health again. Odoo projects, memory, history, audit files and user-created resources live outside these generations.

A cancellation or failed health check before activation leaves the previous pointer in place. After an abrupt process kill, inspect `installation.json` and run `rollback --list` or a new preview from a trusted bootstrap. A generation directory absent from the manifest has no execution authority. It can remain after an OS crash. Preserve such directories for operator inspection and avoid deleting unrecognized files. If the very first launcher write was interrupted, run repair from a trusted bootstrap. On incompatible schema versions, preserve newer data, keep the compatible application, back up the affected stores and obtain an explicitly reviewed migration plan. Never restore older database files over new evidence to force a rollback.

## Repair and removal

```sh
"$ROOT/bin/eoc" repair --dry-run
"$ROOT/bin/eoc" repair
"$ROOT/bin/eoc" uninstall --dry-run
# Run only when removal is intended
"$ROOT/bin/eoc" uninstall --yes
```

When the launcher is missing, use `python3 -I -B bootstrap.py repair --install-root "$ROOT"` from a trusted independent release. Repair can reconstruct a missing launcher or missing package resources matching the original cached wheel. Edited files, additional files in a managed environment or an invalid receipt require manual review. For an incomplete Python environment, create a fresh root and recover only after independent verification. Do not change recorded hashes to bypass a conflict.

Application uninstall removes tracked files and the stable launcher, leaving unrelated files alone. Project detach is separate. To retire private data, first identify the specific project, obtain explicit data-removal approval, take a verified backup and review retention requirements. Dispose of approved stores individually under the organization's data policy. There is no recursive project cleanup switch. Ordinary repair and uninstall never remove customer source, memory or workflows.

The installer emits a JSON report by default. `--quiet` suppresses successful output and `--verbose` formats the report. Exit 0 means the selected action or preview completed, 1 means a filesystem or input failure, 2 indicates invalid arguments, 3 indicates a policy conflict or prerequisite, and 130 indicates a user interruption. The PowerShell entry is unverified. Native Windows activation is blocked because the current lifecycle lock requires POSIX. No Windows execution result is claimed.
