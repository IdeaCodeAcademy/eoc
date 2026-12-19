# Local candidate verification and recovery

Use a clean reviewed commit, Python 3.11+ and private storage outside the checkout.
The operator checker is repository tooling. It is not part of the shipped wheel.

```sh
set -eu
test -z "$(git status --porcelain)"
REV=$(git rev-parse HEAD)
WORK=$(mktemp -d)
python3 -B scripts/validate_repository.py
python3 -B -m unittest discover -s tests
python3 -B scripts/evaluate_phase_10.py > "$WORK/lifecycle.json"
python3 -B scripts/build_release.py --output "$WORK/first"
python3 -B scripts/build_release.py --output "$WORK/repeat"
python3 -B scripts/check_release_candidate.py "$WORK/first" "$WORK/repeat" --commit "$REV"
```

The checker compares the declared commit, product, clean status, package
inventory, payload hashes and declared dependency list against the CycloneDX
component list. Only the manifest timestamp may differ. It checks consistency,
not publisher identity, executable modes, vulnerabilities or provenance.
Two matching bundles could share a defect. Keep both manifest hashes and
verify origin through a separate trusted channel before distribution.

## Disposable recovery rehearsal

Run only on locally built, inspected files. Use a fresh application root.
The example assumes the 0.2.0a4 alpha and an isolated test version.
Do not distribute the test build.

```sh
python3 -B scripts/build_release.py --output "$WORK/fixture" --test-version 0.2.0a5
cd "$WORK"
unset PYTHONPATH
export PIP_NO_INDEX=1
./first/install.sh --install-root "$WORK/app" --profile developer --non-interactive
./app/bin/eoc version
./app/bin/eoc doctor --offline
./app/bin/eoc update --install-root "$WORK/app" --from "$WORK/fixture" --yes --offline
./app/bin/eoc version
./app/bin/eoc rollback --install-root "$WORK/app" --to 0.2.0a4 --yes --offline
./app/bin/eoc version
./app/bin/eoc doctor --offline
```

Stop if the version or health differs. Preserve evidence before repair.
Never apply this example to customer data or a production installation.

## Release decision

Keep Phase 12C human acceptance pending. Re-evaluate the
[readiness profiles](phase-11c1-readiness.md) for the exact candidate.
Collect native platform and licensed Enterprise evidence where required.
Require independently verified publisher authenticity, production recovery
and rollback evidence, integration results, critical finding clearance and
recorded human approvals. Record the target, owner, artifact digest,
rollback trigger and recovery verification before any production operation.
A candidate check cannot authorize a tag, upload or deployment.
