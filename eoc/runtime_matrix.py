"""Execute only reviewed Community scenarios through the restricted Phase 7 transport."""

import json
import re
import secrets
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import runner_runtime as runner
from .distribution import resource_root
from .runtime_browser import check_browser
from .runtime_environment import (
    Environment,
    RuntimeBlocked,
    RuntimeFailure,
    history,
    lease,
    marker,
    registry,
    require,
)
from .runtime_fixture import MODULE, TESTS, conventions, module_version
from .runtime_mapping import mapping_plan
from .runtime_probes import probe, validate_records

STANDARD = {"purchase": "purchase.order", "sale": "sale.order", "account": "account.move",
            "stock": "stock.picking", "mrp": "mrp.production", "hr": "hr.employee", "project": "project.project"}
SECURITY = ("ordinary_user", "authorized_create", "authorized_update", "deny_create", "deny_read", "deny_update",
            "deny_delete", "unchanged_after_denials")
COMPANIES = ("company_visibility", "company_switch", "immutable_company", "cross_company_read", "cross_company_duplicate")
MAPPING = ("19.0", "18.0", "16.0")
COMMON = {"module_installed", "module_version", "model_registered", "fields_registered", "revision_field",
          "views_registered", "menu_registered", "ordinary_user"}
ASSET = {*SECURITY, *COMPANIES, "population", "relationships", "draft_active_retired", "deny_reactivation",
         "negative_amount", "duplicate_reference"}
PURCHASE_20 = {"secondary_equal", "secondary_manager", "raised_limit", "raised_equal",
               "secondary_unchanged", "restored_limit", "foreign_company_hidden", "foreign_company_denied"}
EXPECTED = {
    "seed": ASSET,
    "upgrade": ASSET | {"data_preserved", "functionality"},
    "browser": {"browser_ready", "browser_company_fixture"},
    "purchase": {"buyer_role", "manager_role", "below", "equal", "above", "manager", "single_step",
                 "company_specific", "currency_below", "currency_conversion", "non_identity_rate"},
    "concurrency": {case + suffix for case in ("activation", "duplicate", "lifecycle", "update")
                    for suffix in ("", "_overlap")},
    "transfer": {"counts", "required", "archived", "totals", "unique_ids", "relations", "complete_mapping",
                 "target_default"},
}
STAGES = ("source", "static", "database", "environment", "install", "seed", "upgrade", "preservation", "security",
          "companies", "concurrency", "standard", "purchase", "transfer", "browser")
ERRORS = (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError)


def insist(value, message):
    if not value:
        raise RuntimeFailure(message)


def log_evidence(log):
    failures = re.findall(r" (?:ERROR|CRITICAL) |Traceback \(most recent call last\)", log)
    insist(not failures, "Runtime exception or error log detected.")
    warnings = re.findall(r" WARNING \S+ ([\w.]+):", log)
    return {"warning_count": log.count(" WARNING "), "warning_sources": sorted(set(warnings)),
            "optional_markdown2_missing": "markdown2 is not installed" in log}


def tests(log, database):
    result = runner._summary(log, MODULE)
    expected = {"TestMatrixAsset." + test for test in TESTS}
    starts = re.findall(rf"odoo\.addons\.{MODULE}\.tests[^:\n]*: Starting ([^.\s]+\.[a-zA-Z0-9_]+)", log)
    counts = re.findall(r"0 failed, 0 error\(s\) of (\d+) tests when loading database '([^']+)'", log)
    insist(counts == [(str(result["total"]), database)] and sorted(starts) == sorted(expected)
           and f"Module {MODULE} loaded" in log, "Incomplete named suite, wrong database or missing module.")
    insist(not re.search(r"\bskip(?:ped|ping)?\b", log, re.IGNORECASE), "A skipped test requires investigation.")
    timing = re.findall(r"(\d+) post-tests in ([\d.]+)s", log)
    return {"status": "PASS", **result, **log_evidence(log),
            "post_tests_seconds": float(timing[-1][1]) if timing else None}


def static_checks(env):
    report = json.loads((resource_root() / "evaluations/phase-11c-guidance.json").read_bytes())["series"][env.version]
    require(set(env.data["fixtures"]) == {"1", "2"}, "Expected two fixture revisions.")
    require(report["evidence_revision"] == env.row["revision"], "Guidance targets another source pin.")
    results = {}
    for n, fixture in env.data["fixtures"].items():
        proof = report["revisions"][n]
        require(fixture["sha256"] == proof["sha256"] and fixture["version"] == proof["module_version"]
                and proof["quality"]["status"] == "PASS", "The reviewed fixture or quality evidence changed.")
        results[n] = {key: proof[key] for key in ("quality", "static", "sha256")}
    return {"status": "PASS", "scope": "Reviewed manifests, fixture hashes and FAST gates only",
            "conventions": conventions(env.version), "revisions": results, "routing": report["routing"]}


