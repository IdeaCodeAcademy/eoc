"""Phase 8 observation adapters. No hook or workflow text becomes a lesson."""

import json
import os
import stat
import sys
from contextvars import ContextVar
from pathlib import Path

from .memory_schema import IDENTITY, SHA, validate_input
from .platform_support import open_read, private
from .rules import EDITIONS, read_json, safe_path, valid_series
from .workflow_store import WorkflowStore, digest, verify_artifact

ORIGINS = ("quality", "workflow", "hook", "runner")
_CHECKING_CHECKPOINT = ContextVar("checking_checkpoint", default=False)
CONFIRMATIONS = {
    "root_cause": "error_pattern",
    "architecture_decision": "architecture_decision",
    "performance_improvement": "performance_finding",
    "migration_resolution": "migration_lesson",
    "developer_correction": "engineering_lesson",
    "preference": "developer_preference",
    "compatibility_incident": "review_finding",
    "verified_fix": "verified_solution",
}


def _enabled(project, origin):
    """Trust only a small operator-owned opt-in. No paths or operations come from it."""
    path = project / ".eoc" / "learning.json"
    try:
        directory = path.parent.lstat()
        if not stat.S_ISDIR(directory.st_mode) or not private(path.parent, directory, 0o022):
            return False
        info = path.lstat()
    except FileNotFoundError:
        return False
    if (not stat.S_ISREG(info.st_mode) or not private(path, info) or info.st_nlink != 1 or info.st_size > 4096):
        raise ValueError("unsafe local learning configuration")
    with os.fdopen(open_read(path), "rb") as stream:
        config = read_json(stream.read(4097).decode())
    if (not isinstance(config, dict) or set(config) != {"schema_version", "sources"}
            or type(config["schema_version"]) is not int or config["schema_version"] != 1
            or not isinstance(config["sources"], list) or any(name not in ORIGINS for name in config["sources"])):
        raise ValueError("invalid learning policy")
    return origin in config["sources"]


def auto_collect(project, origin, identifier):
    """Best-effort post-commit observer. A learning error cannot change gate outcomes."""
    try:
        project = Path(project).resolve(strict=True)
        if _enabled(project, origin):
            from .memory_store import MemoryStore

            store = MemoryStore(project)
            if store.exists:
                collect(store, **{origin: identifier})
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
        print("EOC learning skipped. Recheck the local policy, memory store and evidence.", file=sys.stderr)


def _hook_report(project, identifier):
    from .hook_store import HookStore

    store = HookStore(project)
    with store._connection() as connection:
        row = connection.execute("SELECT event, result FROM events WHERE id=?", (identifier,)).fetchone()
    if not row or not row[1]:
        raise ValueError("missing or incomplete hook evidence")
    event, report = map(read_json, row)
    if (event.get("project_id") != store.project_id or event.get("event_id") != identifier
            or event != report.get("event") or event.get("mode") in {"test", "plan", "dry_run", "replay"}
            or report.get("reused") is not False):
        raise ValueError("unusable hook observation")
    return report


def _quality_report(project, fingerprint):
    from .quality_store import get_report

    if not SHA.fullmatch(fingerprint):
        raise ValueError("expected a quality report fingerprint")
    report = get_report(project, fingerprint=fingerprint)
    if not report:
        raise ValueError("no quality report in this project")
    # Re-execution and cache reads change timings, without changing the observed check.
    results = [{k: v for k, v in row.items() if k not in {"timestamp", "duration_ms"}} for row in report["results"]]
    return {"fingerprint": fingerprint, "scope": report["scope"], "results": results, "status": report["status"]}


def _runner_report(project, identifier):
    from .local_runner import runner_results_for_quality

    result = runner_results_for_quality(project, identifier)
    if (result["execution"] != "TRUSTED_LOCAL_RUNNER" or result["request_id"] != identifier
            or result["project_id"] != WorkflowStore(project).project_id):
        raise ValueError("runner results do not belong to this request")
    return result


