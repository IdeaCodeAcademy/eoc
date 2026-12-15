# Install EOC locally

Five minutes is a setup target. Times vary by interpreter, machine and the size of your authorized source tree. Start with the extracted portable bundle or a complete source checkout, Python 3.11 or newer with venv and ensurepip, and a trusted local project. Compare the release SHA-256 with an independently obtained digest. This local build is unsigned.

## macOS and Linux

Run these commands from the extracted directory. They select a new private application root and create a disposable project. Choose unused directories. The shell PATH change lasts only for the current session.

```sh
APP="$HOME/.local/share/eoc-demo"
PROJECT="$(mktemp -d)"
./install.sh --install-root "$APP" --profile developer --dry-run
./install.sh --install-root "$APP" --profile developer --non-interactive
export PATH="$APP/bin:$PATH"
eoc version
eoc doctor --offline --json
eoc init --project "$PROJECT" --dry-run
eoc init --project "$PROJECT" --non-interactive
eoc status --project "$PROJECT"
eoc knowledge search "purchase approval"
eoc workflows plan "Review purchase approval" --project "$PROJECT"
```

For an existing project, set `PROJECT` to its authorized root. Use `eoc setup --project "$PROJECT" --interactive` to inspect choices and review the preview. Set `--custom-addons` or `--community` explicitly when automatic detection is insufficient. Review `eoc source detect --project "$PROJECT"` before `eoc scan --project "$PROJECT"` and `eoc discover "purchase approval" --project "$PROJECT"`. A source checkout alone cannot prove installation or runtime access.

The core installation uses only local files. For MCP use a separate root with `--profile full --wheelhouse "$WHEELS"` and compatible local third-party wheels. Start local checks with `eoc mcp test --transport stdio`. No hosted service is registered. For manual use run `eoc export chatgpt --profile developer --output "$PROJECT/starter.zip"`. Review `eoc setup codex --project "$PROJECT" --dry-run` before choosing local integration.

Use `eoc project detach --project "$PROJECT" --dry-run` and `eoc uninstall --dry-run` to preview separate operations. Preserve the private application manifest and previous generations for rollback. No command requires administrator rights or a global Python change. Windows activation remains unverified and blocked.