def observation(env, stage, payload=None, label=None):
    raw = env.odoo(label or stage, [], shell=probe(env.version, stage, payload))
    result = marker(raw)
    checks = result["checks"]
    insist(result["database"] == env.data["database"] and result["version"] == env.version and result["stage"] == stage
           and result["addon_version"] == module_version(env.version, 1 if stage == "seed" else 2),
           "Database, probe or installed version mismatch.")
    required = COMMON | EXPECTED[stage]
    if stage == "purchase" and env.version == "20.0":
        required.update(PURCHASE_20)
    insist(isinstance(checks, dict) and required <= checks.keys()
           and all(type(ok) is bool for ok in checks.values())
           and result["status"] == ("PASS" if all(checks.values()) else "FAIL"), "Invalid probe assertions.")
    if stage in ("seed", "upgrade"):
        validate_records(result["records"])
        insist(result["record_count"] == 3 and (stage == "seed" or result["records"] == payload),
               "Population changed across upgrade.")
    return {**result, **log_evidence(raw)}


def suite(env, upgrade=False):
    if upgrade:
        env.activate(2)
    label, mode, number = ("module-update", "-u", 2) if upgrade else ("install", "-i", 1)
    env.verify(number)
    log = env.odoo(label, [mode, MODULE, "--stop-after-init", "--test-tags", "/" + MODULE])
    env.verify(number)
    proof = tests(log, env.data["database"])
    proof["module_version"] = module_version(env.version, number)
    if not upgrade:
        return proof
    return {**observation(env, "upgrade", env.data["stages"]["seed"]["records"]), "suite": proof}


def _module_files(version):
    """Require loaded modules, including the ORM behind the observed default."""
    files = {"odoo.release": "odoo/release.py",
             "odoo.addons.base": "odoo/addons/base/__init__.py",
             "odoo.addons.base.models.ir_actions": "odoo/addons/base/models/ir_actions.py"}
    for name in (*STANDARD, "web"):
        files["odoo.addons." + name] = f"addons/{name}/__init__.py"
    orm = "odoo.orm.models" if version in ("19.0", "20.0") else "odoo.models"
    files[orm] = orm.replace(".", "/") + ".py"
    purchase = "purchase" if version == "16.0" else "purchase_order"
    files["odoo.addons.purchase.models." + purchase] = f"addons/purchase/models/{purchase}.py"
    paths = {name: "/opt/community/" + path for name, path in files.items()}
    paths[f"odoo.addons.{MODULE}.asset"] = f"/mnt/extra-addons/{MODULE}/asset.py"
    return paths


def _verify_imports(env, observed):
    import hashlib

    expected = _module_files(env.version)
    sample = json.loads((resource_root() / "versions/sources.json").read_bytes())["sources"][env.version]
    insist(observed.get("version") == env.version and observed.get("module_paths") == expected
           and type(observed.get("outside_mounts")) is int and observed["outside_mounts"] == 0
           and sample["revision"] == env.data["revision"]
           and env.data.get("source", {}).get("archive_sha256") == env.row["archive_sha256"],
           "Loaded module source, Community series or archive mismatch.")
    hashes = {}
    for name, location in expected.items():
        if location.startswith("/opt/community/"):
            rel = location.removeprefix("/opt/community/")
            pin = sample["files"].get(rel)
            if not pin:
                pin = hashlib.sha256((env.work / "source" / rel).read_bytes()).hexdigest()
        else:
            pin = hashlib.sha256((env.work / "addons" / MODULE / "asset.py").read_bytes()).hexdigest()
        hashes[name] = pin
    insist(observed.get("module_sha256") == hashes, "Imported files differ from the reviewed source.")


