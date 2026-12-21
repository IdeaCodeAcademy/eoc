# EOC 0.2.0a3 · Phase 11C.1 browser and runtime validation

Use this internal alpha to evaluate the pinned Community fixtures on an authorized local
host. The original Phase 11C acceptance remains partial. Its five-database command failed.
Keep those results alongside new evidence. This build cannot certify a vendor release,
customer system or production migration. No Enterprise source is included.

## Plan one cohort

Read the [prerequisites](phase-11c-quick-start.md) and [resource limits and recovery
procedure](phase-11c-runtime.md). A local POSIX Docker host, reviewed Community archives,
the pinned cached images and the older releases' pinned dependency wheels are required.
The browser adapter additionally uses an operator-provided Node.js, Playwright Core and
Chrome or Chromium. No browser is installed by EOC. Use the QA or full profile in a
managed project. Set `PROJECT` to a new, private evaluation project, `SOURCES` to an
absolute archive directory and `NODE_PATH` to the reviewed Node module directory.
Choose new output files in a private directory. The validation command below creates
and removes disposable services. Run it only with authorization for that scope.

```sh
eoc runtime doctor --sources "$SOURCES"
eoc runtime validate --authorize-disposable --browser --stability \
  --versions 19.0,17.0,18.0,16.0,20.0 --concurrency 1 \
  --project "$PROJECT" --sources "$SOURCES" >matrix.json
eoc runtime status --project "$PROJECT"
eoc runtime report --project "$PROJECT" --format html >compatibility.html
```

An ordinary `--browser` run still requests a single journey per selected database.
`--stability` requires browser mode and serial execution. Each 17.0, 18.0 and 19.0
series gets two fresh databases and five independent journeys per database. Each
16.0 and 20.0 series gets one database and three journeys. The 20.0 target runs last
so it can reference the three cleaned donor receipts. The earlier 16.0 to 19.0
static comparison is separate. Every cycle includes the full install, seed, upgrade,
permissions, concurrency, module import and purchase probes. Count named addon tests
separately from other framework tests.

Record the command exit and inspect all receipts even on failure. Every completed
attempt is checkpointed before the next. A failed attempt stops its database cohort.
The other planned databases are independent. An unexpected process interruption can
leave an incomplete attempt. Treat missing data as unverified. Reconcile the last
record before any further action. Never repeat a mutation to repair a statistic.

## Evidence contract

| Step | Observation required |
| --- | --- |
| Open and search | Unique synthetic user context, East list without West data, exact original and mapped reference set |
| Create and edit | Required name rejection, both save RPCs, unique reference, stable ID, company, owner, edited name and draft in a separate session |
| Activate and retire | Exact method and single ID, one dispatch, HTTP and RPC success, separate user-session ORM reads before and after, next button and selected visible badge |
| Reload and reopen | Same reference and edited name, three consecutive samples across animation frames, same state after document reload and exact list navigation, final ORM read |
| Deny and isolate | Explicit denied reactivation of a verified retired asset, unchanged state, West visibility, East absence and restricted menu for an unauthorized user |

References are `UI-<run-id>-<iteration>`. IDs can repeat across databases. Use the full
database, version, revision, run, company, reference and record tuple. The observer
uses another authenticated session under the same ordinary operator and an explicit
allowed company. Each read makes a separate HTTP ORM call. The web app is bound to
one private database through the owned container and a temporary loopback bridge.
A badge cannot establish a commit.

The adapter listens before clicking. It rejects duplicate, unexpected and cross-record
button requests before dispatch. After an ambiguous reply it attempts one read for
diagnosis and stops. A denied reactivation is a distinct negative control issued only
after confirmed retirement. Attempt 2 in each database holds the single activation
response for 350 ms with redirects and retries disabled. This delays delivery to OWL.
It does not simulate a database rollback or a slow rendering engine.

The first observed badge and settled badge are separate fields. Each settled observation
has a 5.5 second sampling budget after attachment. Locator and RPC waits, the outer
process and the cold-start probe are bounded independently. On 17.0 and 18.0, after
interception and before the single dispatch, require the selected predecessor and a
stable, nonzero badge width across four browser frames within 2.5 seconds. Record
interception, dispatch and response separately. A timeout, stale pre-reload badge or
wrong state on reopen fails the journey even if the other layers agree. This scheduling
condition changes test timing. Fast, ungated actions on those clients remain a separate
risk. Keep their diagnostic failures visible. No client code or database state is patched.

Times ending in `_ms` are relative to the attempt process. `duration_s` includes Node
startup and shutdown. The dashboard groups attempts by series across database cycles,
counts each attempt once and reports nearest-rank p50 and p95. An initial mismatch
that settles is recorded separately from a failed settled observation. Small samples
cannot establish future reliability. Review console category counts separately from
uncaught page errors and addon errors. Raw messages, cookies, passwords and request
bodies are excluded. Only the selected synthetic badge is captured on the first
iteration when available. Its private PNG and digest accompany the local receipt.

## Worker and console checks

