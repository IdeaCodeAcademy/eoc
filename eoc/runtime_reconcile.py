"""Reconcile exact static pins with bounded runtime receipts. Never promote the source catalog."""

import hashlib
import json
import re
from collections import Counter

from .distribution import resource_root
from .rules import read_json
from .runtime_fixture import MODEL
from .runtime_mapping import REQUIRED_CHECKS
from .versions import facts, profile

# A successful stage is necessary for confirmation. The stage must supply each observed value too.
OBSERVATIONS = {
    "security.model": ("seed", "upgrade"),
    "security.user_groups": ("seed", "upgrade"),
    "views.list": ("seed", "upgrade"),
    "views.form": ("seed", "upgrade"),
    "views.search": ("seed", "upgrade"),
    "views.action": ("seed", "upgrade"),
    "models.declaration": ("purchase",),
}
OPTIONS = {
    "security.model": {"ir.access", "ir.model.access"},
    "security.user_groups": {"groups_id", "group_ids"},
    "views.list": {"tree", "list", "kanban", "form", "search"},
    "views.form": {"form", "tree", "list", "search"},
    "views.search": {"tree", "list", "search", "form"},
    "views.action": {"tree,form", "list,form", "form", "tree", "list", "kanban,form"},
    "models.declaration": {"purchase.order", "purchase.order.line"},
}
ORDERS = ("CONTRADICTED", "UNRESOLVED", "PARTIALLY_CONFIRMED", "CONFIRMED", "NOT_APPLICABLE")
DIRECTIONS = (("19.0", "20.0", 1015), ("18.0", "20.0", 1539), ("16.0", "20.0", 2632), ("16.0", "19.0", 1952))
_PURCHASE = ("buyer_role", "manager_role", "below", "equal", "above", "manager", "single_step",
             "company_specific", "currency_conversion", "currency_below", "non_identity_rate")


