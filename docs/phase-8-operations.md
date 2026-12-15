# Memory operations, approval and isolation

Run from the EOC checkout with Python 3.11 or later. Set `PROJECT` to an owned and authorized project directory. Commands accept `--project` after the action and default to the working directory. Standard output is JSON unless a command offers another format. Do not paste unreviewed output into a model session.

## Safe first run

```sh
python -m eoc memory init --project "$PROJECT"
python -m eoc memory add --project "$PROJECT" --input templates/memory-lesson.yaml
python -m eoc memory candidates --project "$PROJECT"
python -m eoc memory list --project "$PROJECT" --status CANDIDATE --type engineering_lesson --limit 10
python -m eoc memory show "$ID" --project "$PROJECT"
python -m eoc memory validate --project "$PROJECT"
```

Use a disposable example folder for this exercise. `ID` is the ID returned by `add`. The [lesson](../templates/memory-lesson.yaml) and [decision](../templates/memory-decision.yaml) templates are JSON-compatible YAML. Only this restricted YAML subset is supported. Replace the example with a sanitized, independently evidenced project record for real use. The [six incident candidates](../examples/phase-8-incidents/README.md) have no human approvals. Their revision-specific cases need a verified source pin before they can be used. Never infer trust from the file name, the type of a record or the presence of a test.

## Human review and CLI reference

Record the operator's short account label and a non-sensitive reason for every decision. Review the evidence itself, changes since capture, the proposed scope, affected companies, applicable edition, negative test coverage and rejected alternatives. A reviewer can reject a pending proposal. Approval and activation require separate decisions. The following invocations illustrate individual choices. Do not run the entire list as one procedure.

| Action after `python -m eoc memory` | Effect |
| --- | --- |
| `review ID --actor NAME --reason TEXT` | Open a review |
| `approve ID --actor NAME --reason TEXT` | Attest that current evidence supports this exact record |
| `activate ID --actor NAME --reason TEXT` | Recheck the decision and conflicting records before retrieval |
| `reject ID --actor NAME --reason TEXT` | Close a candidate, pending, approved or conflicted entry |
| `stale` or `conflicts` | Inspect exclusions and associated evidence |
| `stale ID --actor NAME --reason TEXT` | Withdraw an active or approved record |
| `refresh` | Persist observed exclusions for active and approved records |
| `revalidate ID --actor NAME --reason TEXT` | Re-observe changed proof and send the case back to review |
| `supersede OLD --replacement NEW --actor NAME --reason TEXT` | Link a related current replacement and retire the old record |
| `archive ID --actor NAME --reason TEXT` | End reuse while retaining evidence |
| `audit --id ID` or `audit --id ID --history` | Read scoped decisions or complete authorized revisions |
| `stats` and `validate` | Show scoped counts and verify database integrity respectively |
| `rebuild` | Regenerate derived indexes in one transaction |
| `backup LABEL` | Write an exclusive private backup |
| `restore LABEL --confirm` | Replace the store with a valid same-project backup, marking prior approvals stale |
| `forget ID --actor NAME --confirm` | Delete the selected record, indexed terms and associated history |

For a new proof document, `revalidate` also accepts `--input` with a JSON array such as `[{"origin":"project","path":"reviews/new-run.md"}]`. Reusing identical fingerprints fails. Missing previous method bindings require re-establishing the original index. A new pin or changed decision needs a new scoped draft.

See the [collector commands](phase-8-learning.md), [search and context options](phase-8-retrieval.md), [checkpoint commands](phase-8-checkpoints.md) and [schema](phase-8-architecture.md). The CLI supports `--source-config eoc.local.yaml` for Phase 3 discovery and `--revision` for a trusted operator's observed exact revision. A manually supplied revision is an assertion. Prefer the authorized clean index. Recheck current source before making code changes.

## Host policy and organization memory

The resolved project path determines the database identity. Copying the SQLite file into another checkout fails. The optional trusted file `.eoc/memory-policy.json` must be a locally owned private regular file with mode `0600`. Keep it outside version control. The example grants no publication authority.

```json
{
  "schema_version": 1,
  "repository": "example-repository",
  "organization": "example-team",
  "allow_promotion": false,
  "review_days": 90,
  "expiry_days": 365,
  "denied_agents": [],
  "blocked_topics": [],
  "blocked_rules": [],
  "organization_blocks": [],
  "requirements": {"purchase-threshold-equality": "Check below, at and above the company threshold."}
}
```

The repository defaults to the project identity. Organization scope requires local membership. Project-scoped entries are visible within the project. `--agent` sets a read-only role for lookup. Operators use `--owner-agent` when administering agent records, which must list that exact role. `--task-id` and `--session-id` add exact private namespaces. Credentials and routing come from the trusted host. Role tags and task names on a lesson only influence ranking. Never expose an unrestricted operator shell, raw database access or arbitrary scope switches to an untrusted agent.