def _verified_tests(result):
    checks, counts = result["checks"], result["test_counts"]
    return (result["status"] == "PASS" and checks.get("run_module_tests") == "PASS"
            and checks.get("clean_install") == "PASS" and "install" in counts
            and all(row["native_methods"] > 0 and row["failures"] == row["errors"] == 0
                    and not row.get("failed_methods") and row.get("summary_observed") is not False
                    for row in counts.values()))


def _reports(project, run_id):
    from .phase7_workflow import REPORT

    store = WorkflowStore(project)
    run = store.snapshot(run_id)
    stage = run["permissions"].get("quality", {}).get("stage")
    if run["mode"] in {"DRY_RUN", "PLAN"} or not stage:
        return run, []
    rows = store.artifacts(run_id, stage)
    if any(not verify_artifact(row, project_id=store.project_id, run_id=run_id, stage_id=stage) for row in rows):
        raise ValueError("workflow evidence could not be verified")
    target = [run["task"]["version"], run["task"]["edition"]]
    return run, [row for row in rows if row["kind"] == REPORT and row["generation"] == "LOCAL_OPERATOR"
                 and row["source_revision"] == run["source_revision"] and row["content"].get("target") == target]


def resolve_evidence(project, reference):
    """Read authoritative local stores again. Never accept a caller-supplied result."""
    try:
        kind, *ids = reference.split(":")
        if not all(IDENTITY.fullmatch(item) for item in ids):
            raise ValueError("invalid ledger ID")
        if kind == "workflow" and len(ids) == 2:
            _, reports = _reports(project, ids[0])
            for report in reports:
                if report["id"] == ids[1]:
                    return digest(report)
        if len(ids) == 1:
            if kind == "quality":
                return digest(_quality_report(project, ids[0]))
            if kind == "hook":
                report = _hook_report(project, ids[0])
                if any(row.get("builtin_quality") is True and not row["cached"] for row in report["results"]):
                    return digest(report)
            if kind == "runner":
                result = _runner_report(project, ids[0])
                if _verified_tests(result):
                    return result["result_digest"]
            if kind == "checkpoint" and not _CHECKING_CHECKPOINT.get():
                from .checkpoint import CheckpointStore

                token = _CHECKING_CHECKPOINT.set(True)
                try:
                    result = CheckpointStore(project).validate(ids[0], resume=True)
                    if result["status"] == "PASS":
                        return result["context"]["digest"]
                finally:
                    _CHECKING_CHECKPOINT.reset(token)
    except (OSError, RuntimeError, ValueError, AttributeError, KeyError, TypeError) as exc:
        raise ValueError("local evidence missing, stale or invalid") from exc
    raise ValueError("unverified or unsupported local evidence")


def _ref(path, sha256):
    return {"origin": "ledger", "path": path, "sha256": sha256}


def _target(scope):
    if valid_series(scope.get("version")) and scope.get("edition") in EDITIONS:
        return {"versions": [scope["version"]], "editions": [scope["edition"]]}
    return None


def _findings(scope, results, evidence, *, correction=None):
    from .quality_catalog import load_quality_catalog

    target = _target(scope)
    if not target:
        return
    if revision := scope.get("source_revision") or scope.get("revision"):
        target["source_revision"] = revision
    gates = load_quality_catalog().gates
    seen = set()
    for row in results:
        gate, check = row.get("gate_id"), row.get("check_id")
        if (row.get("status") != "FAIL" or row.get("required") is not True or gate not in gates
                or check not in gates[gate]["checks"] or (gate, check) in seen):
            continue
        if correction and digest([gate, check, row["path"]]) not in correction["passed_checks"]:
            continue
        seen.add((gate, check))
        label = f"{gate} {check}"
        common = {**target, "gates": [gate], "rules": gates[gate]["rules"], "evidence": evidence,
                  "problem": f"A required {label} check failed in this project."}
        if correction:
            yield {**common, "type": "regression_case", "title": f"Recheck {label} after rework",
                   "summary": f"After the input changed, the same required {label} check passed on the same path.",
                   "resolution": "Verify the changed inputs and rerun the bound quality profile.",
                   "regression_test": label,
                   "limitations": "The observation establishes the check outcome only. Inspect the actual change."}
        else:
            yield {**common, "type": "review_finding", "title": f"Review {label}",
                   "summary": f"Inspect the local {label} finding and reproduce it against current source.",
                   "limitations": "No confirmed root cause or correction is inferred from this result."}


