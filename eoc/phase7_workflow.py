"""Connect workflow admission with deterministic hooks and trusted QA results."""


from .distribution import resource_root
from .input_validation import require_shape
from .quality_catalog import BUILTINS, load_quality_catalog
from .quality_scope import MODULE
from .task_status import portable_text
from .workflow_store import digest, verify_artifact

ROOT = resource_root()
BINDING = "workflow-quality-runner-binding"
REPORT = "workflow-quality-report"
CHECKPOINTS = {
    "source_discovery": ("before_discovery", "after_discovery"),
    "odoo-architect": ("before_design", "after_design"),
    "odoo-module-developer": ("before_implementation", None),
    "odoo-qa-engineer": ("before_test", "after_test"),
}


def validate_policy(project, plan, value, mode):
    if not isinstance(value, dict) or set(value) - {
        "profile", "module", "stage", "rework_target", "organization_config", "project_config",
    }:
        raise ValueError("invalid workflow quality policy")
    if mode in {"PLAN", "DRY_RUN"}:
        raise ValueError("workflow quality enforcement requires an actual execution mode")
    if not isinstance(value.get("module"), str) or not MODULE.fullmatch(value["module"]):
        raise ValueError("workflow quality requires an explicit Odoo addon identity")
    catalog = load_quality_catalog(project=project, organization_config=value.get("organization_config"),
                                   project_config=value.get("project_config"))
    if not isinstance(value.get("profile"), str) or value["profile"] not in catalog.profiles:
        raise ValueError("workflow quality profile does not exist")
    stages = {item["id"]: item for item in plan["stages"]}
    stage_id = value.get("stage")
    require_shape(isinstance(stage_id, str), "workflow quality requires an explicit stage")
    stage = stages.get(stage_id)
    if not stage or stage["type"] == "approval" or not stage.get("included", True):
        raise ValueError("workflow quality requires an included executable stage")
    if (target := value.get("rework_target")) is not None:
        from .native_rework import REVIEWERS
        from .workflow_engine import _descendants

        if (mode != "MANUAL" or not isinstance(target, str) or target not in stages
                or stages[target]["type"] != "agent" or stage.get("agent") not in REVIEWERS
                or stage_id == target or stage_id not in _descendants(plan, {target})):
            raise ValueError("quality rework requires a pending QA/review stage downstream of an implementation")


def bind_runner_evidence(store, run_id, stage_id, request_id, *, actor="operator"):
    """Only the local ledger can supply evidence for the current QA admission."""
    from .local_runner import runner_results_for_quality
    from .workflow_engine import TERMINAL

    if not portable_text(actor) or actor.startswith(("odoo-", "agent:")):
        raise ValueError("a local operator must bind runner evidence")

    def bind(run, tx):
        config = run["permissions"].get("quality", {})
        stage = run["stages"].get(stage_id, {})
        if (stage_id != config.get("stage") or stage.get("state") != "WAITING_INPUT"
                or run["state"] in TERMINAL | {"PAUSED"}):
            raise ValueError("runner evidence requires a waiting, quality-protected stage")
        result = runner_results_for_quality(store.root, request_id, root=ROOT)
        if (result["workflow_run_id"], result["stage_id"], result["module"], result["source_revision"]) != (
                run_id, stage_id, config["module"], run["source_revision"]):
            raise ValueError("runner result does not match this workflow quality stage")
        content = {"request_id": request_id, "result_digest": result["result_digest"],
                   "package_id": stage["latest_artifact"], "module_sha256": result["module_sha256"]}
        for existing in tx.artifacts(stage_id):
            if existing["kind"] == BINDING and existing["content"] == content:
                return existing
        artifact = tx.artifact(stage_id, BINDING, content, revision=run["source_revision"], generation="LOCAL_OPERATOR")
        tx.event("quality_runner_bound", stage=stage_id, reason="Bound verified local runner evidence",
                 evidence=[artifact["id"]])
        return artifact

    return store.transact(run_id, bind, actor=actor, reason="Bind current project runner evidence")


def _runtime_request(run, tx, stage):
    for row in reversed(tx.artifacts(stage)):
        if (row["kind"] == BINDING and verify_artifact(row, project_id=run["project_id"], run_id=run["id"], stage_id=stage)
                and row["content"]["package_id"] == run["stages"][stage]["latest_artifact"]):
            return row["content"]["request_id"]
    return None


