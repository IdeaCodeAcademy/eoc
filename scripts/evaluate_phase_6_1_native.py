"""Opt-in native Codex validation for the fixed, disposable Phase 6.1 workflow."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/phase-6-1-asset-register"
WORKFLOW = "asset-evaluation-native-asset-register"
ENVIRONMENT = {"HOME", "PATH", "TMPDIR", "USER", "LOGNAME", "LANG", "LC_ALL", "CODEX_HOME"}
CONFIG_OPTIONS = ("features.shell_tool=false", 'web_search="disabled"')
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from eoc.native_recovery import (
    native_coordinator_thread,
    record_native_observation,
    recover_native_result,
    reserve_native_attempt,
)
from eoc.native_validation import (
    coordinator_evidence,
    read_events,
    sha256,
    verify_child_events,
    workspace_rollouts,
)
from eoc.workflow_catalog import load_workflow_catalog
from eoc.workflow_engine import (
    export_stage_package,
    import_stage_result,
    normalize_task,
    resume_workflow,
    start_workflow,
    workflow_report,
)
from eoc.workflow_store import WorkflowStore, verify_artifact


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def environment():
    return {key: value for key, value in os.environ.items() if key in ENVIRONMENT}


def check_workspace(path):
    root = path.resolve(strict=True)
    temp_roots = {Path(tempfile.gettempdir()).resolve(), Path("/tmp").resolve()}
    if (not root.is_dir() or root == ROOT or root.is_relative_to(ROOT)
            or not any(root != temp and root.is_relative_to(temp) for temp in temp_roots)
            or not (root / ".git").is_dir() or (root / ".git").is_symlink() or root.stat().st_mode & 0o077):
        raise ValueError("use a private temporary directory initialized as a standalone Git repository")
    return root


def authenticate(binary, root):
    env = environment()
    auth = subprocess.run([binary, "login", "status"], cwd=root, env=env, capture_output=True, check=False, timeout=8)
    if auth.returncode or b"using chatgpt" not in (auth.stdout + auth.stderr).lower():
        raise ValueError("no existing authenticated ChatGPT session was verified")
    return {"cli": subprocess.check_output([binary, "--version"], cwd=root, env=env, timeout=8).decode().strip(),
            "authentication": "CHATGPT"}


def git_state(root):
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, env=environment(), timeout=8,
    )
    snapshot = {}
    for name in sorted(set(filter(None, paths.split(b"\0")))):
        path = root / os.fsdecode(name)
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("unexpected workspace symlink")
        if path.exists() and (not path.is_file() or path.stat().st_size > 4 * 1024 * 1024):
            raise ValueError("unexpected workspace evidence file or size")
        snapshot[name] = sha256(path.read_bytes()) if path.is_file() else None
    return snapshot


def run_role(binary, root, stage, role, context, fields, brief, previous=None, *, recovery=None):
    task_name = f"asset_{stage}"
    prompt = (
        f"EOC Phase 6.1 disposable synthetic evaluation. Call native spawn_agent exactly once with "
        f"agent_type {role}, task_name {task_name}, and fork_turns none. "
        "Give the child the actual text below, including the complete approval boundary, prior artifact, "
        "and requirements. Ask it to return plain JSON in its final message. "
        "The artifact language is English. It must be a JSON object with the exact keys "
        f"{json.dumps(fields)}, each containing a nonempty array of short strings. "
        "Use collaboration notifications and wait for the child's final response. Do not act as the child. "
        "Do not modify the workspace or use shell, external communication, credentials, or other tools. "
        "The child must also avoid shell and workspace changes.\n"
        f"Stage instructions:\n{brief}\n\n"
        f"Phase 6 stage context:\n{context}\n\n"
        f"Admitted predecessor:\n{json.dumps(previous, ensure_ascii=False)}"
    ).encode()
    if len(prompt) > 96 * 1024:
        raise ValueError("bounded hosted input exceeds the size limit")
    trust = f'projects={{{json.dumps(str(root))} = {{trust_level="trusted"}}}}'
    args = [binary, "exec", "--sandbox", "read-only", "--json", "-c", trust]
    for option in CONFIG_OPTIONS:
        args.extend(("-c", option))
    event_path = root / f"{stage}.events.jsonl"
    if event_path.exists():
        raise ValueError("the stage already has an invocation attempt in this workspace")
    if recovery is not None:
        store, run_id, stage_id = recovery
        if store.root != root.resolve():
            raise ValueError("the native coordinator and workflow ledger must share a workspace")
        dispatch = reserve_native_attempt(store, run_id, stage_id, prompt, f"/root/{task_name}")
        if dispatch["status"] != "RESERVED":
            return {"status": "BLOCKED", "role": role, "native_recovery": dispatch}, None
        prompt = dispatch["prompt"]
    timestamp = datetime.now(UTC).isoformat()
    start = time.perf_counter()
    before = git_state(root)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as error:
        try:
            exit_code = subprocess.run(args + ["-"], cwd=root, env=environment(), input=prompt, stdout=out, stderr=error,
                                       check=False, timeout=240).returncode
        except subprocess.TimeoutExpired:
            exit_code = 124
        ended_at = datetime.now(UTC).isoformat()
        out.seek(0)
        observed = out.read(1_048_577)
    after = git_state(root)
    if len(observed) > 1_048_576:
        raise ValueError("Codex event output exceeds the bounded evidence limit")
    event_path.write_bytes(observed)
    metadata = {"input_sha256": sha256(prompt), "exit_code": exit_code, "coordinator_started_at_utc": timestamp,
                "duration_seconds": round(time.perf_counter() - start, 3), "workspace_git_unchanged": before == after}
    if recovery is not None:
        attempt_id = dispatch["attempt_id"]
        metadata.update(native_attempt_id=attempt_id, coordinator_ended_at_utc=ended_at)
    write(root / f"{stage}-run.json", metadata)
    if recovery is not None:
        observation = record_native_observation(
            store, run_id, stage_id, attempt_id, read_events(event_path), prompt_sha256=metadata["input_sha256"],
            exit_code=exit_code, workspace_unchanged=before == after, ended_at=ended_at,
        )
        report = {**metadata, "coordinator": coordinator_evidence(read_events(event_path)), "role": role,
                  "native_recovery": observation, "status": "BLOCKED"}
        if observation["status"] != "OBSERVED":
            return report, None
        decision = recover_registered_role(root, run_id, stage_id, attempt_id)
        report["native_recovery"] = decision
        if decision["status"] != "ADMITTED":
            return report, None
        rows = {row["id"]: row for row in store.artifacts(run_id, stage_id)}
        receipt = rows[decision["receipt_id"]]["content"]
        report.update(receipt["proof"], ledger_result_artifact_id=decision["artifact_id"])
        return report, rows[decision["artifact_id"]]["content"]["outputs"]
    return evidence(root, event_path, role, fields, metadata)


def recover_registered_role(root, run_id, stage_id, attempt_id):
    """Use the current local child rollouts without starting a Codex process."""
    store = WorkflowStore(root)
    parent = native_coordinator_thread(store, run_id, stage_id, attempt_id)
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    try:
        candidates = workspace_rollouts(codex_home, root, parent=parent) if parent else ()
    except (ValueError, OSError, sqlite3.Error):
        candidates = ()
    return recover_native_result(store, run_id, stage_id, attempt_id, (read_events(path) for path in candidates))


def evidence(root, event_path, role, fields, info):
    coordinator = coordinator_evidence(read_events(event_path))
    blocked = {**info, "coordinator": coordinator, "role": role, "status": "BLOCKED"}
    if not coordinator["thread_id"]:
        return {**blocked, "reason": "The CLI did not report a coordinator identity."}, None
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    try:
        candidates = workspace_rollouts(codex_home, root)
        results = [verify_child_events(read_events(path), workspace=root, parent=coordinator["thread_id"],
                                       role=role, fields=fields) for path in candidates]
    except (ValueError, OSError, sqlite3.Error):
        return {**blocked, "reason": "The host did not expose a supported workspace rollout index."}, None
    matches = [(report, artifact) for report, artifact in results if report["status"] == "EXECUTED"]
    if len(matches) != 1:
        return {**blocked, "reason": f"Expected one verifiable native child for this role, found {len(matches)}."}, None
    result, artifact = matches[0]
    return {**info, "coordinator": coordinator, **result}, artifact


def _report(project, store, run_id, calls, start):
    audit = workflow_report(store, run_id)
    audit["events"] = store.history(run_id)
    audit["approval_records"] = store.approvals(run_id)
    audit["phase_5_handoffs"] = [row for row in store.artifacts(run_id) if row["kind"] == "incoming-handoffs"]
    audit["native_calls"] = calls
    gate = audit["stages"]["approve-design"]["state"]
    audit["controlled_build"] = "WAITING_FOR_HUMAN_APPROVAL" if gate == "WAITING_APPROVAL" else "NOT_REACHED"
    audit["database_bytes"] = store.path.stat().st_size
    audit["artifact_content_bytes"] = sum(
        len(json.dumps(row["content"], ensure_ascii=False, sort_keys=True).encode()) for row in store.artifacts(run_id)
    )
    audit["evaluation_elapsed_seconds"] = round(time.perf_counter() - start, 3)
    write(project / "phase-6-1-workflow-audit.json", audit)
    return audit


def run_workflow(binary, root, brief, analyst_prefix=None, *, enable_timeout_recovery=False):
    started = time.perf_counter()
    host = authenticate(binary, root)
    for filename in ("task.json", "workflows.local.yaml"):
        shutil.copyfile(SAMPLE / filename, root / filename)
    shutil.copytree(SAMPLE / "workflows", root / "workflows", dirs_exist_ok=True)
    catalog = load_workflow_catalog(ROOT, project=root, extension_config="workflows.local.yaml")
    task = normalize_task(json.loads((root / "task.json").read_text(encoding="utf-8")))
    store = WorkflowStore(root)
    run, _ = start_workflow(catalog, store, task, workflow=WORKFLOW, mode="MANUAL")
    run_id = run["id"]
    previous = None
    calls = {"host": host}
    instructions = {
        "analysis": "Specify the supplied asset requirements, acceptance criteria, business rules and scenarios.",
        "research": brief,
        "design": "Design the disposable addon from the admitted analyst and research artifacts. Keep Community scope. "
                  "Provide module structure, data model, security design, dependencies and test strategy. "
                  "State that a valid approval for this specific design is pending.",
    }
    for spec in run["plan"]["stages"][:3]:
        stage, role, fields = spec["id"], spec["agent"], spec["required_outputs"]
        snapshot = resume_workflow(ROOT, store, catalog, run_id)
        if snapshot["stages"][stage]["state"] != "WAITING_INPUT":
            break
        package = export_stage_package(store, run_id, stage)
        identity = package["identity"]
        if stage == "analysis" and analyst_prefix:
            trace = root / f"{analyst_prefix}.events.jsonl"
            meta = json.loads((root / f"{analyst_prefix}-run.json").read_text(encoding="utf-8"))
            meta["input_sha256"] = sha256((root / f"{analyst_prefix}-input.txt").read_bytes())
            report, artifact = evidence(root, trace, role, fields, meta)
            report["input_route"] = "Standalone analyst probe imported after independent host verification."
        else:
            report, artifact = run_role(
                binary, root, stage, role, package["context"], fields,
                instructions[stage], previous, recovery=(store, run_id, stage) if enable_timeout_recovery else None,
            )
            report["input_route"] = "Phase 6 manual package and admitted predecessor output."
        calls[stage] = report
        if artifact is None or report.get("workspace_git_unchanged") is False:
            break
        sha = report["raw_output_sha256"]
        reference = f"evidence/{stage}-{sha}.json"
        if "ledger_result_artifact_id" not in report:
            import_stage_result(store, run_id, stage, {
                **identity, "schema_version": 1, "outputs": artifact,
                "evidence": [{"reference": reference, "description": "Verified native child final message SHA-256."}],
            })
        rows = store.artifacts(run_id)
        accepted = next(row for row in reversed(rows) if row["stage_id"] == stage
                        and row["generation"] == "MANUAL_PROVIDED")
        if not verify_artifact(accepted, project_id=store.project_id, run_id=run_id, stage_id=stage):
            raise ValueError("admitted artifact failed integrity verification")
        previous = {"stage": stage, "artifact_id": accepted["id"], "artifact_hash": accepted["hash"],
                    "source_child": report["child_thread_id"], "outputs": artifact}
        if stage == "research":
            previous["analysis"] = next(
                row["content"]["outputs"] for row in rows
                if row["stage_id"] == "analysis" and row["generation"] == "MANUAL_PROVIDED"
            )
        (root / "evidence").mkdir(exist_ok=True)
        write(root / reference, artifact)
        write(root / f"{stage}-handoff.json", previous)
        _report(root, store, run_id, calls, started)
    resume_workflow(ROOT, store, catalog, run_id)
    return _report(root, store, run_id, calls, started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--research-brief", type=Path,
                        help="public, read-only synthetic source evidence already verified by the operator")
    parser.add_argument("--allow-hosted-chatgpt", action="store_true")
    parser.add_argument("--analyst-prefix", help="optional independently verified prior analyst probe in the workspace")
    parser.add_argument("--enable-timeout-recovery", action="store_true", help="reserve and reconcile the native attempt in the workflow ledger")
    parser.add_argument("--recover-attempt", nargs=3, metavar=("RUN_ID", "STAGE_ID", "ATTEMPT_ID"),
                        help="reconcile the named recorded dispatch locally without a hosted invocation")
    args = parser.parse_args()
    if args.recover_attempt:
        if args.enable_timeout_recovery or args.research_brief or args.analyst_prefix or args.allow_hosted_chatgpt:
            parser.error("a recorded attempt is recovered separately from hosted execution")
        try:
            verdict = recover_registered_role(check_workspace(args.workspace), *args.recover_attempt)
        except (OSError, ValueError) as error:
            print(f"BLOCKED: {error}", file=sys.stderr)
            return 2
        print(json.dumps(verdict, indent=2))
        return 0 if verdict["status"] in {"ADMITTED", "DUPLICATE"} else 2
    if args.research_brief is None:
        parser.error("hosted execution requires a research brief")
    if not args.allow_hosted_chatgpt:
        parser.error("explicit hosted subscription test authorization is required")
    binary = shutil.which("codex")
    if binary is None:
        parser.error("Codex CLI is unavailable")
    if args.analyst_prefix and not re.fullmatch(r"[a-z0-9-]+", args.analyst_prefix):
        parser.error("invalid analyst probe prefix")
    try:
        root = check_workspace(args.workspace)
        facts = args.research_brief.read_text(encoding="utf-8")
        if not 1 <= len(facts.encode()) <= 8192:
            raise ValueError("the version evidence brief must be 1–8192 bytes")
        result = run_workflow(binary, root, facts, args.analyst_prefix,
                              enable_timeout_recovery=args.enable_timeout_recovery)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"run_id": result["run_id"], "state": result["state"], "stages": result["stages"]}, indent=2))
    return 0 if result["state"] == "WAITING_APPROVAL" else 2


if __name__ == "__main__":
    sys.exit(main())
