# EOC development release and recovery

Phase 11B uses the local alpha **0.2.0a1**. Production release remains
BLOCKED. The identity describes the EOC Python application. Odoo source and
target series are independent. Application activation never upgrades an Odoo
database or modifies a customer repository.

## Verify identity

The canonical release is `project.version` in `pyproject.toml`. The source CLI
reads that table. A wheel installation reads the corresponding Python
distribution metadata. The scaffold in `eoc.yaml` and its strict schema mirror
the canonical value. Validation and packaging reject mismatched copies.
The builder records the same identity in the wheel and source archive names,
package headers, resource inventory, manifest and SBOM. The MCP server uses
the package identity too. The test builder can create isolated historical
version fixtures marked `test_only`. Never distribute these as real builds.

Supported EOC versions use three nonnegative integer components and an
optional `aN`, `bN` or `rcN` suffix with an integer release number. For the
same numeric release, alpha precedes beta, release candidate, then final.
Numeric suffixes are ordered numerically. `--requires-eoc` accepts comma-separated
bounds using `>=`, `>`, `<=`, `<` or `==`. These constraints compare release
keys directly. A project requiring `>=0.2.0` rejects this alpha. The standard
`>=0.1.0,<1.0.0` compatibility window includes it. Keep the existing project
constraint unless the project owner reviews a change.

## Clean local installation

Verify the bundle against a trusted digest before executing its contents.
The alpha is unsigned. Extract into a dedicated directory. The commands
below use a POSIX system and Python 3.11+ with venv and ensurepip. The
developer profile uses no additional Python packages or model credentials.

```sh
APP="$HOME/.local/share/eoc-0.2.0a1"
sh ./install.sh --install-root "$APP" --profile developer --dry-run
sh ./install.sh --install-root "$APP" --profile developer --non-interactive
"$APP/bin/eoc" version
"$APP/bin/eoc" doctor --offline
"$APP/bin/eoc" versions validate
```

## Upgrade an existing managed EOC root

Phase 10 and 11A both used 0.1.0. Identify the previous generation by both
version and wheel SHA-256. Verify the original launcher and managed receipt.
Keep independent backups of project files and private state. Handle an
editable installation using its reviewed checkout. A plain pip installation
belongs to its environment's package manager.

Run these commands **from the new extracted bundle**. Set `APP` to the
existing managed application root. The original 0.1.0 updater recognizes only
numeric releases, so this first alpha activation needs the new bootstrap.
For an installation with MCP dependencies, also pass `--wheelhouse "$WHEELS"`
using a trusted offline wheel set for the chosen interpreter and platform.

```sh
"$APP/bin/eoc" version
sh ./install.sh update --install-root "$APP" --from . --check
sh ./install.sh update --install-root "$APP" --from . --non-interactive
"$APP/bin/eoc" version
"$APP/bin/eoc" doctor --offline
"$APP/bin/eoc" rollback --list
```

The installer checks ownership, integrity and schema compatibility. It stages
the new interpreter in a private generation, validates it and switches the
receipt atomically while holding the activation lock. It rejects an unreviewed
same-version replacement, an external downgrade or incompatible schema.
An interrupted staging operation leaves the previous generation active.
Do not replace user-edited files to bypass a failed integrity check.

## Roll back the EOC application

For an authorized local rollback, select the retained compatible generation.
Inspect the preview and the version list before switching. A rollback keeps
the stable launcher, installation identity and older application environment.
It does not restore a backup or reverse changes made to project data.

```sh
"$APP/bin/eoc" rollback --to 0.1.0 --dry-run
"$APP/bin/eoc" rollback --to 0.1.0 --non-interactive
"$APP/bin/eoc" version
"$APP/bin/eoc" doctor --offline
```

## Reproduce the operator check

From a reviewed EOC repository, set `PREVIOUS` and `CURRENT` to the two
trusted extracted release directories. The script uses a new temporary
installation and fictional project, checks version and package digests,
exercises previews, activation and rollback, then verifies project bytes and
removes only the disposable installation. It requires no customer data.

```sh
python3 -B scripts/demonstrate_phase_11b_update.py \
  --previous "$PREVIOUS" --current "$CURRENT"
```

The rehearsal exercises EOC's local developer profile only. A successful
application rollback supplies no evidence for database recovery, production
admission or an Odoo migration.