def guard(run, tx, spec, *, allow_rework=False):
    """Record and enforce the selected profile at the actual admission point."""
    from .quality import run_quality

    config = run["permissions"].get("quality", {})
    stage = spec["id"]
    if config.get("stage") != stage:
        return None
    purpose = "verification" if spec.get("agent") == "odoo-qa-engineer" else "release"
    try:
        report = run_quality(tx.project, module=config["module"], profile=config["profile"],
                             version=run["task"]["version"], edition=run["task"]["edition"],
                             revision=run["source_revision"], source_config=run["task"].get("source_config"),
                             organization_config=config.get("organization_config"),
                             project_config=config.get("project_config"),
                             runtime_request_id=_runtime_request(run, tx, stage), catalog_root=ROOT, persist=False,
                             workflow_run_id=run["id"], stage_id=stage, purpose=purpose,
                             query=" ".join(run["task"]["objective"].split())[:500].strip())
        pending = [row for row in report["results"] if row["required"] and row["status"] in {"FAIL", "BLOCKED", "NOT_RUN"}]
        summary = {key: report[key] for key in ("status", "profile", "fingerprint", "summary")}
        summary.update(blocking=report["blocking"], purpose=purpose, findings=pending[:100],
                       total_blocking_findings=len(pending),
                       target=[report["scope"]["version"], report["scope"]["edition"]],
                       content_fingerprint=report["scope"]["content_fingerprint"],
                       passed_checks=sorted({digest([row["gate_id"], row["check_id"], row["path"]])
                                             for row in report["results"]
                                             if row["required"] and row["status"] == "PASS"})[:512])
    except (OSError, ValueError, RuntimeError):
        pending = []
        summary = {"status": "BLOCKED", "profile": config["profile"], "purpose": purpose,
                   "blocking": True, "findings": [], "reason": "Quality evidence could not be evaluated"}
    artifact = tx.artifact(stage, REPORT, summary, revision=run["source_revision"], generation="LOCAL_OPERATOR")
    tx.learning_events.append(("workflow", run["id"]))
    tx.event("workflow_quality_checked", stage=stage, reason="Evaluated required quality before dependent completion",
             evidence=[artifact["id"]], details={"status": summary["status"]})
    if allow_rework and config.get("rework_target") and any(row["status"] == "FAIL" for row in pending):
        _rework(run, tx, stage, config["rework_target"], artifact)
    return artifact


def _rework(run, tx, stage, target, report):
    from .native_rework import FINDINGS, apply_review_rework
    from .workflow_engine import _descendants

    implementation = run["stages"][target]["latest_artifact"]
    package = run["stages"][stage]["latest_artifact"]
    target_spec = next(item for item in run["plan"]["stages"] if item["id"] == target)
    rows = [row for row in report["content"]["findings"] if row["status"] == "FAIL"]
    findings = tx.artifact(stage, FINDINGS, {
        "status": "CHANGES_REQUIRED", "implementation_artifact_id": implementation,
        "review_package_id": package, "quality_report_id": report["id"], "target_role": target_spec["agent"],
        "findings": rows, "instruction": "Correct the smallest scoped cause and revalidate the affected checks.",
    }, revision=run["source_revision"], generation="LOCAL_OPERATOR", evidence=[report["id"]])
    attempts = run["rework_attempts"]
    apply_review_rework(tx.project, run, tx, target, stage, findings["id"], "Required quality gate reported a defect")
    if attempts != run["rework_attempts"]:
        cycles = run.setdefault("quality_rework_cycle", {})
        for affected in _descendants(run["plan"], {target}):
            cycles[affected] = findings["hash"]


def dispatch_checkpoint(tx, run, spec, outcome, *, before=False):
    """Record lifecycle hook observations for a quality-enabled workflow."""
    config = run["permissions"].get("quality")
    if not config:
        return
    from .hooks import dispatch, load_registry, make_event
    from .quality import quality_hook_handlers

    stage = spec["id"]
    events = []
    specific = CHECKPOINTS.get(spec.get("operation")) or CHECKPOINTS.get(spec.get("agent"))
    if before:
        events.append("before_task")
        if specific and specific[0]:
            events.append(specific[0])
    elif outcome in {"COMPLETED", "BLOCKED", "FAILED"}:
        if specific and specific[1]:
            events.append(specific[1])
        events.append("after_task")
        if outcome != "COMPLETED":
            events.append("workflow_failure")
        elif all(record["state"] in {"APPROVED", "COMPLETED", "SKIPPED"} or name == stage
                 for name, record in run["stages"].items()):
            events.append("task_completion")
    if not events:
        return
    try:
        registry = load_registry(ROOT, project=tx.project)
        profile = config["profile"]
        organization, extension = config.get("organization_config"), config.get("project_config")
        profiles = load_quality_catalog(ROOT, project=tx.project, organization_config=organization,
                                        project_config=extension).profiles
        base = profile
        while base not in BUILTINS:
            base = profiles[base]["extends"]
        handlers = quality_hook_handlers(tx.project, source_config=run["task"].get("source_config"),
                                         runtime_request_id=_runtime_request(run, tx, stage), catalog_root=ROOT,
                                         profile=profile, organization_config=organization, project_config=extension,
                                         query=" ".join(run["task"]["objective"].split())[:500].strip())
        for name in events:
            file_scope = run["task"].get("file_scopes", {}).get(stage, run["task"].get("relevant_files", []))
            capabilities = set(run["permissions"].get("available", [])) & set(run["permissions"].get("authorized", []))
            event = make_event(tx.project, name, workflow_id=run["id"], stage_id=stage, files=file_scope,
                               actor=tx.actor, capabilities=capabilities, mode=run["mode"],
                               version=run["task"]["version"], edition=run["task"]["edition"],
                               revision=run["source_revision"])
            result = dispatch(tx.project, registry, event, handlers, profile=profile, profile_base=base)
            if not result["reused"]:
                tx.learning_events.append(("hook", event.event_id))
            tx.event("workflow_hook_observed", stage=stage, reason="Recorded hook validation observation",
                     details={"event": name, "event_id": event.event_id, "status": result["status"]})
    except (OSError, ValueError, RuntimeError):
        tx.event("workflow_hook_observed", stage=stage, reason="Lifecycle hook observation unavailable",
                 details={"events": events, "status": "BLOCKED"})
