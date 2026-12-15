# Optional browser verification

The scripts reproduce the separate operator browser check for the exact Phase 6.1 native addon after successful Docker runtime validation. The launcher requires the final dedicated Compose workspace with its successful runtime report, matching staged and native addon bytes, and a running disposable database. It uses the local Chromium DevTools Protocol through Chrome and Node 24 without external packages.

```sh
python3 examples/phase-6-1-native-qa/browser/browser_runtime.py \
  "$DEDICATED_COMPOSE_WORKSPACE" "$BROWSER_REPORT_PATH"
```

The launcher adds only isolated synthetic browser test users and state records after the upgrade snapshots are saved. It keeps the Compose network internal, binds Odoo within the extra container to its own loopback and verifies that the container has no published ports. A temporary host loopback relay forwards traffic exclusively to that container through local Docker. Each user is tested in a fresh temporary headless Chrome profile. Browser interaction uses the pinned authenticated Odoo session route to set up the synthetic session. Login-page behavior was outside the successful browser check. Only the addon menu, search, record navigation, and lifecycle button presentation were exercised.

The report preserves the first port and login setup attempts as separate diagnostics. The successful check asserted the authorized and unassigned menus, searches by name and reference, list-to-form navigation, and the expected button state for Draft, Active, and Retired assets. The temporary relay and web container were removed. [Observed browser results](../../../evaluations/phase-6-1-final-runtime/browser/report.json) · [Bootstrap diagnostics](../../../evaluations/phase-6-1-final-runtime/browser/bootstrap-diagnostics.json)
