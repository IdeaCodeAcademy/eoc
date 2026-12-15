"""Operator-only 11C.1 reference probes. No participant commands or participant receipt imports."""

import hashlib
import json
from pathlib import Path

from .distribution import VERSION, resource_root
from .runtime_environment import Limits, names, registry, require
from .runtime_fixture import TESTS, module_version

REFERENCES = {"16.0": "OD-091", "17.0": "OD-061", "18.0": "OD-053", "19.0": "OD-033", "20.0": "OD-002"}


def protocol(versions):
    pins = registry()
    guidance = json.loads((resource_root() / "evaluations/phase-11c-guidance.json").read_bytes())["series"]
    return {v: {"task_id": REFERENCES[v], "revision": pins[v]["revision"],
                "archive_sha256": pins[v]["archive_sha256"],
                "fixtures": {i: guidance[v]["revisions"][i]["sha256"] for i in ("1", "2")}}
            for v in versions}


def collect(project: Path, sources: Path, versions, *, authorized=False):
    """Create a new private project for exactly one serial, browser-enabled matrix."""
    from .doctor import installation
    from .project_setup import project_policy
    from .runtime_matrix import validate
    from .runtime_report import render

    require(authorized is True and versions and len(set(versions)) == len(versions)
            and all(v in REFERENCES for v in versions), "Authorize an isolated Community reference suite.")
    require(project.is_absolute() and not project.exists() and not project.is_symlink(),
            "Use a fresh absolute runtime project directory.")
    for policy in (installation(), project_policy(project.parent)):
        require(not policy or "runner" in policy["components"], "This profile does not enable the local runner.")
    plan = protocol(versions)
    project.mkdir(mode=0o700)
    (project / "reference-plan.json").write_text(json.dumps(plan, sort_keys=True), encoding="utf-8")
    result = validate(project, sources, versions, Limits(), browser=True, authorized=True)
    return {"product": VERSION, "protocol": plan, "matrix": json.loads(render(result))}



def read_collection(path, digest):
    """Import a trusted operator's detached collection. A digest alone is not authentication."""
    require(path.is_file() and not path.is_symlink() and path.stat().st_size < 16_000_000,
            "Expected bounded reference observations.")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "Reference collection digest mismatch.")
    return json.loads(raw)


def _audit(row, pin):
    from . import runtime_browser
    from .runtime_matrix import COMMON, EXPECTED, _module_files
    from .runtime_probes import validate_records

    v = row["version"]
    s = row["stages"]
    database = names(row["id"])[1]
    checks = {}

    def assert_that(key, passed):
        checks[key] = bool(passed)

    assert_that("identity", row["edition"] == "community" and row["product"] == VERSION
                and row["database"] == database and row["revision"] == row["source"]["revision"] == pin["revision"]
                and row["source"]["archive_sha256"] == pin["archive_sha256"]
                and row["limits"]["concurrency"] == 1 and s["database"]["fresh"] is True)
    assert_that("fixture", {k: f["sha256"] for k, f in row["fixtures"].items()} == pin["fixtures"])
    assert_that("cleanup", row["cleanup"]["status"] == "PASS" and row["cleanup"]["workspace_removed"] is True
                and row["cleanup"]["after"] == dict.fromkeys(("containers", "networks", "volumes"), 0))
    loaded = s["standard"]
    assert_that("imports", loaded["imports_verified"] is True and loaded["outside_mounts"] == 0
                and loaded["module_paths"] == _module_files(v) and loaded["version"] == s["environment"]["version"] == v
                and loaded["database"] == database and loaded["module_sha256"].keys() == _module_files(v).keys()
                and s["environment"]["release"] == loaded["module_paths"]["odoo.release"]
                and s["environment"]["digest"] == loaded["module_sha256"]["odoo.release"]
                == registry()[v]["references"]["odoo/release.py"])
    for name in ("source", "static", "database", "environment", "security", "companies", "standard", "preservation"):
        assert_that(name, s[name]["status"] == "PASS")
    for label, rev, suite in (("install", 1, s["install"]), ("upgrade_suite", 2, s["upgrade"]["suite"])):
        assert_that(label, suite["status"] == "PASS" and suite["failures"] == suite["errors"] == 0
                    and suite["failed_methods"] == [] and suite["summary_observed"] is True
                    and suite["module_version"] == module_version(v, rev)
                    and suite["total"] >= suite["native_methods"] == len(TESTS) > 0
                    and sorted(suite["named_methods"]) == sorted("TestMatrixAsset." + k for k in TESTS))
    for label in ("seed", "upgrade", "purchase", "concurrency"):
        item = s[label]
        assert_that(label, item["status"] == "PASS" and item["version"] == v and item["database"] == database
                    and item["stage"] == label and COMMON | EXPECTED[label] <= item["checks"].keys()
                    and all(val is True for val in item["checks"].values()))
    seed = s["seed"]["records"]
    validate_records(seed)
    assert_that("persistence", s["preservation"]["identical"] is True and s["upgrade"]["records"] == seed)
    cases = s["purchase"]["cases"]
    assert_that("boundary", len(cases) == 8 and all(c["observed"] == c["expected"] for c in cases)
                and {c["name"]: c["observed"] for c in cases if c["name"] in ("below", "equal", "above")} ==
                {"below": "purchase", "equal": "to approve", "above": "to approve"})
    races = s["concurrency"]["transactions"]
    assert_that("transactions", len(races) == 4 and {x["name"] for x in races}
                == {"activation", "duplicate", "lifecycle", "update"} and all(
                    x["overlap_ms"] > 0 and len(x["workers"]) == 2
                    and all(len({worker[k] for worker in x["workers"]}) == 2 for k in ("backend", "transaction"))
                    for x in races))
    b = s["browser"]
    attempt, = b["attempts"]
    assert_that("browser", b["status"] == attempt["status"] == "PASS"
                and attempt["checks"].keys() == runtime_browser.CHECKS
                and all(x is True for x in attempt["checks"].values())
                and attempt["page_errors"] == attempt["addon_errors"] == 0)
    runtime_browser.confirm(attempt, {"identity": {k: row[k] for k in ("id", "version", "revision", "database")},
                                     "info": {"company_ids": [seed[0]["company_pk"], seed[2]["company_pk"]]},
                                     "iteration": 1, "delay": False})
    runtime_browser.assess(attempt, len(runtime_browser.mapped_references(row)))
    return checks