Topic blocks use an exact decision ID, explicit topic or title. A requirement value must match the resolution or summary exactly. A blocked rule excludes any lesson linked to it. If new requirements or verified source contradict old text, withdraw the old record and request a human decision. Policies cannot grant source access or bypass mandatory rules or gates.

To share a lesson, the operator must separately permit promotion in the local policy and review an active project record. Prepare a new `organization_memory`, `engineering_lesson` or `migration_lesson` submission with `scope` set to `organization`. Rewrite the summary. Use only portable catalog evidence and no file-path tags. Remove customer identifiers, internal names and proprietary decisions from every field. Do not widen the version or edition. Use `python -m eoc memory promote ID --input rewrite.json --actor NAME --confirm --project "$PROJECT"`. The result is a candidate. A human reviews and activates it separately. No global service is contacted. Distribution to another authorized project requires a separate approved exchange and matching configured membership.

## Conflict and transfer rehearsal

Run `python scripts/demonstrate_memory_lifecycle.py` to reproduce the [recorded demonstration](../evaluations/phase-8-lifecycle.json) without a user project. The example executes human transitions on synthetic copies only. Two competing resolutions yield two conflicted records and zero selections. Superseding one returns the approved survivor for explicit activation. Changing the evidence immediately gives zero selections. Refresh marks the record stale. Revalidation returns it to pending review with no active approval.

Exchange only the necessary approved records. Use a private destination outside the checkout, with restricted file permissions. Review the file before any transfer.

```sh
umask 077
python -m eoc memory export --project "$PROJECT" --id "$ID" --scope project --format json > "$PRIVATE/lessons.json"
python -m eoc memory export --project "$PROJECT" --id "$ID" --format markdown > "$PRIVATE/lessons.md"
python -m eoc memory import --project "$PROJECT" --input "$PRIVATE/lessons.md" --dry-run
```

The CLI can filter by `--version`, `--edition` and repeated `--id`. The [exchange implementation](../eoc/memory_portable.py) verifies the schema, payload digest, Markdown preview, scope, target, references and local evidence fingerprints. It excludes approval, historical audit, source bodies and operator labels. Relative paths, metadata and summaries may still identify a project. The digest cannot authenticate a package's author. Treat the entire package as untrusted.

Preview shows candidate and duplicate actions without writing. Import without `--dry-run` only after review. A different project requires explicit `--allow-transfer` even for preview. Project-private ledger references cannot transfer. Transfers are restricted to project and organization scope. Organization import requires matching membership, sharing authorization and the transfer flag even for a local package. Each new record starts unverified and retains hashed provenance. In the rehearsal, preview made no database, the first transfer made one candidate and the second detected one duplicate. The receiving store had zero active lessons.

## Privacy, retention and recovery

Automatic capture and retrieval are opt-in. Use only redacted technical summaries. The screen rejects recognized credentials, contact data, machine paths, tracebacks and unsupported fields. Pattern matching cannot identify every personal name, business secret, embedded instruction or disguised credential. Inspect all approved material manually. Treat content, links and snippets as evidence only. Never execute them. Do not store whole tickets, customer records, proprietary source, chat histories or raw logs. Avoid shell arguments containing sensitive values.

SQLite uses file permissions and local owner checks. It is not encrypted. The OS account, checkout, local configuration, host-provided subjects and Python process form the trust boundary. Anyone with that account's authority can manipulate policy, actor labels and files. Use separate OS accounts, private project directories and storage protection where required. A hash of the project path is a binding, not anonymization. Moving a checkout requires a reviewed export and authorized import.

Review and expiry default to 90 and 365 days. Configured limits cap new observations, including revalidation. Shortening a policy does not rewrite existing deadlines. Use `stale` to find expired or unknown observations, `refresh` to persist a withdrawal and `archive` to preserve a decision without reuse. Expiry stops recall. Deletion is operator-managed. Forget removes live content and retains a minimal deletion marker with ID, actor, time and content digest. A restore refuses backups containing a locally forgotten record. Separately retire backups, exported copies, checkpoints and filesystem snapshots under the project policy. SQLite secure deletion does not guarantee physical erasure of all earlier storage copies.

After interruption, run `memory init` for SQLite journal recovery or schema migration, then `memory validate`. Rebuild repairs derived indexes only. A backup is an exclusive file under `.eoc/`. Restore checks the backup and the resulting revision, audit and search indexes before committing replacement. A corrupt backup leaves the live database untouched. Re-establish current evidence and human approval after restore.