def _workflow_candidates(project, identifier):
    run, reports = _reports(project, identifier)
    if not reports:
        return
    last = reports[-1]
    current = last["content"]
    ref = _ref(f"workflow:{identifier}:{last['id']}", digest(last))
    if current["blocking"]:
        yield from _findings({**run["task"], "source_revision": last["source_revision"]}, current["findings"], [ref])
        return
    stage = run["stages"][last["stage_id"]]
    if len(reports) < 2 or stage["state"] != "COMPLETED" or not current.get("passed_checks"):
        return
    result = next((row for row in WorkflowStore(project).artifacts(identifier, last["stage_id"])
                   if row["id"] == stage["latest_artifact"] and row["kind"] == "stage-result"), None)
    if not result or result["generation"] == "SIMULATED":
        return
    content = result["content"]
    linked = content.get("quality_report_id") or content.get("observations", {}).get("quality_report_id")
    if content.get("status") != "COMPLETED" or linked != last["id"]:
        return
    earlier = reports[-2]
    failure = earlier["content"]
    if (failure["status"] == "FAIL" and current["status"] in {"PASS", "WARNING"}
            and failure["profile"] == current["profile"] and failure.get("content_fingerprint")
            and failure["content_fingerprint"] != current.get("content_fingerprint")
            and earlier["source_revision"] == last["source_revision"]):
        previous = _ref(f"workflow:{identifier}:{earlier['id']}", digest(earlier))
        yield from _findings({**run["task"], "source_revision": last["source_revision"]},
                             failure["findings"], [previous, ref], correction=current)


def _candidates(project, origin, identifier):
    path = f"{origin}:{identifier}"
    if origin == "workflow":
        yield from _workflow_candidates(project, identifier)
    elif origin == "quality":
        report = _quality_report(project, identifier)
        yield from _findings(report["scope"], report["results"], [_ref(path, digest(report))])
    elif origin == "hook":
        report = _hook_report(project, identifier)
        findings = [finding for row in report["results"] if row.get("builtin_quality") is True
                    and row["status"] == "FAIL" and not row["cached"]
                    and SHA.fullmatch(row["output"].get("fingerprint", ""))
                    for finding in row["output"]["findings"]
                    if row["operation"] == "quality:" + finding.get("gate_id", "")
                    and finding.get("gate_id") in row["gate_ids"] and finding.get("hook_id") == row["hook_id"]]
        yield from _findings(report["event"], findings, [_ref(path, digest(report))])
    elif origin == "runner":
        report = _runner_report(project, identifier)
        target = _target(report["environment"])
        if not target or not _verified_tests(report):
            return
        checks = ", ".join(sorted(report["test_counts"]))
        yield {**target, "type": "regression_case", "title": f"Repeat {checks} module tests for {report['module']}",
               "summary": "The controlled runner recorded successful, nonempty module test results.",
               "problem": "A module test selection can miss tests or execute zero methods.",
               "resolution": "Check the bound request and nonzero executed method count on each run.",
               "regression_test": checks, "modules": [report["module"]], "stages": [report["stage_id"]],
               "source_revision": report["source_revision"],
               "gates": ["QG-10"], "rules": ["EOC-TEST-004"], "evidence": [_ref(path, report["result_digest"])],
               "limitations": "Evidence covers only the bound revision, module snapshot and disposable environment."}


