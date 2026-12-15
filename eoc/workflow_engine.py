"""Run bounded, project-local workflow stages and preserve their evidence."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from .agent_capabilities import load_capability_policy, resolve_capabilities
from .agent_cli import references
from .handoff import create_handoff, validate_handoff
from .rules import EDITIONS, safe_path, valid_path, valid_series
from .security_conventions import verify_security_design
from .task_status import portable_path, portable_text
from .workflow_adapters import SOURCE_OPERATIONS, execute_stage, validate_manual_result
from .workflow_catalog import plan_workflow
from .workflow_store import approval_binding, approval_status, verify_artifact

MODES = {"PLAN", "DRY_RUN", "MANUAL", "SUPERVISED", "AUTOMATIC"}
DONE = {"APPROVED", "COMPLETED", "SKIPPED"}
TERMINAL = {"CANCELLED", "COMPLETED", "FAILED", "REJECTED"}
PLANNING_CAPABILITIES = {"knowledge_read", "code_proposal", "test_generation"}
RESTRICTED = {"workspace_edit", "database_write", "git_write", "external_communication", "deployment"}


def _now():
    return datetime.now(UTC)


def _stamp(offset=0):
    return (_now() + timedelta(seconds=offset)).isoformat()


def _elapsed(value):
    if not value:
        return False
    deadline = datetime.fromisoformat(value)
    if deadline.utcoffset() is None:
        raise ValueError("the timestamp requires a timezone")
    return deadline <= _now()


def _digest(value):
    encoded = json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def workflow_mode(value):
    mode = value.replace("-", "_").upper()
    if mode not in MODES:
        raise ValueError("choose PLAN, DRY_RUN, MANUAL, SUPERVISED or AUTOMATIC")
    return mode


def normalize_task(payload, *, source_config=None, budget=None, profile=None):
    """Accept portable task facts. Host permissions are separate CLI inputs."""
    if not isinstance(payload, dict):
        raise ValueError("expected a portable task object")  # noqa: TRY004
    from .context import private_like

    if private_like(payload):
        raise ValueError("task has suspected sensitive data; supply redacted task facts")
    if set(payload) & {"authorize", "authorized", "available", "actor", "approval", "approval_status", "capability_policy",
                       "available_capabilities", "authorized_capabilities", "capabilities", "target_scope", "scope"}:
        raise ValueError("workflow task data cannot grant approval, authority or tools")
    task = dict(payload)
    objective = task.get("objective") or task.get("query") or task.get("title")
    if not portable_text(objective):
        raise ValueError("provide a bounded portable objective")
    task["objective"] = objective
    task["version"] = task.get("version", "20.0")
    task["edition"] = task.get("edition", "community")
    if not valid_series(task["version"]) or task["edition"] not in EDITIONS:
        raise ValueError("provide an exact Odoo series and edition")
    task["budget"] = budget if budget is not None else task.get("budget", 8000)
    task["profile"] = profile if profile is not None else task.get("profile", "minimal")
    if type(task["budget"]) is not int or not 1 <= task["budget"] <= 64_000:
        raise ValueError("context budget must be 1–64000 estimated units")
    if task["profile"] not in {"minimal", "balanced", "comprehensive"}:
        raise ValueError("invalid context profile")
    for field in ("source_config", "relevant_files", "file_scopes"):
        if field == "source_config":
            task.pop(field, None)
            if source_config is not None:
                if not valid_path(source_config):
                    raise ValueError("source configuration must be project-relative")
                task[field] = source_config
        elif field == "relevant_files":
            files = task.get(field, [])
            if not isinstance(files, list) or any(not portable_path(path) for path in files):
                raise ValueError("relevant files must be portable project-relative paths")
            task[field] = list(dict.fromkeys(files))
        elif field in task:
            scope = task[field]
            if not isinstance(scope, dict) or any(not isinstance(files, list) or any(
                not portable_path(path) for path in files) for files in scope.values()):
                raise ValueError("file scopes must map stage IDs to portable paths")
    for key in ("requirements", "criteria", "acceptance_criteria"):
        if key in task and not isinstance(task[key], (list, dict) if key == "requirements" else list):
            raise ValueError(f"{key} must be a list")
    if len(json.dumps(task, ensure_ascii=False).encode()) > 256 * 1024:
        raise ValueError("task input exceeds 256 KiB")
    return task


def _global_files(task, permissions):
    paths = set(task.get("relevant_files", ()))
    paths.update(task[key] for key in ("source_config", "workflow_config", "agent_config", "skill_config") if task.get(key))
    if permissions.get("policy"):
        paths.add(permissions["policy"])
    return paths


def _observed_files(project, task, permissions):
    paths = _global_files(task, permissions)
    for scope in task.get("file_scopes", {}).values():
        paths.update(scope)
    if len(paths) > 256:
        raise ValueError("at most 256 relevant project files may be recorded")
    observed = {}
    for name in sorted(paths):
        path = safe_path(project, name)
        if not path.exists():
            observed[name] = None
            continue
        if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("relevant evidence must be a regular file of up to 64 MiB")
        with path.open("rb") as handle:
            observed[name] = hashlib.file_digest(handle, "sha256").hexdigest()
    return observed


def _catalog_stages(plan):
    return {stage["id"]: stage for stage in plan["stages"]}


def _pin_roles(catalog, plan):
    for stage in plan.get("stages", ()):
        if stage.get("agent"):
            meta = catalog.agents.agent(stage["agent"]).metadata
            stage["role_fingerprint"] = meta["fingerprint"]
    return plan


def _stage_record(spec):
    return {"state": "PLANNED" if spec.get("included", True) else "SKIPPED", "attempts": 0,
            "lease": None, "latest_artifact": None, "error_code": None, "retry_at": None}


def start_workflow(catalog, store, task, *, workflow=None, mode="SUPERVISED", permissions=None,
                   idempotency_key=None, actor="operator", command=None):
    mode = workflow_mode(mode)
    if mode == "DRY_RUN" and task.get("synthetic") is not True:
        raise ValueError("DRY_RUN requires a task explicitly marked synthetic")
    if mode != "DRY_RUN" and task.get("synthetic") is True:
        raise ValueError("a synthetic task must run in DRY_RUN mode")
    plan = _pin_roles(catalog, plan_workflow(catalog, task, workflow))
    if plan.get("status") != "PLANNED" or not plan.get("stages"):
        raise ValueError("workflow plan is unresolved; provide a scoped task or explicit definition")
    permissions = permissions or {}
    if "quality" in permissions:
        from .phase7_workflow import validate_policy

        validate_policy(store.root, plan, permissions["quality"], mode)
    files = _observed_files(store.root, task, permissions)
    snapshot = {"state": "PLANNED", "mode": mode, "task": task, "plan": plan, "command": command or "workflows run",
                "permissions": permissions, "files": files, "source_revision": task.get("source_revision"),
                "workflow_id": plan["workflow"], "workflow_version": plan["version"],
                "tree_fingerprint": _digest(files) if files else task.get("tree_fingerprint"), "rework_attempts": 0,
                "stages": {spec["id"]: _stage_record(spec) for spec in plan["stages"]}}
    return store.create(snapshot, idempotency_key=idempotency_key, actor=actor)


def _descendants(plan, start):
    seen = set(start)
    for stage in plan["stages"]:
        if set(stage["depends_on"]) & seen:
            seen.add(stage["id"])
    return seen


def _gate_requirements(run, target):
    return [{"stage": gate["id"], "action": gate["action"], "state": run["stages"][gate["id"]]["state"]}
            for gate in run["plan"]["stages"] if gate["type"] == "approval"
            and target != gate["id"] and target in _descendants(run["plan"], {gate["id"]})]


def _invalidate(run, tx, roots, reason):
    affected = _descendants(run["plan"], roots)
    if any(run["stages"][stage]["lease"] for stage in affected):
        raise ValueError("an affected stage is claimed; reconcile the attempt before changing its inputs")
    for id_ in sorted(affected):
        spec = _catalog_stages(run["plan"])[id_]
        old = run["stages"][id_]
        if old["state"] in {"PLANNED", "SKIPPED", "CANCELLED"}:
            continue
        record = _stage_record(spec)
        record["state"] = "READY"
        record["attempts"] = old["attempts"]
        run["stages"][id_] = record
        tx.event("stage_invalidated", stage=id_, reason=reason, evidence=[old["latest_artifact"]] if old["latest_artifact"] else [])
    if affected:
        run["state"] = "READY"
    return sorted(affected)


def _refresh_files(store, run_id, actor):
    initial = store.snapshot(run_id)
    if initial["mode"] == "PLAN" or initial["state"] == "CANCELLED":
        return
    observed = _observed_files(store.root, initial["task"], initial["permissions"])
    if observed == initial["files"]:
        return

    def refresh(run, tx):
        if run["files"] != initial["files"] or run["task"] != initial["task"]:
            raise ValueError("workflow inputs changed concurrently; refresh again")
        _apply_file_refresh(run, tx, observed)

    store.transact(run_id, refresh, actor=actor, reason="Refresh relevant file observations", allow_amend=True)


def _apply_file_refresh(run, tx, observed):
    changed = {name for name in observed if observed[name] != run["files"].get(name)}
    scopes = run["task"].get("file_scopes", {})
    scoped_files = {name for paths in scopes.values() for name in paths}
    roots = {name for name, paths in scopes.items() if set(paths) & changed and name in run["stages"]}
    if changed & _global_files(run["task"], run["permissions"]) or changed - scoped_files or not roots:
        roots.update(run["stages"])
    _invalidate(run, tx, roots, "Relevant project files changed")
    run["files"] = observed
    run["tree_fingerprint"] = _digest(observed)
    tx.event("project_fingerprint_changed", reason="Different authorized file fingerprint", evidence=sorted(changed))


def amend_workflow(store, catalog, run_id, task, *, actor="operator"):
    def amend(run, tx):
        observed = _observed_files(store.root, task, run["permissions"])
        if run["state"] == "CANCELLED":
            raise ValueError("a cancelled workflow cannot be amended")
        if run["task"] == task and run["files"] == observed:
            return
        plan = _pin_roles(catalog, plan_workflow(catalog, task, run["plan"]["workflow"]))
        if plan.get("version") != run["workflow_version"]:
            raise ValueError("changed workflow definition version requires a fresh run")
        if any(record["lease"] for record in run["stages"].values()):
            raise ValueError("reconcile running attempts before replacing task inputs")
        if set(_catalog_stages(plan)) != set(run["stages"]):
            raise ValueError("changed workflow topology requires a new workflow run")
        run["plan"] = plan
        _invalidate(run, tx, set(run["stages"]), "Operator changed task or material plan inputs")
        for stage in plan["stages"]:
            record = run["stages"][stage["id"]]
            record["state"] = "READY" if stage.get("included", True) else "SKIPPED"
        run["state"] = "READY"
        run["task"] = task
        run["files"] = observed
        run["source_revision"] = task.get("source_revision")
        run["tree_fingerprint"] = _digest(observed) if observed else task.get("tree_fingerprint")
        tx.event("task_amended", reason="Operator supplied new task facts and plan", details={"task_hash": _digest(task)})

    store.transact(run_id, amend, actor=actor, reason="Amend task and invalidate affected approvals", allow_amend=True)
    return store.snapshot(run_id)


def _stage_input_hashes(project, paths):
    if not isinstance(paths, (tuple, list)) or not paths or len(paths) > 16 or not all(
        portable_path(path) for path in paths
    ):
        raise ValueError("revision evidence must use bounded project-relative paths")
    observed = _observed_files(project, {"relevant_files": list(paths)}, {})
    if any(checksum is None for checksum in observed.values()):
        raise ValueError("revision evidence file is missing")
    return observed


def _check_revision_files(project, run, stage_id):
    revised = run.get("stage_revisions", {}).get(stage_id)
    if revised and _stage_input_hashes(project, list(revised["files"])) != revised["files"]:
        raise ValueError("design revision evidence changed; regenerate and review a new artifact")


def _check_security_design(run, stage, outputs):
    revised = run.get("stage_revisions", {}).get(stage, {})
    required = revised.get("validation") == "odoo-security-design"
    if not required and "security_design" not in outputs:
        return None
    report = verify_security_design(outputs, version=run["task"]["version"], edition=run["task"]["edition"],
                                    revision=run["source_revision"])
    if report["status"] == "FAIL" or required and report["status"] != "PASS":
        raise ValueError("version-specific security design rejected: " + "; ".join(report["findings"]))
    return report


def revise_waiting_design(store, catalog, run_id, stage_id, gate_id, *,
                          supersedes, evidence_files, actor="operator", reason):
    """Replace just the design under a pending gate and retain its complete history."""
    if not portable_text(reason) or actor.startswith(("odoo-", "agent:")):
        raise ValueError("an operator must record a revision reason")

    def revise(run, tx):
        specs = _catalog_stages(run["plan"])
        stage, gate = specs.get(stage_id), specs.get(gate_id)
        if (run["mode"] not in {"MANUAL", "SUPERVISED"} or run["state"] != "WAITING_APPROVAL"
                or not stage or stage["type"] != "agent" or not gate or gate["type"] != "approval"
                or stage_id not in gate["depends_on"] or run["stages"][gate_id]["state"] != "WAITING_APPROVAL"):
            raise ValueError("choose an agent design directly bound by a pending approval")
        previous = _prior(run, tx, gate)[stage_id]
        if previous["hash"] != supersedes:
            raise ValueError("the pending approval no longer refers to the expected design artifact")
        previous_binding = _binding(run, tx, gate)["digest"]
        files = _stage_input_hashes(store.root, evidence_files)
        all_revisions = run.setdefault("stage_revisions", {})
        prior_revision = all_revisions.get(stage_id, {})
        role = catalog.agents.agent(stage["agent"]).metadata
        previous_role = stage["role_fingerprint"]
        stage["role_fingerprint"] = role["fingerprint"]
        revised = {
            "version": prior_revision.get("version", 1) + 1,
            "supersedes": supersedes,
            "previous_binding": previous_binding,
            "files": files,
            "validation": "odoo-security-design",
        }
        all_revisions[stage_id] = revised
        affected = _invalidate(run, tx, {stage_id}, reason)
        tx.event("design_revision_requested", stage=stage_id, reason=reason, evidence=[previous["id"]],
                 details={**revised, "affected_stages": affected, "previous_role_fingerprint": previous_role,
                          "role_fingerprint": role["fingerprint"]})

    store.transact(run_id, revise, actor=actor, reason="Revise the design bound to a pending gate", allow_amend=True)
    return store.snapshot(run_id)


def _artifact_hash(row):
    return row.get("sha256") or row.get("hash") or row.get("content_hash")


def _prior(run, tx, spec):
    result = {}
    for id_ in spec["depends_on"]:
        record = run["stages"][id_]
        if record["state"] not in DONE:
            raise ValueError("stage prerequisite is not complete")
        if record["state"] == "SKIPPED" or record["state"] == "APPROVED":
            continue
        artifact = next((item for item in tx.artifacts(id_) if item["id"] == record["latest_artifact"]), None)
        if not artifact or not verify_artifact(artifact, project_id=run["project_id"], run_id=run["id"], stage_id=id_):
            raise ValueError("missing or changed prerequisite artifact")
        if artifact.get("source_revision") and run["source_revision"] and artifact["source_revision"] != run["source_revision"]:
            raise ValueError("stale prerequisite artifact source revision")
        result[id_] = {**artifact, "hash": _artifact_hash(artifact), "stage": id_}
    return result


def _binding(run, tx, spec):
    previous = _prior(run, tx, spec)
    return approval_binding(run["project_id"], run["id"], spec["id"], spec["action"],
                            requirements=run["task"], plan=run["plan"], revision=run["source_revision"],
                            tree_fingerprint=_scoped_fingerprint(run, spec),
                            artifact_hashes=[row["hash"] for row in previous.values()],
                            scope={"environment": run["permissions"].get("scope", "local"), "mode": run["mode"]})


def _scoped_fingerprint(run, spec):
    scopes = run["task"].get("file_scopes")
    revisions = run.get("stage_revisions", {})
    if not scopes and not revisions:
        return run["tree_fingerprint"]
    dependencies = _catalog_stages(run["plan"])
    related = {spec["id"]}
    for id_ in reversed(list(dependencies)):
        if id_ in related:
            related.update(dependencies[id_]["depends_on"])
    revised_inputs = {id_: revisions[id_] for id_ in sorted(related & revisions.keys())}
    if not scopes:
        return _digest([run["tree_fingerprint"], revised_inputs]) if revised_inputs else run["tree_fingerprint"]
    paths = _global_files(run["task"], run["permissions"])
    for id_ in related:
        paths.update(scopes.get(id_, ()))
    base = {path: run["files"].get(path) for path in sorted(paths)}
    return _digest([base, revised_inputs] if revised_inputs else base)


def _approval_freshness(run, tx):
    for spec in run["plan"]["stages"]:
        gate = spec["id"]
        state = run["stages"][gate]["state"]
        if spec["type"] != "approval" or state not in {"APPROVED", "WAITING_APPROVAL"}:
            continue
        try:
            binding = _binding(run, tx, spec)
        except ValueError:
            decision = "INVALID_HANDOFF"
        else:
            if state == "WAITING_APPROVAL":
                continue
            decision = approval_status(tx.approvals(gate), binding)
        if decision == "APPROVED":
            continue
        try:
            _invalidate(run, tx, {gate}, f"Approval cannot be reused: {decision}")
        except ValueError:
            run["state"] = "BLOCKED"
            tx.event("approval_reconciliation_required", stage=gate, reason="An affected stage already has a lease")
            return False
        if decision == "INVALID_HANDOFF":
            run["stages"][gate].update(state="BLOCKED", error_code=decision)
        else:
            run["stages"][gate]["state"] = "WAITING_APPROVAL"
        tx.event("approval_invalidated", stage=gate, reason=f"Approval cannot be reused: {decision}")
    return True


def _summarize(run):
    states = {record["state"] for record in run["stages"].values()}
    if states <= DONE:
        return "COMPLETED"
    for state in ("RUNNING", "WAITING_APPROVAL", "WAITING_INPUT", "REJECTED", "BLOCKED", "RETRY_PENDING", "FAILED", "CHANGES_REQUESTED"):
        if state in states:
            return state
    return "BLOCKED"


def _capability_decisions(catalog, store, run, spec):
    requested = run["permissions"]
    available = set(PLANNING_CAPABILITIES)
    authorized = set(PLANNING_CAPABILITIES)
    if run["mode"] == "DRY_RUN" or run["task"].get("source_config"):
        available.update({"source_read", "source_discovery"})
        authorized.update({"source_read", "source_discovery"})
    if run["mode"] == "DRY_RUN":
        available.add("git_read")
        authorized.add("git_read")
    policy = load_capability_policy(store.root, requested.get("policy"))
    default_role = {"capabilities": {name: True for name in available}, "allowed_operations": sorted(available),
                    "restricted_operations": sorted(RESTRICTED)}
    role = catalog.agents.agent(spec["agent"]) if spec.get("agent") else default_role
    matrix = resolve_capabilities(role, available=available | set(requested.get("available", [])),
                                  authorized=authorized | set(requested.get("authorized", [])),
                                  scope=requested.get("scope", "local"), **policy)
    return {name: item if name not in RESTRICTED else {"effective": "DENIED", "reason": "Operation is outside Phase 6 dispatch."}
            for name, item in matrix.items()}


def _phase_handoffs(catalog, root, run, spec, prior):
    packages = []
    if not spec.get("agent"):
        return packages
    definitions = _catalog_stages(run["plan"])
    for parent, artifact in prior.items():
        sender = definitions[parent].get("agent")
        if not sender or sender == spec["agent"] or spec["agent"] not in catalog.agents.agent(sender).metadata["handoff_targets"]:
            continue
        task = {"task_id": run["id"], "project_id": run["project_id"], "objective": run["task"]["objective"],
                "target_version": run["task"]["version"], "target_edition": run["task"]["edition"],
                "source_revision": run["source_revision"], "tree_fingerprint": _scoped_fingerprint(run, spec),
                "requirements": [f"Review the integrity-checked predecessor artifact {artifact['id']} before proceeding."],
                "status": "ANALYZING"}
        facts = references(root, catalog.agents)
        handoff = create_handoff(catalog.agents, sender, spec["agent"], task, **facts)
        verdict = validate_handoff(catalog.agents, handoff, **facts, project_id=run["project_id"],
                                   source_revision=run["source_revision"], tree_fingerprint=_scoped_fingerprint(run, spec),
                                   target_version=run["task"]["version"], target_edition=run["task"]["edition"])
        if not verdict["valid"]:
            raise ValueError("invalid cross-role handoff")
        artifact["handoff"] = handoff
        packages.append(handoff)
    return packages


def _identity(run, spec, prior):
    inputs = [run["task"], spec, run["source_revision"], _scoped_fingerprint(run, spec),
              {name: row["hash"] for name, row in prior.items()}]
    if rework := run.get("stage_rework", {}).get(spec["id"]):
        inputs.append(rework)
    if cycle := run.get("quality_rework_cycle", {}).get(spec["id"]):
        inputs.append(cycle)
    if evidence := run.get("stage_evidence_inputs", {}).get(spec["id"]):
        inputs.append(evidence)
    return {"project_id": run["project_id"], "run_id": run["id"], "stage_id": spec["id"],
            "input_hash": _digest(inputs)}


def _claim(root, store, catalog, run_id, actor, lease_seconds):
    def claim(run, tx):
        if run["state"] in TERMINAL or run["state"] == "PAUSED" or run["mode"] == "PLAN":
            return None
        for id_, record in run["stages"].items():
            lease = record.get("lease")
            if lease and _elapsed(lease["expires_at"]):
                record.update(state="BLOCKED", error_code="INTERRUPTED", lease=None)
                tx.attempt(id_, lease["token"], "INTERRUPTED", details={"reason": "Claim expired without a recorded outcome"})
                tx.event("interrupted_attempt", stage=id_, reason="Reconcile before issuing an explicit retry")
        if any(record["lease"] for record in run["stages"].values()):
            return None
        observed = _observed_files(store.root, run["task"], run["permissions"])
        if observed != run["files"]:
            _apply_file_refresh(run, tx, observed)
        if not _approval_freshness(run, tx):
            return None
        for spec in run["plan"]["stages"]:
            id_ = spec["id"]
            record = run["stages"][id_]
            if record["state"] not in {"PLANNED", "READY", "RETRY_PENDING"}:
                continue
            if not all(run["stages"][parent]["state"] in DONE for parent in spec["depends_on"]):
                continue
            if record["state"] == "RETRY_PENDING" and not _elapsed(record["retry_at"]):
                continue
            try:
                _check_revision_files(store.root, run, id_)
            except ValueError:
                record.update(state="BLOCKED", error_code="REVISION_EVIDENCE_CHANGED")
                tx.event("design_revision_blocked", stage=id_, reason="Bound revision evidence is missing or changed")
                continue
            if spec.get("agent"):
                actor_role = catalog.agents.agents.get(spec["agent"])
                if not actor_role or actor_role.metadata["fingerprint"] != spec.get("role_fingerprint"):
                    record.update(state="BLOCKED", error_code="AGENT_CONFIGURATION_CHANGED")
                    tx.event("agent_configuration_changed", stage=id_, reason="The run is pinned to its planned role definition")
                    continue
            if spec["type"] == "approval":
                try:
                    binding = _binding(run, tx, spec)
                except ValueError:
                    record.update(state="BLOCKED", error_code="INVALID_HANDOFF")
                    tx.event("handoff_rejected", stage=id_, reason="Approval prerequisite proof is missing, stale or invalid")
                    continue
                record["state"] = "WAITING_APPROVAL"
                tx.event("approval_requested", stage=id_, reason="Operator decision required", details=binding)
                continue
            decisions = _capability_decisions(catalog, store, run, spec)
            wanted = set(spec.get("required_capabilities", ()))
            if spec.get("operation") in SOURCE_OPERATIONS:
                wanted.add("source_read")
            denied = sorted(key for key in wanted if decisions[key]["effective"] != "ALLOWED")
            if run["permissions"].get("scope") == "production":
                denied.append("production_scope")
            tx.event("capability_decision", stage=id_, reason="Effective declarations evaluated",
                     details={"required": {key: decisions[key] for key in sorted(wanted)}, "denied": denied})
            if denied:
                record.update(state="BLOCKED", error_code="CAPABILITY_DENIED")
                continue
            try:
                previous = _prior(run, tx, spec)
                handoffs = _phase_handoffs(catalog, root, run, spec, previous)
            except ValueError:
                record.update(state="BLOCKED", error_code="INVALID_HANDOFF")
                tx.event("handoff_rejected", stage=id_, reason="Prerequisite proof failed identity, revision or integrity validation")
                continue
            if handoffs:
                tx.artifact(id_, "incoming-handoffs", handoffs, revision=run["source_revision"], generation="DETERMINISTIC")
            lease = {"token": uuid4().hex, "expires_at": _stamp(lease_seconds)}
            record.update(state="RUNNING", lease=lease, attempts=record["attempts"] + 1, error_code=None, retry_at=None)
            run["state"] = "RUNNING"
            tx.event("stage_assigned", stage=id_, reason="Eligible stage claimed", details={"agent": spec.get("agent"), "operation": spec.get("operation")})
            tx.attempt(id_, lease["token"], "RUNNING")
            allowed = sorted(key for key, item in decisions.items() if item["effective"] == "ALLOWED")
            adapter_task = {**run["task"], "available": allowed, "authorized": allowed, "project_id": run["project_id"],
                            "source_revision": run["source_revision"], "tree_fingerprint": _scoped_fingerprint(run, spec),
                            "target_scope": run["permissions"].get("scope", "local"),
                            "capability_policy": run["permissions"].get("policy")}
            adapter_stage = {**spec, "approval_requirements": _gate_requirements(run, id_)}
            return adapter_stage, previous, lease, _identity(run, spec, previous), adapter_task, run["mode"], run["permissions"]
        run["state"] = _summarize(run)
        return None

    return store.transact(run_id, claim, actor=actor, reason="Claim eligible workflow stage", allow_amend=True)


def _record_result(store, run_id, actor, spec, lease, identity, result):
    def record_result(run, tx):
        from .phase7_workflow import dispatch_checkpoint, guard

        id_ = spec["id"]
        record = run["stages"][id_]
        if record.get("lease") != lease:
            raise ValueError("stage claim is stale; recorded outcome requires reconciliation")
        status, error = result["status"], result.get("error_code")
        if status not in {"COMPLETED", "WAITING_INPUT", "BLOCKED", "FAILED"}:
            raise ValueError("unsupported adapter result status")
        outputs = result.get("outputs", {})
        provenance = result.get("generation_method", "NOT_RUN")
        if status == "COMPLETED" and set(spec.get("required_outputs", ())) - outputs.keys():
            status, error = "BLOCKED", "MISSING_OUTPUT"
        if (run["mode"] == "DRY_RUN") != (provenance == "SIMULATED") and status == "COMPLETED":
            status, error = "BLOCKED", "SIMULATION_SCOPE_MISMATCH"
        evidence = result.get("evidence", [])
        observations = result.get("observations", {})
        if status == "COMPLETED" and spec.get("operation") == "source_discovery" and observations.get("source_revision"):
            observed = observations["source_revision"]
            if run["source_revision"] and observed != run["source_revision"]:
                status, error = "BLOCKED", "SOURCE_REVISION_MISMATCH"
            else:
                run["source_revision"] = observed
        if status == "WAITING_INPUT" and isinstance(outputs.get("manual_package"), dict):
            outputs = {**outputs, "manual_package": {**outputs["manual_package"], "identity": identity}}
        if status == "COMPLETED" and run["permissions"].get("quality"):
            quality = guard(run, tx, spec)
            if quality:
                observations = {**observations, "quality_report_id": quality["id"]}
                if quality["content"]["blocking"]:
                    status, error = "BLOCKED", "QUALITY_EVIDENCE_REQUIRED"
        dispatch_checkpoint(tx, run, spec, status)
        saved = tx.artifact(id_, "stage-result", {"status": status, "outputs": outputs, "evidence": evidence,
                                                 "error_code": error, "observations": observations,
                                                 "message": result.get("message"), "native": result.get("native"),
                                                 "actual_invocation": result.get("actual_invocation", "NOT RUN")},
                            revision=run["source_revision"], generation=provenance)
        record.update(state=status, lease=None, latest_artifact=saved["id"], error_code=error)
        if status == "FAILED" and error in spec.get("retryable_errors", ()):
            if record["attempts"] < spec["max_attempts"]:
                record.update(state="RETRY_PENDING", retry_at=_stamp(spec.get("backoff_seconds", 0)))
                tx.event("retry_scheduled", stage=id_, reason=error, evidence=[saved["id"]])
            else:
                record.update(state="BLOCKED", error_code="RETRY_EXHAUSTED")
                tx.event("retry_exhausted", stage=id_, reason="Retry bound reached; operator escalation is required", evidence=[saved["id"]])
        tx.attempt(id_, lease["token"], record["state"], details={"error_code": record["error_code"], "artifact": saved["id"]})
        if provenance == "MANUAL_PACKAGE":
            packet = outputs["manual_package"]
            tx.event("stage_context_generated", stage=id_, reason="Portable stage context ready for manual review",
                     evidence=[saved["id"]], details={key: packet.get(key) for key in ("estimated_units", "budget", "role")})
        tx.event("stage_outcome", stage=id_, reason=error or provenance, evidence=[saved["id"]], details={"generation": provenance})
        run["state"] = "READY" if record["state"] in DONE else _summarize(run)

    store.transact(run_id, record_result, actor=actor, reason="Commit adapter outcome and evidence")


def resume_workflow(root, store, catalog, run_id, *, actor="operator", steps=100, lease_seconds=120, adapter=None):
    if type(steps) is not int or not 1 <= steps <= 100:
        raise ValueError("steps must be between 1 and 100")
    _refresh_files(store, run_id, actor)
    _refresh_source(store, run_id, actor)
    initial = store.snapshot(run_id)
    if initial["state"] == "PAUSED":
        control_workflow(store, run_id, "resume", actor=actor)
    for _ in range(steps):
        claim = _claim(root, store, catalog, run_id, actor, lease_seconds)
        if claim is None:
            break
        spec, previous, lease, identity, task, mode, permissions = claim
        if permissions.get("quality"):
            from .phase7_workflow import dispatch_checkpoint

            def observe(run, tx, *, spec=spec, lease=lease):
                if run["stages"][spec["id"]].get("lease") != lease:
                    raise ValueError("stage claim changed before hook observation")
                dispatch_checkpoint(tx, run, spec, "RUNNING", before=True)

            store.transact(run_id, observe, actor=actor, reason="Observe workflow hooks before the stage")
        requested_adapter = adapter or permissions.get("adapter")
        if spec["type"] == "local" and requested_adapter in {"manual", "codex"}:
            requested_adapter = None
        try:
            result = execute_stage(root, store.root, spec, task, previous, mode=mode, adapter=requested_adapter)
        except OSError:
            result = {"status": "FAILED", "outputs": {}, "error_code": "TRANSIENT_IO", "generation_method": "NOT_RUN"}
        except (ValueError, RuntimeError):
            result = {"status": "BLOCKED", "outputs": {}, "error_code": "ADAPTER_REJECTED", "generation_method": "NOT_RUN"}
        _record_result(store, run_id, actor, spec, lease, identity, result)
    return store.snapshot(run_id)


APPROVAL_DECISIONS = {"APPROVE", "REJECT", "REQUEST_CHANGES", "EXPIRE", "REVOKE", "SUPERSEDE"}


def decide_approval(store, run_id, stage, decision, *,
                    actor="operator", reason="", expires_at=None, artifact_sha256=None):
    decision = decision.upper().replace("-", "_")
    if decision not in APPROVAL_DECISIONS:
        raise ValueError("unsupported approval decision")
    if not portable_text(actor) or actor.startswith(("odoo-", "agent:")):
        raise ValueError("a local operator must record the approval decision")
    if decision != "APPROVE" and not portable_text(reason):
        raise ValueError("provide a portable reason for this decision")
    if expires_at is not None and (_elapsed(expires_at) or decision != "APPROVE"):
        raise ValueError("an approval expiry must be a future timestamp")
    if artifact_sha256 is not None and (decision != "APPROVE" or
            not isinstance(artifact_sha256, str) or len(artifact_sha256) != 64 or
            any(character not in "0123456789abcdef" for character in artifact_sha256)):
        raise ValueError("approval artifact pin must be a lowercase SHA-256")
    _refresh_files(store, run_id, actor)
    _refresh_source(store, run_id, actor)

    def apply(run, tx):
        if run["mode"] == "PLAN" or run["state"] == "CANCELLED":
            raise ValueError("workflow cannot record this approval")
        spec = _catalog_stages(run["plan"]).get(stage)
        if not spec or spec["type"] != "approval":
            raise ValueError("choose a registered approval stage")
        if _observed_files(store.root, run["task"], run["permissions"]) != run["files"]:
            raise ValueError("approval scope changed while checking evidence; resume and review the new request")
        record = run["stages"][stage]
        state = record["state"]
        if decision in {"APPROVE", "REJECT", "REQUEST_CHANGES"} and state != "WAITING_APPROVAL":
            raise ValueError("stage must be waiting for a human decision")
        if decision in {"EXPIRE", "REVOKE", "SUPERSEDE"} and state != "APPROVED":
            raise ValueError("stage has no active approval to change")
        binding = _binding(run, tx, spec)
        if decision == "APPROVE":
            revised_hashes = set()
            for parent, proof in _prior(run, tx, spec).items():
                _check_revision_files(store.root, run, parent)
                _check_security_design(run, parent, proof["content"]["outputs"])
                if parent in run.get("stage_revisions", {}):
                    revised_hashes.add(proof["hash"])
            if revised_hashes and artifact_sha256 not in revised_hashes:
                raise ValueError("approve the exact revised design with --artifact-sha256")
            if artifact_sha256 and f"sha256:{artifact_sha256}" not in binding["artifact_hashes"]:
                raise ValueError("the artifact pin does not match this approval request")
        # A loss of prior evidence is handled before this write and cannot be waived.
        tx.approval(stage, decision, binding, actor=actor, reason=reason, expires_at=expires_at)
        if decision == "APPROVE":
            record["state"] = "APPROVED"
            run["state"] = "READY"
        elif decision == "REJECT":
            record["state"] = "REJECTED"
            run["state"] = "REJECTED"
        elif decision == "REQUEST_CHANGES":
            run["rework_attempts"] += 1
            record["state"] = "CHANGES_REQUESTED"
            if run["rework_attempts"] > run["plan"].get("max_rework_attempts", 1):
                record.update(state="BLOCKED", error_code="REWORK_EXHAUSTED")
                run["state"] = "BLOCKED"
                tx.event("rework_exhausted", stage=stage, reason="Workflow rework bound reached")
            else:
                order = [item["id"] for item in run["plan"]["stages"] if item["id"] in spec["depends_on"]]
                _invalidate(run, tx, {order[-1] if order else stage}, "Operator requested changes to submitted evidence")
                run["state"] = "CHANGES_REQUESTED"
        else:
            _invalidate(run, tx, {stage}, f"Operator decision: {decision}")
            run["stages"][stage]["state"] = "WAITING_APPROVAL"
            run["state"] = "WAITING_APPROVAL"
        tx.event("approval_decision", stage=stage, reason=reason or decision, details={"decision": decision})

    store.transact(run_id, apply, actor=actor, reason="Record local human approval event", allow_amend=True)
    return store.snapshot(run_id)


def control_workflow(store, run_id, command, *, stage=None, actor="operator", reason=""):
    if reason and not portable_text(reason):
        raise ValueError("use a portable reason")

    def control(run, tx):
        active = [record for record in run["stages"].values() if record["lease"]]
        if run["state"] == "CANCELLED":
            raise ValueError("workflow is cancelled")
        if command == "cancel":
            if active:
                raise ValueError("an active stage must finish or be reconciled before cancellation")
            for record in run["stages"].values():
                if record["state"] not in DONE | {"REJECTED", "FAILED"}:
                    record.update(state="CANCELLED", retry_at=None)
            run["state"] = "CANCELLED"
        elif command == "pause":
            if active or run["state"] in TERMINAL or run["mode"] == "PLAN":
                raise ValueError("workflow cannot be paused in this state")
            run["state"] = "PAUSED"
        elif command == "resume":
            if run["state"] != "PAUSED":
                raise ValueError("only a paused workflow can be unpaused")
            run["state"] = "READY"
        elif command == "retry":
            specs = _catalog_stages(run["plan"])
            candidates = [id_ for id_, row in run["stages"].items() if row["state"] in {"BLOCKED", "FAILED", "RETRY_PENDING"}]
            chosen = stage or (candidates[0] if len(candidates) == 1 else None)
            if chosen not in candidates or active:
                raise ValueError("choose one inactive failed or blocked stage")
            record = run["stages"][chosen]
            if specs[chosen]["type"] == "approval" or record["error_code"] in {"REWORK_EXHAUSTED", "RETRY_EXHAUSTED"}:
                raise ValueError("stage requires operator escalation or a fresh approval")
            if record["attempts"] >= specs[chosen]["max_attempts"]:
                raise ValueError("stage attempt limit is exhausted")
            if record["error_code"] in {"INTERRUPTED", "CAPABILITY_DENIED", "INVALID_HANDOFF", "SOURCE_INDEX_STALE"} and not reason:
                raise ValueError("record a reconciliation reason before retrying this stage")
            if record["state"] == "RETRY_PENDING" and not _elapsed(record["retry_at"]):
                raise ValueError("the configured retry backoff has not elapsed")
            record.update(state="READY", error_code=None, retry_at=None)
            run["state"] = "READY"
            tx.event("manual_retry", stage=chosen, reason=reason or "Operator explicitly retried a stage")
        else:
            raise ValueError("unsupported workflow control")
        tx.event("workflow_control", reason=reason or command, details={"command": command})

    store.transact(run_id, control, actor=actor, reason=f"Operator {command}", allow_amend=True)
    return store.snapshot(run_id)


def export_stage_package(store, run_id, stage_id):
    run = store.snapshot(run_id)
    stage = run["stages"].get(stage_id)
    if not stage or stage["state"] != "WAITING_INPUT":
        raise ValueError("stage is not waiting for a manual result")
    record = next((row for row in store.artifacts(run_id) if row["id"] == stage["latest_artifact"]), None)
    if not record:
        raise ValueError("manual stage package is missing")
    package = record["content"]["outputs"].get("manual_package")
    if not package:
        raise ValueError("stage did not emit a manual package")
    return package


def import_stage_result(store, run_id, stage_id, supplied, *, actor="operator"):
    _refresh_files(store, run_id, actor)
    _refresh_source(store, run_id, actor)
    def consume(run, tx):
        _check_revision_files(store.root, run, stage_id)
        return _consume_manual_result(run, tx, stage_id, supplied)

    allow_rework = bool(store.snapshot(run_id)["permissions"].get("quality", {}).get("rework_target"))
    store.transact(run_id, consume, actor=actor, reason="Import validated manual result", allow_amend=allow_rework)
    return store.snapshot(run_id)


def _consume_manual_result(run, tx, stage_id, supplied):
    from .phase7_workflow import dispatch_checkpoint, guard

    spec = _catalog_stages(run["plan"]).get(stage_id)
    if not spec or run["mode"] in {"PLAN", "DRY_RUN"} or run["state"] in TERMINAL:
        raise ValueError("manual import is unavailable for this run or stage")
    record = run["stages"][stage_id]
    if record["state"] != "WAITING_INPUT":
        raise ValueError("stage is not accepting a manual result")
    # A stale gate invalidates this import rather than being waived by its text.
    for gate in _catalog_stages(run["plan"]).values():
        if (gate["type"] == "approval" and stage_id in _descendants(run["plan"], {gate["id"]})
                and approval_status(tx.approvals(gate["id"]), _binding(run, tx, gate)) != "APPROVED"):
            raise ValueError("stage approval is stale or unavailable")
    previous = _prior(run, tx, spec)
    identity = _identity(run, spec, previous)
    result = validate_manual_result(spec, supplied, identity=identity)
    outputs = result["outputs"]
    _validate_criteria(run["task"], outputs)
    security = _check_security_design(run, stage_id, outputs)
    quality = guard(run, tx, spec, allow_rework=True) if run["permissions"].get("quality") else None
    if quality and quality["content"]["blocking"]:
        dispatch_checkpoint(tx, run, spec, "BLOCKED")
        return quality
    readiness = "release_readiness" in outputs
    if readiness:
        outputs = {**outputs, "release_readiness": {
            "status": "BLOCKED", "runtime_verification": "NOT RUN",
            "reason": "EOC has no independently admitted runtime test and release approval evidence for this run.",
            "submitted_assessment": outputs["release_readiness"],
        }}
    outcome = "BLOCKED" if readiness else "COMPLETED"
    content = {"status": outcome, "outputs": outputs, "evidence": result["evidence"]}
    if security is not None:
        content["security_validation"] = security
    if quality:
        content["quality_report_id"] = quality["id"]
    dispatch_checkpoint(tx, run, spec, outcome)
    artifact = tx.artifact(stage_id, "stage-result", content, revision=run["source_revision"], generation="MANUAL_PROVIDED")
    record.update(state=outcome, latest_artifact=artifact["id"], error_code="RELEASE_EVIDENCE_MISSING" if readiness else None)
    run["state"] = "BLOCKED" if readiness else ("COMPLETED" if all(item["state"] in DONE for item in run["stages"].values()) else "READY")
    tx.event("manual_result_validated", stage=stage_id, reason="Bound portable operator-supplied stage result", evidence=[artifact["id"]])
    if security is not None:
        tx.event("security_design_validated", stage=stage_id, reason="Checked against the pinned declaration contract",
                 evidence=[artifact["id"]], details={"status": security["status"]})
    return artifact


def _validate_criteria(task, value):
    """Reject explicit result references to criteria outside the agreed task."""
    criteria = task.get("acceptance_criteria") or task.get("criteria") or []
    expected = {item["id"] if isinstance(item, dict) else item.split("=", 1)[0]
                for item in criteria if isinstance(item, str) or isinstance(item, dict) and isinstance(item.get("id"), str)}
    pending = [value]
    while pending:
        element = pending.pop()
        if isinstance(element, list):
            pending.extend(element)
        elif isinstance(element, dict):
            for key, content in element.items():
                if key not in {"criterion_ids", "acceptance_criteria_ids", "criteria_ids"}:
                    pending.append(content)
                elif not isinstance(content, list) or any(not isinstance(id_, str) or id_ not in expected for id_ in content):
                    raise ValueError("manual result references an unknown acceptance criterion")


def _refresh_source(store, run_id, actor):
    initial = store.snapshot(run_id)
    config = initial["task"].get("source_config")
    if not config or initial["mode"] in {"DRY_RUN", "PLAN"} or initial["state"] == "CANCELLED":
        return
    # Only recheck Phase 3 when an observed source stage previously completed.
    stages = [spec["id"] for spec in initial["plan"]["stages"] if spec.get("operation") == "source_discovery"
              and initial["stages"][spec["id"]]["state"] == "COMPLETED"]
    if not stages:
        return
    from .source_index import status
    from .source_project import load_project

    try:
        project = load_project(store.root, config=config, version=initial["task"]["version"], edition=initial["task"]["edition"])
        info = status(project)
        revisions = {row["revision"] for row in info.get("sources", []) if row.get("revision")
                     and row.get("origin") == initial["task"]["edition"]}
        current = next(iter(revisions)) if len(revisions) == 1 else None
        valid = (info.get("state") == "CURRENT" and (not initial["source_revision"] or current == initial["source_revision"]))
    except (OSError, ValueError, RuntimeError):
        valid = False
    if valid:
        return

    def refresh(run, tx):
        if initial["task"] != run["task"] or initial["source_revision"] != run["source_revision"]:
            raise ValueError("source scope changed concurrently; refresh again")
        _invalidate(run, tx, set(stages), "Indexed source evidence is stale, unavailable or changed revision")
        for stage in stages:
            run["stages"][stage].update(state="BLOCKED", error_code="SOURCE_INDEX_STALE")
        run["state"] = "BLOCKED"

    store.transact(run_id, refresh, actor=actor, reason="Invalidate stale source evidence", allow_amend=True)


def workflow_report(store, run_id):
    run = store.snapshot(run_id)
    artifacts = store.artifacts(run_id)
    states = {stage: {"state": record["state"], "attempts": record["attempts"],
                      "error_code": record["error_code"], "latest_artifact": record["latest_artifact"]}
              for stage, record in run["stages"].items()}
    return {"schema_version": 1, "run_id": run["id"], "project_id": run["project_id"],
            "workflow": run["plan"]["workflow"], "workflow_version": run["plan"]["version"],
            "state": run["state"], "mode": run["mode"], "source_revision": run["source_revision"],
            "tree_fingerprint": run["tree_fingerprint"], "stages": states,
            "artifacts": [{key: value for key, value in row.items() if key != "content"} for row in artifacts],
            "generation_methods": sorted({row.get("generation", row.get("generation_method", "UNKNOWN")) for row in artifacts}),
            "runtime_verification": "NOT RUN", "production_release_readiness": "UNVERIFIED",
            "operator_authority": "Local decisions are recorded as assertions. No external identity is authenticated."}
