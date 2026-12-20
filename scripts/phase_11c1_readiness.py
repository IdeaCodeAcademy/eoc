"""Evaluate reviewed Phase 11C.1 receipts offline. This report grants no authority."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eoc import runtime_browser as browser
from eoc.distribution import VERSION
from eoc.runtime_environment import DIGEST, names, registry
from eoc.runtime_fixture import TESTS, module_version
from eoc.runtime_matrix import COMMON, EXPECTED, MAPPING, STAGES, _module_files
from eoc.runtime_probes import validate_records

TARGETS = {"16.0": 3, "17.0": 10, "18.0": 10, "19.0": 10, "20.0": 3}
PLATFORMS = ("macos-arm64", "macos-intel", "linux-x86_64", "windows-amd64")
LOCAL = ("lint", "offline", "installation", "limitations")
PLATFORM = ("native", "installation", "rollback")
ENTERPRISE = ("authorization", "runtime", "workflows")
PRODUCTION = ("integrity", "authenticity", "recovery", "approvals", "integrations", "critical_clear")
STATUSES = {"PASS", "FAIL", "PARTIAL", "BLOCKED", "NOT_RUN", "UNVERIFIED"}


def require(condition):
    if not condition:
        raise ValueError("Invalid readiness evidence.")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def load(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 32 * 1024 * 1024)
    raw = path.read_bytes()
    data = json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: require(False))
    require(isinstance(data, dict))
    return data, hashlib.sha256(raw).hexdigest()


def reviewed(data, keys):
    require(isinstance(data, dict) and data.keys() <= set(keys))
    checks = {}
    for key in keys:
        row = data.get(key, {"status": "NOT_RUN"})
        require(isinstance(row, dict) and row.keys() <= {"status", "sha256"} and row.get("status") in STATUSES)
        if row["status"] == "PASS" or "sha256" in row:
            require(isinstance(row.get("sha256"), str) and DIGEST.fullmatch(row["sha256"]))
        checks[key] = row["status"]
    return checks


def outcome(statuses):
    values = set(statuses)
    if "FAIL" in values:
        return "FAIL"
    if values == {"PASS"}:
        return "PASS"
    if "PARTIAL" in values and values <= {"PASS", "PARTIAL"}:
        return "PARTIAL"
    return "BLOCKED"


def probe(item, stage, run):
    checks = item["checks"]
    require(item["stage"] == stage and item["version"] == run["version"] and item["database"] == run["database"]
            and item["addon_version"] == module_version(run["version"], 1 if stage == "seed" else 2)
            and COMMON | EXPECTED[stage] <= checks.keys() and all(value is True for value in checks.values()))


def runtime(run, pin, source_ids):
    stages = run["stages"]
    required = [s for s in STAGES if s != "transfer" or run["version"] == "20.0"]
    checks = {s: stages.get(s, {}).get("status", "NOT_RUN") for s in required}
    checks.update(run=run["status"], cleanup=run.get("cleanup", {}).get("status", "NOT_RUN"))
    status = outcome(checks.values())
    if status != "PASS":
        return status
    version = run["version"]
    env, loaded = stages["environment"], stages["standard"]
    digest = pin["references"]["odoo/release.py"]
    require(run["edition"] == "community" and run["product"] == VERSION
            and run["limits"]["concurrency"] == 1 and run["cleanup"]["workspace_removed"] is True
            and run["cleanup"]["after"] == {"containers": 0, "networks": 0, "volumes": 0}
            and env["release"] == "/opt/community/odoo/release.py"
            and run["revision"] == run["source"]["revision"] == pin["revision"]
            and run["source"]["archive_sha256"] == pin["archive_sha256"]
            and run["database"] == names(run["id"])[1] == loaded["database"]
            and stages["database"]["fresh"] is True and stages["preservation"]["identical"] is True
            and loaded["imports_verified"] is True and loaded["outside_mounts"] == 0
            and loaded["module_paths"] == _module_files(version)
            and env["version"] == loaded["version"] == version
            and env["digest"] == loaded["module_sha256"]["odoo.release"] == digest)
    for name in ("seed", "upgrade", "concurrency", "purchase"):
        probe(stages[name], name, run)
    validate_records(stages["seed"]["records"])
    validate_records(stages["upgrade"]["records"])
    require(stages["seed"]["record_count"] == stages["upgrade"]["record_count"] == 3
            and stages["seed"]["records"] == stages["upgrade"]["records"])
    for revision, suite in enumerate((stages["install"], stages["upgrade"]["suite"]), 1):
        require(suite["status"] == "PASS" and suite["errors"] == suite["failures"] == 0
                and suite["module_version"] == module_version(version, revision)
                and suite["summary_observed"] is True and suite["failed_methods"] == []
                and type(suite["total"]) is int and suite["total"] >= suite["native_methods"] == len(TESTS)
                and sorted(suite["named_methods"]) == sorted("TestMatrixAsset." + test for test in TESTS))
    if version == "20.0":
        mapping = stages["transfer"]["directions"]
        require(set(mapping) == set(MAPPING))
        for source, item in mapping.items():
            probe(item, "transfer", run)
            require(item["status"] == "PASS" and item["source_run"] in source_ids[source]
                    and item["source_revision"] == source_ids[source][item["source_run"]])
    return "PASS"


def attempt(run, item, iteration, used):
    """Replay the same transition contract on each attempt, including earlier failures."""
    seed = run["stages"]["seed"]["records"]
    pair = [seed[0]["company_pk"], seed[2]["company_pk"]]
    identity = {k: run[k] for k in ("id", "version", "revision", "database")}
    require(item["status"] == "PASS" and item["checks"].keys() == browser.CHECKS
            and all(value is True for value in item["checks"].values())
            and item["addon_errors"] == item["page_errors"] == 0 and type(item["retries"]) is int)
    browser.confirm_console(item, run["version"])
    browser.confirm(item, {"identity": identity, "iteration": iteration, "info": {"company_ids": pair},
                           "delay": iteration == 2})
    require(browser.assess(item, len(browser.mapped_references(run)))["status"] == "PASS")
    key = (run["database"], item["states"][0]["record_id"])
    require(key not in used and all(key[1] != record["row_id"] for record in seed))
    used.add(key)


def series(runs, pin, target, source_ids):
    seen, records, results = set(), set(), []
    counts = dict.fromkeys(sorted(STATUSES), 0)
    attempted = passed = streak = 0
    for run in runs:
        try:
            status = runtime(run, pin, source_ids)
            if run["database"] in seen:
                status = "FAIL"
            if run["stages"]["database"].get("fresh") is True:
                seen.add(run["database"])
        except (KeyError, ValueError, TypeError, AttributeError):
            status = "FAIL"
        results.append(status)
        group = run["stages"].get("browser", {})
        items = group.get("attempts", [])
        if group.get("status") == "PASS":
            if not items or len(items) != group.get("planned") or len(items) != run.get("browser_iterations"):
                results.append("FAIL")
            elif len(items) != min(target, 5):
                # Single-run smoke results cannot supply the used-database and controlled-delay scenarios.
                results.append("NOT_RUN")
        for index, item in enumerate(items, 1):
            attempted += 1
            state = item.get("status")
            if state != "PASS" and state in STATUSES:
                counts[state] += 1
                results.append(state)
                streak = 0
                continue
            try:
                attempt(run, item, index, records)
            except (KeyError, ValueError, IndexError, TypeError, AttributeError):
                results.append("FAIL")
                counts["FAIL"] += 1
                streak = 0
            else:
                counts["PASS"] += 1
                passed += 1
                streak += 1
    minimum = 2 if target == 10 else 1
    if streak < target or len(seen) < minimum:
        results.append("NOT_RUN")
    return {"status": outcome(results) if runs else "NOT_RUN", "attempts": attempted, "passes": passed,
            "attempt_statuses": counts, "consecutive": streak, "required": target,
            "fresh_databases": len(seen), "required_databases": minimum}


def evaluate(matrices, evidence):
    require(evidence.keys() <= {*LOCAL, "platforms", "enterprise", "production"})
    groups = {v: [] for v in TARGETS}
    for matrix in matrices:
        require(matrix.get("status") in STATUSES and isinstance(matrix.get("runs"), list))
        for run in matrix["runs"]:
            require(run["version"] in groups and run["status"] in STATUSES)
            groups[run["version"]].append(run)
    ids = {v: {r["id"]: r.get("revision") for r in runs} for v, runs in groups.items()}
    pins = registry()
    versions = {v: series(groups[v], pins[v], target, ids) for v, target in TARGETS.items()}
    local = reviewed({k: evidence[k] for k in LOCAL if k in evidence}, LOCAL)
    local["matrix"] = outcome(m["status"] for m in matrices)
    local.update({v: row["status"] for v, row in versions.items()})
    all_ids = [r["id"] for runs in groups.values() for r in runs]
    if len(all_ids) != len(set(all_ids)):
        local["unique_runs"] = "FAIL"
    stability = outcome([local["matrix"], local.get("unique_runs", "PASS"),
                         *(local[version] for version in TARGETS)])
    hosts = evidence.get("platforms", {})
    require(isinstance(hosts, dict) and hosts.keys() <= set(PLATFORMS))
    cross = {f"{name}.{k}": v for name in PLATFORMS for k, v in reviewed(hosts.get(name, {}), PLATFORM).items()}
    profiles = {}
    previous = None
    for name, checks in (
        ("COMMUNITY_LOCAL_ALPHA", local),
        ("COMMUNITY_CROSS_PLATFORM", cross),
        ("ENTERPRISE_READY", reviewed(evidence.get("enterprise", {}), ENTERPRISE)),
        ("PRODUCTION_READY", reviewed(evidence.get("production", {}), PRODUCTION)),
    ):
        if previous:
            checks[previous] = "PASS" if profiles[previous]["status"] == "PASS" else "BLOCKED"
        profiles[name] = {"status": outcome(checks.values()), "checks": checks}
        previous = name
    return {"product": VERSION, "stability": stability, "profiles": profiles, "versions": versions,
            "scope": "Reviewed local evidence only. No publication, deployment or phase transition authorization."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--matrix", required=True, action="append", type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--require-stability", action="store_true",
                        help="Exit 1 after reporting unless the complete browser and runtime cohort passes")
    args = parser.parse_args()
    try:
        docs = [load(path) for path in args.matrix]
        evidence, digest = load(args.evidence)
        result = evaluate([doc for doc, _ in docs], evidence)
        result.update(matrix_sha256=[sha for _, sha in docs], evidence_sha256=digest)
        text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(text)
        print(text, end="")
        if args.require_stability and result["stability"] != "PASS":
            raise SystemExit(1)
    except (KeyError, AttributeError, ValueError, TypeError, OSError, RecursionError):
        parser.error("Invalid evidence, unreadable input or unavailable output. Use a new output path.")


if __name__ == "__main__":
    main()