def coverage():
    """Return the curated comparable-cohort replay, independent of the selected runtime."""
    path = resource_root() / "evaluations/phase-11c-coverage.json"
    if path.resolve() != path or path.stat().st_size > 1_000_000:
        raise ValueError("Untrusted coverage receipt.")
    data = read_json(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or len(data.get("directions", [])) != len(DIRECTIONS):
        raise ValueError("Incompatible coverage receipt.")
    for row, (src, dst, total) in zip(data["directions"], DIRECTIONS, strict=True):
        if (row["source"] != src or row["target"] != dst or row["before"] != total
                or row["after"] + row["resolved"] != total or min(row["after"], row["resolved"]) < 0
                or sum(row["causes"].values()) != row["after"] or sum(row["paired"].values()) != row["resolved"]
                or any(data["revisions"][v] != profile(v)["revision"] for v in (src, dst))):
            raise ValueError("Stale or inconsistent coverage receipt. Reproduce against the reviewed pins.")
    return data


def _identifier(value):
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", value):
        return value
    return None


def _stage(run, name):
    stages = run.get("stages")
    stage = stages.get(name) if isinstance(stages, dict) else None
    return stage if isinstance(stage, dict) else {}


def _observed(run, test, key):
    stage = _stage(run, test)
    if stage.get("status") not in ("PASS", "FAIL"):
        return None
    values = stage.get("observations")
    value = values.get(key) if isinstance(values, dict) else None
    if not isinstance(value, str) or value not in OPTIONS[key]:
        return None
    return {"test": test, "value": value, "passed": stage.get("status") == "PASS"}


_DEFAULT_TESTS = ("standard.default_get", "standard.field.default")


def _view_defaults(run, fact):
    """A configured window action cannot substitute for the loaded ORM's default."""
    stage = _stage(run, "standard")
    database = run.get("database")
    if (stage.get("status") not in ("PASS", "FAIL") or stage.get("imports_verified") is not True
            or type(stage.get("outside_mounts")) is not int or stage["outside_mounts"] != 0
            or stage.get("version") != run["version"] or not isinstance(database, str) or not database
            or any(_stage(run, step).get("database") != database for step in ("seed", "upgrade", "standard"))
            or stage.get("default_method") != "ir.actions.act_window.default_get"):
        return []
    runtime = read_json((resource_root() / "versions/runtime.json").read_text(encoding="utf-8"))
    archive = _mapping(run.get("source"))
    if (archive.get("archive_sha256") != runtime["community"][run["version"]]["archive_sha256"]
            or archive.get("revision") != run.get("revision")):
        return []
    source = read_json((resource_root() / "versions/sources.json").read_text(encoding="utf-8"))
    sample = source["sources"][run["version"]]
    paths = _mapping(stage.get("module_paths"))
    digests = _mapping(stage.get("module_sha256"))
    orm = "odoo.orm.models" if run["version"] in ("19.0", "20.0") else "odoo.models"
    for module, rel in (("odoo.release", "odoo/release.py"), (orm, orm.replace(".", "/") + ".py"),
                        ("odoo.addons.base.models.ir_actions", fact["path"])):
        if (sample["revision"] != run.get("revision") or paths.get(module) != "/opt/community/" + rel
                or digests.get(module) != sample["files"][rel]):
            return []
    observed = _mapping(stage.get("observations"))
    results = []
    for name, key in zip(_DEFAULT_TESTS, ("views.action", "field.default"), strict=True):
        value = observed.get(key)
        if isinstance(value, str) and value in OPTIONS["views.action"]:
            results.append({"test": name, "value": value, "passed": stage["status"] == "PASS"})
    return results


def _assessment(row, expected, observations, tests):
    row["observations"] = observations
    if not row["pin_matched"]:
        return "UNRESOLVED", "Verify the runtime identity, edition and loaded revision before attribution."
    if not observations:
        return "UNRESOLVED", "Capture direct observations in the isolated runtime."
    if any(value["value"] != expected for value in observations):
        return "CONTRADICTED", "Repeat the exact case and review the linked rules, knowledge and skill references."
    if not all(value["passed"] for value in observations):
        return "UNRESOLVED", "Investigate incomplete stages and repeat the relevant tests."
    if len(observations) != len(tests):
        return "PARTIALLY_CONFIRMED", "Validate the remaining scope independently."
    return "CONFIRMED", "Keep confirmation confined to the observed fixture and exact pin."


def _run_identity(run):
    series = run.get("version")
    if not isinstance(series, str) or not re.fullmatch(r"[1-9]\d?\.\d{1,2}", series):
        raise ValueError("Invalid runtime evidence version.")
    edition = run.get("edition")
    if edition not in ("community", "enterprise"):
        raise ValueError("Missing runtime evidence edition.")
    identifier = _identifier(run.get("id"))
    revision = _identifier(run.get("revision"))
    image = _identifier(run.get("image_id"))
    expected = profile(series)["revision"]
    identity = run.get("identity")
    identity = identity if isinstance(identity, dict) else {}
    odoo = identity.get("odoo") or {}
    runtime = read_json((resource_root() / "versions/runtime.json").read_text(encoding="utf-8"))["community"]
    release_digest = runtime.get(series, {}).get("references", {}).get("odoo/release.py")
    verified = bool(identifier and image and re.fullmatch("sha256:[0-9a-f]{64}", image)
                    and isinstance(odoo, dict) and odoo.get("id") == image
                    and expected and expected == revision and edition == "community"
                    and identity.get("version") == series and release_digest and identity.get("digest") == release_digest)
    environment = {k: _identifier(identity.get(k)) for k in ("host_os", "host_cpu", "architecture", "python", "digest")}
    pg = identity.get("postgres_version")
    environment["postgres_version"] = _identifier(pg.partition(" ")[0]) if isinstance(pg, str) else None
    return {"version": series, "edition": edition, "run_id": identifier, "revision": revision,
            "image_id": image, "expected_revision": expected, "environment": environment, "pin_matched": verified}


def _migration_review(run, common, directions):
    """Check the concrete purchase boundary motivated by the Phase 11B method change."""
    stage = _stage(run, "purchase")
    checks = stage.get("checks")
    checks = checks if isinstance(checks, dict) and stage.get("status") in ("PASS", "FAIL") else {}
    observations = [{"test": k, "value": checks[k], "passed": stage.get("status") == "PASS"} for k in _PURCHASE
                    if type(checks.get(k)) is bool]
    references = [d["purchase_review"] for d in directions if common["version"] in (d["source"], d["target"])]
    row = {**common, "id": "phase-11b.purchase-boundary", "source": "evaluations/phase-11b-community.json",
           "references": references,
           "prediction": "The changed purchase.order.button_confirm body needs boundary and manager regression tests.",
           "tests": list(_PURCHASE), "observations": observations}
    if not references:
        status, action = "NOT_APPLICABLE", "No comparison from the four Phase 11B directions covers this series."
    elif not common["pin_matched"] or not observations:
        status, action = "UNRESOLVED", "Collect pinned purchase cases for the intended direction."
    elif any(not obs["value"] for obs in observations):
        status, action = "UNRESOLVED", "Inspect failed cases. A code change alone predicts no specific behavior."
    elif len(observations) != len(_PURCHASE) or stage.get("status") != "PASS":
        status, action = "PARTIALLY_CONFIRMED", "Complete purchase cases and verify the controls."
    else:
        status, action = "CONFIRMED", "Only the requested regression scope was exercised. Compare both endpoints."
    return {**row, "status": status, "required_correction": action}


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _fixture(run, revision):
    return _identifier(_mapping(_mapping(run.get("fixtures")).get(revision)).get("sha256"))


def _transfer_reviews(target, common, runs):
    """Reference the two original runs and their synthetic Phase 11B plan for each attempted direction."""
    directions = _mapping(_stage(target, "transfer").get("directions"))
    for series, version, _ in DIRECTIONS:
        if version != "20.0" or common["version"] != version or series not in directions:
            continue
        actual = _mapping(directions[series])
        plan = _mapping(actual.get("plan"))
        source_id = _identifier(actual.get("source_run"))
        sources = [run for run in runs if source_id and run.get("id") == source_id]
        source = sources[0] if len(sources) == 1 else {}
        before = _fixture(source, "1")
        after = _fixture(target, "2")
        pinned = (common["pin_matched"] and source.get("version") == series and _run_identity(source)["pin_matched"]
                  and actual.get("source_revision") == source["revision"] and source_id != common["run_id"]
                  and source.get("database") and source["database"] != target.get("database") and target.get("database")
                  and _mapping(source.get("cleanup")).get("status") == "PASS"
                  and all(_stage(run, "upgrade").get("status") == "PASS" for run in (source, target))
                  and before and after and re.fullmatch(r"[a-f0-9]{64}", before) and re.fullmatch(r"[a-f0-9]{64}", after)
                  and before == plan.get("source_sha256") and after == plan.get("target_sha256")
                  and plan.get("model") == MODEL and plan.get("source") == series and plan.get("target") == version
                  and plan.get("required_checks") == list(REQUIRED_CHECKS))
        checks = _mapping(actual.get("checks")) if actual.get("status") in ("PASS", "FAIL") else {}
        observations = [{"test": key, "value": checks[key], "passed": checks[key]} for key in REQUIRED_CHECKS
                        if type(checks.get(key)) is bool]
        status, action = "UNRESOLVED", "Verify both pinned receipts, upgraded fixtures and the mapping plan."
        if pinned and observations:
            if not all(item["value"] for item in observations):
                status, action = "CONTRADICTED", "Review failed field and aggregate checks against both snapshots."
            elif (len(observations) != len(REQUIRED_CHECKS) or actual["status"] != "PASS"
                  or actual.get("source_count") != 3 or actual.get("target_count") != 3):
                status, action = "PARTIALLY_CONFIRMED", "Complete the mapping and three-record validation."
            else:
                status, action = "CONFIRMED", "Keep the result limited to this synthetic import and data set."
        yield {**common, "id": f"phase-11b.mapping.{series}-to-{version}", "status": status,
               "prediction": "The synthetic mapping preserves selected values, relations, archive state and totals.",
               "source": {"run_id": source_id, "version": series, "revision": _identifier(actual.get("source_revision")),
                          "model": MODEL, "source_sha256": before, "target_sha256": after},
               "mapping_pins_matched": bool(pinned), "tests": list(REQUIRED_CHECKS), "observations": observations,
               "required_correction": action}


def reconcile(runs):
    """Use the results of the fixed probes only. No registry updates, file writes or live queries."""
    if not isinstance(runs, list) or not all(isinstance(run, dict) for run in runs):
        raise ValueError("Expected runtime evidence records.")
    results = []
    directions = coverage()["directions"] if runs else []
    for run in runs:
        common = _run_identity(run)
        catalog = facts(common["version"], common["edition"])
        if not catalog:
            private = common["edition"] == "enterprise"
            results.append({**common, "id": "scope", "status": "UNRESOLVED" if private else "NOT_APPLICABLE",
                            "observations": [], "required_correction": "Authorized Enterprise evidence unavailable."
                            if private else "No reviewed Community implementation profile for this version."})
            continue
        for fact in catalog:
            key = fact["subject"]
            if key not in OBSERVATIONS:
                continue
            tests = OBSERVATIONS[key]
            observations = [value for name in tests if (value := _observed(run, name, key))]
            if key == "views.action":
                tests += _DEFAULT_TESTS
                observations.extend(_view_defaults(run, fact))
            row = {**common, "id": fact["id"], "prediction": fact["value"], "tests": list(tests),
                   "source": {k: fact[k] for k in ("revision", "path", "symbol", "line", "rules", "knowledge", "skills")}}
            status, action = _assessment(row, fact["value"], observations, tests)
            results.append({**row, "status": status, "required_correction": action})
        results.append(_migration_review(run, common, directions))
        results.extend(_transfer_reviews(run, common, runs))
    results.sort(key=lambda row: (ORDERS.index(row["status"]), row["version"], row["run_id"] or "", row["id"]))
    counts = Counter(row["status"] for row in results)
    status = ("NOT_RUN" if not results else "FAIL" if counts["CONTRADICTED"] else "UNVERIFIED"
              if counts["UNRESOLVED"] + counts["NOT_APPLICABLE"] == len(results) else "PARTIAL")
    return {"schema": 1, "status": status, "counts": {k: counts[k] for k in ORDERS}, "findings": results,
            "limitations": ["Selected fixture observations only. Catalog status and production approval are unchanged.",
                            "A purchase review records exercised tests. No semantic equivalence is inferred."]}


def stable_id(source, target, row, ordinal):
    """Bind a one-sided baseline observation to both pins and an occurrence among exact duplicates."""
    side = "before" if row["before"] else "after"
    ref = row[side]
    identity = [source, target, side, row["module"], row["declaration"], row["model"], row["name"],
                ref["path"], ref["line_start"], ref["fingerprint"], ordinal]
    return hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()


def audit_transfer_recovery(prior, runs):
    """Check the fresh chain independently of any other receipts in project history."""
    from .runtime_matrix import MAPPING

    versions = (*MAPPING, "20.0")
    if tuple(row["version"] for row in runs) != versions:
        return {"status": "BLOCKED", "reason": "Incomplete recovery cohort."}
    target = runs[-1]
    directions = target["stages"]["transfer"]["directions"]
    if (any(len({row[key] for row in [prior, *runs]}) != len(runs) + 1 for key in ("id", "database"))
            or any(row["status"] != "PASS" or row["cleanup"]["status"] != "PASS" for row in runs)
            or any(directions.get(row["version"], {}).get("source_run") != row["id"] for row in runs[:-1])
            or target["revision"] != prior["revision"]
            or target["browser_iterations"] != prior["browser_iterations"]
            or any(target["fixtures"][n]["sha256"] != prior["fixtures"][n]["sha256"] for n in ("1", "2"))):
        return {"status": "BLOCKED", "reason": "Changed fixture, reused database or unrelated receipt."}
    review = reconcile(runs)
    findings = review["findings"]
    status = "FAIL" if review["counts"]["CONTRADICTED"] else "PASS"
    if status == "PASS" and (not findings or any(row["status"] != "CONFIRMED" for row in findings)):
        status = "PARTIAL"
    return {"status": status, "compatibility_counts": review["counts"]}
