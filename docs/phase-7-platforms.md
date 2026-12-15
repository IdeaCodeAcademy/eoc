# Phase 7 platform integrations

The [internal event catalog](phase-7-hooks.md) is portable. Platform callbacks have separate permissions and coverage.

| Surface | Activation | Scope |
| --- | --- | --- |
| EOC CLI | Authorized project operator | Internal events, quality profiles, structured evidence and local workflow state |
| Codex | Reviewed project configuration and native hook trust | Advisory SessionStart, SessionEnd and Stop callbacks |
| Git | Explicit project-local installation | Staged blobs, commit message and local objects named by a proposed push |
| ChatGPT | Portable input and review instructions | Proposal and review through separate local verification |

## Git

```sh
python -m eoc hooks install --scope project --project "$PROJECT"
python -m eoc hooks uninstall --scope project --project "$PROJECT"
python -m eoc quality check --staged --project "$PROJECT" --format json
```

Installation creates only missing hooks. Removal verifies that the bytes match the launcher installed by EOC. A nonlocal or shared hooks location is rejected. Pre-commit reads the index so an unstaged repair cannot mask an invalid staged blob. Pre-push checks local objects named by the proposed ref updates. Commit-msg requires a nonempty subject. Tests use standalone repositories. Configure server-side CI enforcement separately.

## Codex

```sh
python -m eoc hooks codex-config --project "$PROJECT" --format json
```

Review the commands and integrate the desired entries into the project's `.codex/hooks.json`, preserving existing entries. Grant exact configuration trust through the native Codex host. The callbacks are advisory. The launcher confines input to the declared project, validates the stdin protocol, records a hash of the session and turn identity, and disregards transcript paths and prompt text. Call internal file-edit and workflow events through EOC.

Codex CLI 0.166.0 discovered all three generated project entries through its local `hooks/list` API in a temporary workspace and isolated host state. Subprocess tests exercised the generated callback through its stdin protocol. Trusted automatic callback firing was unexecuted. Native QA proposals and review use the custom-agent surface.

See [official Codex hooks](https://learn.chatgpt.com/docs/hooks) and [official Git hooks](https://git-scm.com/docs/githooks).

## ChatGPT

Attach sanitized quality reports and a scoped runner request. An exported request remains a proposal until a local operator authorizes its exact module digest. Compare imported JSON against the authoritative local ledger with `runner verify-result REQUEST_ID --input FILE`. Missing, stale, or cross-project results cannot satisfy a runtime gate.

> Evaluate the attached evidence for the specified edition, revision, addon digest and stage. Match requested checks against observed test names, counts and exit codes. Record missing or stale evidence as BLOCKED or NOT RUN. Request a scoped runner operation when evidence is missing. The local operator controls authorization.

See the [runner contract](phase-7-runner.md) and [quality output formats](phase-7-quality.md).