def standard(env):
    log = env.odoo("standard", ["--stop-after-init", "-i", ",".join(STANDARD)])
    program = f"""import hashlib, json, os, sys
from pathlib import Path
modules = {STANDARD!r}
required = {list(_module_files(env.version))!r}
registered = {{name: model in env and env['ir.module.module'].search_count(
    [('name','=',name),('state','=','installed')]) == 1 for name,model in modules.items()}}
""" + """
paths = {}
outside = 0
for name, loaded in tuple(sys.modules.items()):
    if name != 'odoo' and not name.startswith('odoo.'):
        continue
    file = getattr(loaded, '__file__', None)
    if not file:
        continue
    path = os.path.realpath(file)
    if not path.startswith(('/opt/community/odoo/', '/opt/community/addons/', '/mnt/extra-addons/eoc_matrix_asset/')):
        outside += 1
    elif name in required:
        paths[name] = path
digests = {name: hashlib.sha256(Path(path).read_bytes()).hexdigest() for name, path in paths.items()}
action = env['ir.actions.act_window'].with_context({})
mode = action.default_get(['view_mode']).get('view_mode')
declared = action._fields['view_mode'].default(action)
print('EOC_PROBE '+json.dumps(dict(database=env.cr.dbname, registered=registered,
    version=sys.modules['odoo.release'].series, module_paths=paths, module_sha256=digests, outside_mounts=outside,
    default_method='ir.actions.act_window.default_get', observations={'views.action': mode, 'field.default': declared})))
"""
    observed = marker(env.odoo("standard-registry", [], shell=program))
    insist(observed["database"] == env.data["database"] and observed["registered"] == dict.fromkeys(STANDARD, True),
           "Incomplete standard module registry.")
    _verify_imports(env, observed)
    return {**observed, "status": "PASS", "imports_verified": True, **log_evidence(log)}


def browser(env):
    password = secrets.token_urlsafe(24)
    info = observation(env, "browser", {"password": password}, "web-users")
    insist(info["status"] == "PASS" and info["checks"]["browser_ready"], "Browser users are unavailable.")
    return check_browser(env, info, password)


def transfer(env, runs):
    evidence = {}
    for version in MAPPING:
        source = next((row for row in reversed(runs) if row["version"] == version), None)
        if not source or source["cleanup"]["status"] != "PASS" or source["stages"]["upgrade"]["status"] != "PASS":
            evidence[version] = {"status": "BLOCKED", "reason": "No cleaned, upgraded source receipt."}
            continue
        plan = mapping_plan(env.work, version)
        require(source["edition"] == "community" and source["revision"] == registry()[version]["revision"]
                and source["database"] != env.data["database"] and source["stages"]["seed"]["status"] == "PASS"
                and source["fixtures"]["1"]["sha256"] == plan["source_sha256"]
                and env.data["fixtures"]["2"]["sha256"] == plan["target_sha256"], "Mapping provenance mismatch.")
        records = source["stages"]["seed"]["records"]
        validate_records(records)
        insist(records == source["stages"]["upgrade"]["records"], "Source records changed.")
        actual = observation(env, "transfer", records, "transfer-" + version)
        insist(set(plan["required_checks"]) <= set(actual["checks"]), "Missing mapping comparison.")
        evidence[version] = {**actual, "source_run": source["id"], "source_revision": source["revision"], "plan": plan}
    outcomes = {item["status"] for item in evidence.values()}
    status = "FAIL" if "FAIL" in outcomes else next(iter(outcomes)) if len(outcomes) == 1 else "PARTIAL"
    return {"status": status, "directions": evidence, "scope": "Synthetic ORM export/import between distinct databases"}


def both_revisions(data, keys):
    values = {stage: {key: data["stages"][stage]["checks"][key] for key in keys} for stage in ("seed", "upgrade")}
    return {"status": "PASS" if all(all(row.values()) for row in values.values()) else "FAIL", "checks": values}


def failure(exc):
    result = {"status": "BLOCKED" if isinstance(exc, RuntimeBlocked) else "FAIL", "error": type(exc).__name__}
    if isinstance(exc, (RuntimeBlocked, RuntimeFailure)):
        result["reason"] = str(exc)[:230]
    if isinstance(exc, RuntimeFailure) and exc.test:
        result["test"] = exc.test
    return result