Each journey uses three disposable browser contexts. For the pinned Community
17.0–20.0 clients each login must observe an activated registration for the
same-origin `/web/service-worker.js`. The pinned 16.0 web client does not
register that worker. Its expected activation count is zero. Browser contexts
are discarded with Chromium. Page requests bypass worker fetch handling so
the harness can still guard mutations and delay a single response. The
context route restricts background requests to local GET and HEAD requests.

After the business checks the observer opens a fresh tab in its existing
context and closes its web client tab. This retains the installed worker
and cache without active business requests or mail subscription listeners.
Only this observer context goes offline. A unique navigation must return a
successful worker response matching the nonempty cached fallback from
`/web/offline` on 17.0 or `/odoo/offline` on 18.0–20.0. The navigation uses
`debug=assets` to select the fallback instead of a cached session shell.
`MATCH` does not prove offline editing or background sync.

With the fallback loaded, the observer grants notification permission only
to its loopback origin. Chromium DevTools delivers one synthetic push
payload to the active Odoo registration. A new notification with matching
title, random tag and data must appear in the browser notification store.
The probe closes it and discards the offline context. `LOCAL_CDP` tests the
worker and browser delivery boundary. Server dispatch, provider transport
and physical device delivery remain untested. No cache body or push payload
is included in receipts. Both probes report `NOT_APPLICABLE` for the pinned
16.0 web client.

Passing receipts require zero console errors and an empty category map.
Older receipts without activation evidence cannot pass the current replay
gate. Preserve those historical results separately and run a fresh cohort.

## Interpreting the investigations

- **19.0** originally showed active before reload and draft on first attachment.
  A new isolated observation reproduced that sequence while a separate ORM read saw
  active. The selected badge subsequently became active without another mutation.
  First attachment is an unreliable assertion point. The original database was
  destroyed. Its save, activation reply, row identity and commit remain unverified.
- **17.0 and 18.0** reproduced stale badges under rapid dispatch even after the
  expected button change, successful RPC and verified backend transition. Waiting
  longer after the response alone did not resolve those cases. Reload and reopen
  showed the expected state. Both pinned clients skip item recomputation while
  adjusting the status bar in `StatusBarField.setup`. This is consistent with timing
  sensitivity. No observation directly proved the private OWL branch taken.
  The controlled scheduling test establishes a narrower supported journey.
- Review the [addon and web source comparison](phase-11c1-addon-review.md) and
  [import and action evidence](phase-11c1-reconciliation.md). Keep the original 7,138
  static uncertainties separate from the expanded 8,336. A database repetition is
  another observation of the same series. Use a single latest cycle per series and
  its exact donor IDs to compare with the historical 43 findings.

The [readiness evaluator](phase-11c1-readiness.md), [native validation kits and CI
inventory](phase-11c1-platform.md) and [lint review](phase-11c1-lint.md) have separate
evidence requirements. The kit and dashboard are unsigned. No result authorizes
publication, deployment, an Enterprise test or the next phase.

## Separate physical phone test

The isolated runtime matrix has no external delivery role. Keep its network
private. For an approved disposable online Community 20.0 instance only,
use a dedicated test account with exactly one phone subscription. The
operator must verify the phone and account pairing independently. A single
database row or fingerprint cannot establish physical ownership.

The operator helper in `scripts/phone_push_probe.py` targets the Community
mail implementation reviewed at `3cd2912ec1fd23193316157c1fa0001226b5cda0`.
Check the deployed revision, HTTPS origin, database, provider and recipient
before use. Use an existing configured subscription and VAPID keys. Never
copy keys or subscription URLs out of the server. Keep provider logging
private and disable debug logging. Do not run the shared notification cron.

In a private Odoo shell on the authorized test database, load the reviewed
helper from a read-only mount and preview the selection. The variables
below are operator inputs. A preview makes no network request.

```python
from runpy import run_path
probe = run_path("/opt/qa/phone_push_probe.py")["probe"]
preview = probe(env, database, origin, login)
```

Check the provider and compare the subscription fingerprint with the
independently reviewed phone subscription. Keep the phone online with
notification permission enabled and background the web app. Only for an
authorized single send, invoke once with the reviewed fingerprint.

```python
receipt = probe(env, database, origin, login, send_to=approved_sha256)
```

Only the Google FCM send path and Apple Web Push host are supported.
The helper invokes Odoo's sender directly. It does not test queue scheduling.
HTTP 201 indicates provider acceptance. Keep the generated code private
until the tester independently reports the title on the physical phone.
Record a match and time separately. Never infer device delivery from HTTP
status. An unknown outcome may already have delivered. Do not retry or
replay the command. Database rollback cannot retract an external message.

### Android QA loopback

The only HTTP exception is the isolated `eoc_phone` database with login
`phone_eoc` and frozen base URL `http://localhost:18069`. Publish the Docker
port only on host loopback. Use an authorized ADB device and a free device
port. Forward with `adb -s "$SERIAL" reverse tcp:18069 tcp:18069`. Open the
loopback URL in Android Chrome, sign in and grant notification permission.
Check actual subscription creation before previewing. If the provider
rejects the local origin, use an approved HTTPS test deployment. Never
disable TLS checks. Remove only this forwarding rule after the test with
`adb -s "$SERIAL" reverse --remove tcp:18069` and revoke test permissions.