def _operator_observation(project, filename, confirmed):
    """Interpret a local, explicitly attested observation. No inferred cause or preference."""
    if not confirmed:
        raise ValueError("an operator must explicitly confirm the observed event")
    path = safe_path(project, filename)
    if not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("expected a local observation up to 64 KiB")
    raw = path.read_bytes()
    observation = read_json(raw.decode())
    if (not isinstance(observation, dict) or set(observation) != {"event", "memory"}
            or not isinstance(observation["event"], str)
            or observation["event"] not in CONFIRMATIONS):
        raise ValueError("unsupported operator observation")
    event = observation["event"]
    row = validate_input(observation["memory"])
    if row["type"] != CONFIRMATIONS[event] or row["scope"] != "project":
        raise ValueError("observation and project candidate type disagree")
    runner_verified = False
    if not any(ref["origin"] == "project" for ref in row["evidence"]):
        raise ValueError("operator observations require local project evidence")
    for ref in row["evidence"]:
        if event == "verified_fix" and ref["origin"] == "ledger" and ref["path"].startswith("runner:"):
            result = _runner_report(project, ref["path"].split(":", 1)[1])
            target = _target(result["environment"])
            tested = {method for counts in result["test_counts"].values() for method in counts.get("named_methods", [])}
            if (not target or not _verified_tests(result) or row["modules"] != [result["module"]]
                    or row["regression_test"] not in tested
                    or any(row[key] != value for key, value in target.items())
                    or row.get("source_revision", result["source_revision"]) != result["source_revision"]):
                raise ValueError("the controlled tests do not verify this candidate's target")
            runner_verified = True
            row["source_revision"] = result["source_revision"]
            continue
        if ref["origin"] != "project":
            raise ValueError("unapproved observation evidence")
        if not safe_path(project, ref["path"]).is_file() or ref["path"] == filename:
            raise ValueError("independent local supporting evidence is required")
    if event == "verified_fix" and not runner_verified:
        raise ValueError("a verified fix requires a successful runner reference")
    return row


def collect(store, *, quality=None, workflow=None, hook=None, runner=None, observation=None,
            confirmed=False, dry_run=False):
    """Convert one local observation into bounded, review-only records."""
    sources = [(k, v) for k, v in (("quality", quality), ("hook", hook), ("runner", runner),
                                   ("workflow", workflow), ("observation", observation)) if v is not None]
    if len(sources) != 1 or store.agent:
        raise ValueError("collection requires one operator-selected observation")
    origin, identifier = sources[0]
    if origin == "observation":
        drafts = [_operator_observation(store.project, identifier, confirmed)]
    else:
        if not isinstance(identifier, str) or not IDENTITY.fullmatch(identifier):
            raise ValueError("invalid local observation identifier")
        drafts = list(_candidates(store.project, origin, identifier))
    candidates = [validate_input(draft) for draft in drafts]
    if dry_run:
        from .memory_evidence import Evidence

        evidence = Evidence(store)
        for candidate in candidates:
            evidence.inspect(candidate, enforce=True)
    elif candidates:
        actor = "operator" if origin == "observation" else "collector"
        saved = store.add_many(candidates, origin="collector", actor=actor)
        candidates = [{key: row[key] for key in ("id", "status", "type", "title", "occurrences")}
                      for row in saved]
    return {"dry_run": dry_run, "count": len(candidates), "candidates": candidates}


def add_collect_parser(actions):
    command = actions.add_parser("collect", help="collect review candidates from one local observation")
    command.add_argument("--project", type=Path, default=Path.cwd())
    command.add_argument("--format", choices=("text", "json"), default="text")
    command.add_argument("--dry-run", action="store_true")
    command.add_argument("--confirm-observation", action="store_true")
    sources = command.add_mutually_exclusive_group(required=True)
    for origin in ORIGINS:
        sources.add_argument("--" + origin)
    sources.add_argument("--input", help="confirmed observation JSON relative to project")
    return command


def run_collect_command(args):
    from .memory_store import MemoryStore

    store = MemoryStore(args.project, root=args.root)
    report = collect(store, **{origin: getattr(args, origin) for origin in ORIGINS}, observation=args.input,
                     confirmed=args.confirm_observation, dry_run=args.dry_run)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Candidates {'previewed' if args.dry_run else 'observed'}: {report['count']}")
        for row in report["candidates"]:
            print(row.get("id", "PREVIEW"), row["type"], row["title"])
    return 0