def dispatch(env, prior, cancelled):
    data = env.data
    stages = data["stages"]

    def stage(key, operation, *args):
        if cancelled.is_set():
            raise KeyboardInterrupt
        start = time.monotonic()
        try:
            result = operation(*args)
        except ERRORS as exc:
            result = failure(exc)
        stages[key] = {**result, "seconds": round(time.monotonic() - start, 3)}
        env.persist()
        return result["status"] == "PASS"

    for name, fn, args in (
        ("static", static_checks, (env,)), ("database", env.database, ()), ("environment", env.runtime_identity, ()),
        ("install", suite, (env,)), ("seed", observation, (env, "seed")), ("upgrade", suite, (env, True)),
    ):
        if not stage(name, fn, *args):
            return
    stage("security", both_revisions, data, SECURITY)
    stage("companies", both_revisions, data, COMPANIES)
    stages["preservation"] = {"status": "PASS", "count": stages["seed"]["record_count"],
                              "fields": sorted(stages["seed"]["records"][0]), "identical": True}
    stage("concurrency", observation, env, "concurrency")
    if stage("standard", standard, env):
        stage("purchase", observation, env, "purchase")
    if env.version == "20.0":
        stage("transfer", transfer, env, prior)
    if env.browser:
        stage("browser", browser, env)
        if stages["browser"].get("reason") and stages["browser"]["status"] != "PASS":
            data["reason"] = stages["browser"]["reason"]
    env.verify(2)
    data["peak_probe_bytes"] = max((item.get("peak_memory_bytes") or 0 for item in stages.values()), default=0) or None
    stats = env.run("database-size", ["exec", "-T", "db", "du", "-sk", "/var/lib/postgresql/data"])
    data["db_storage_kib"] = int(stats.split()[0])
    if stages["browser"]["status"] in ("PASS", "PARTIAL"):
        data["filestore_kib"] = int(env.run("filestore-size", ["exec", "-T", "odoo", "du", "-sk",
                                                               "/var/lib/odoo"]).split()[0])


def _overall(data):
    statuses = {key: row["status"] for key, row in data["stages"].items()}
    if data["version"] != "20.0":
        statuses.pop("transfer")
    values = set(statuses.values())
    if "FAIL" in values:
        return "FAIL"
    if "BLOCKED" in values and statuses["install"] != "PASS":
        return "BLOCKED"
    return "PASS" if values == {"PASS"} else "PARTIAL"


def execute(project, sources, row, limits, browser_requested, cancelled, *, iterations=1):
    start = time.monotonic()
    env = Environment(project, row, limits, browser_requested)
    data = env.data
    data["stages"] = {name: {"status": "NOT_RUN"} for name in STAGES}
    data["browser_requested"] = browser_requested
    data["browser_iterations"] = iterations
    with lease(env.folder, data["id"]):
        env.persist()
        try:
            env.prepare(sources)
            data["stages"]["source"] = {"status": "PASS", "seconds": round(time.monotonic() - start, 3)}
            prior = history(project) if env.version == "20.0" else []
            dispatch(env, prior, cancelled)
            data["status"] = _overall(data)
        except KeyboardInterrupt:
            data["status"] = "CANCELLED"
            cancelled.set()
            raise
        except ERRORS as exc:
            reason = failure(exc)
            if data["stages"]["source"]["status"] == "NOT_RUN":
                data["stages"]["source"] = reason
            data.update(reason)
        finally:
            try:
                data["cleanup"] = env.finish()
                if data["cleanup"]["status"] != "PASS":
                    data["status"] = "FAIL"
            except ERRORS as exc:
                data["cleanup"] = failure(exc)
                data["status"] = "FAIL"
            data["seconds"] = round(time.monotonic() - start, 3)
            env.persist()
    return data


def validate(project, sources, versions, limits, *, browser=False, authorized=False, stability=False):
    require(authorized is True, "Use --authorize-disposable to create and remove local synthetic environments.")
    rows = registry()
    require(versions and len(versions) == len(set(versions)) and all(v in rows for v in versions),
            "Select distinct supported Community series.")
    require(sources and sources.is_absolute() and sources.is_dir(), "Provide an absolute Community archive directory.")
    require(type(browser) is bool, "Browser selection must be boolean.")
    require(type(stability) is bool and (not stability or browser and limits.concurrency == 1),
            "Stability testing requires --browser and serial execution.")
    start = time.monotonic()
    cancelled = threading.Event()

    def run(version):
        if stability:
            count = 5 if version in ("17.0", "18.0", "19.0") else 3
            return execute(project, sources, rows[version], limits, browser, cancelled, iterations=count)
        return execute(project, sources, rows[version], limits, browser, cancelled)

    # Collect immutable source receipts before creating the mapping target.
    earlier = [v for v in versions if v != "20.0"]
    if stability:
        earlier = [v for version in earlier for v in [version] * (1 if version == "16.0" else 2)]
    if limits.concurrency == 1:
        results = [run(v) for v in earlier]
    else:
        with ThreadPoolExecutor(max_workers=limits.concurrency) as pool:
            pending = [pool.submit(run, v) for v in earlier]
            try:
                results = [f.result() for f in pending]
            except KeyboardInterrupt:
                cancelled.set()
                for future in pending:
                    future.cancel()
                raise
    if "20.0" in versions:
        results.append(run("20.0"))
    statuses = {item["status"] for item in results}
    status = "FAIL" if "FAIL" in statuses else next(iter(statuses)) if len(statuses) == 1 else "PARTIAL"
    return {"status": status, "seconds": round(time.monotonic() - start, 3), "runs": results}