def evaluate(collection, tasks):
    """Grade only the named reference probes. Never infer participant results from these cases."""
    versions = [v for v in REFERENCES if REFERENCES[v] in tasks]
    plan = protocol(versions)
    matrix = collection["matrix"]
    runs = matrix["runs"]
    require(bool(versions) and collection["product"] == VERSION and collection["protocol"] == plan
            and sorted(r["version"] for r in runs) == versions
            and len({r["id"] for r in runs}) == len({r["database"] for r in runs}) == len(runs),
            "Reference provenance or task selection mismatch.")
    results = []
    for row in runs:
        v = row["version"]
        task = tasks[REFERENCES[v]]
        require(task["id"] == REFERENCES[v] and task["version"] == v
                and task["edition"] == "community" and task["split"] == "development"
                and task["source"]["revision"] == plan[v]["revision"], "Invalid calibration task binding.")
        s = row.get("stages", {})
        web = s.get("browser", {})
        sample = (web.get("attempts") or [{}])[0]
        try:
            checks = _audit(row, plan[v])
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            checks = {"complete_independent_evidence": False}
        status = row["status"] if row["status"] in ("PASS", "FAIL", "BLOCKED", "PARTIAL") else "FAIL"
        if not all(checks.values()) and status != "BLOCKED":
            status = "FAIL"
        results.append({
            "task_id": task["id"], "snapshot": task["snapshot"], "version": v, "revision": plan[v]["revision"],
            "fixture_sha256": plan[v]["fixtures"], "run_id": row["id"], "database": row["database"],
            "status": status, "checks": checks, "seconds": row.get("seconds"), "browser": web.get("status"),
            "console": sample.get("error_categories"), "addon_errors": sample.get("addon_errors"),
            "page_errors": sample.get("page_errors"), "evidence_sha256": hashlib.sha256(
                json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
            "install_named": s.get("install", {}).get("native_methods"),
            "upgrade_named": s.get("upgrade", {}).get("suite", {}).get("native_methods"),
            "install_total": s.get("install", {}).get("total"), "upgrade_total": s.get("upgrade", {}).get("suite", {}).get("total"),
            "cleanup": row.get("cleanup", {}).get("status"), "stages_s": {k: m.get("seconds") for k, m in s.items()},
            "peak_probe_bytes": row.get("peak_probe_bytes"),
            "risk": "Rapid unscheduled actions can leave a stale badge." if v in ("17.0", "18.0") else None,
        })
    status = "PASS" if matrix["status"] == "PASS" and all(x["status"] == "PASS" for x in results) else (
        "FAIL" if any(x["status"] == "FAIL" for x in results) else "PARTIAL")
    return {"status": status, "rows": results, "seconds": matrix["seconds"], "edition": "community",
            "scope": "Generated reference fixtures only. No participant submission was run."}

