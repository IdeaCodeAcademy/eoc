"""Execute typed EOC stage operations and validate portable, untrusted results."""

import json
import math
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from .agent_capabilities import CAPABILITIES, declared_state, load_capability_policy
from .input_validation import require_shape
from .rules import EDITIONS, valid_series
from .task_status import evidence_ref, portable_path, portable_text, stable_id
from .workflow_catalog import LOCAL_OPERATIONS

SOURCE_OPERATIONS = frozenset({"source_discovery", "source_analysis", "gap_analysis", "impact_analysis"})
DEFAULT_CONTEXT_BUDGET = 8000
CONTEXT_TASK_ALIASES = {"testing": "review"}
MAX_RESULT_BYTES = 256 * 1024
TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_.:-]{0,199}")
HASH = re.compile(r"[a-f0-9]{64}")
REVISION = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
RESULT_IDENTITY = {"project_id", "run_id", "stage_id", "input_hash"}
NONPORTABLE_KEYS = frozenset({
    "authority", "credentials", "password", "api_key", "permissions", "approved_by", "approval_granted",
    "applied_changes", "model_invocation", "actual_invocation", "deployment", "shell_command",
})


class StageBlocked(ValueError):
    """An admitted workflow operation is missing a required input or permission."""

    def __init__(self, code, message, *, details=None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


def _result(status, method, *, outputs=None, evidence=None, error_code=None, message=None, **details):
    return {
        "status": status, "outputs": outputs or {}, "evidence": evidence or [], "error_code": error_code,
        "generation_method": method, "message": message, **details,
    }


def _required_outputs(stage):
    keys = stage.get("required_outputs", [])
    if (not isinstance(keys, list) or not keys or len(keys) > 32 or any(not stable_id(key) for key in keys)
            or len(set(keys)) != len(keys) or any(key.casefold() in NONPORTABLE_KEYS for key in keys)):
        raise ValueError("stage must define distinct portable output keys")
    return keys


def _json_value(value, *, depth=0):
    if depth > 12:
        return False
    if value is None or type(value) in {bool, int}:
        return True
    if type(value) is float:
        return math.isfinite(value)
    if isinstance(value, str):
        return (bool(value.strip()) and len(value) <= 16000
                and all(portable_text(line) for line in value.splitlines() if line.strip()))
    if isinstance(value, list) and len(value) <= 256:
        return all(_json_value(item, depth=depth + 1) for item in value)
    if isinstance(value, dict) and len(value) <= 256:
        return all(isinstance(key, str) and TOKEN.fullmatch(key) and key.casefold() not in NONPORTABLE_KEYS
                   and _json_value(item, depth=depth + 1) for key, item in value.items())
    return False


def validate_manual_result(stage, result, *, identity):
    """Accept scoped portable content as a declared manual result without trusting its claims."""
    if not isinstance(identity, dict) or not RESULT_IDENTITY <= identity.keys():
        raise ValueError("a trusted pending-stage identity is required")
    if not isinstance(result, dict) or set(result) != RESULT_IDENTITY | {"schema_version", "outputs", "evidence"}:
        raise ValueError("manual result fields do not match the stage result contract")
    if type(result["schema_version"]) is not int or result["schema_version"] != 1:
        raise ValueError("unsupported manual result schema version")
    if not all(stable_id(result[key]) for key in RESULT_IDENTITY - {"input_hash"}):
        raise ValueError("manual result identity contains invalid values")
    if (not isinstance(result["input_hash"], str) or not HASH.fullmatch(result["input_hash"])
            or result["stage_id"] != stage.get("id") or any(result[key] != identity[key] for key in RESULT_IDENTITY)):
        raise ValueError("manual result belongs to another stage, run, project, or input revision")
    outputs = result["outputs"]
    if (not isinstance(outputs, dict) or set(outputs) != set(_required_outputs(stage))
            or any(value is None or value == "" or value == [] or value == {} for value in outputs.values())
            or not _json_value(outputs)):
        raise ValueError("manual result outputs do not satisfy the portable stage output contract")
    evidence = result["evidence"]
    if not isinstance(evidence, list) or len(evidence) > 64 or not all(
        isinstance(entry, dict) and "reference" in entry and entry.keys() <= {"reference", "description"}
        and evidence_ref(entry["reference"]) and ("description" not in entry or portable_text(entry["description"]))
        for entry in evidence
    ):
        raise ValueError("manual result requires portable evidence references")
    serialized = json.dumps(result, ensure_ascii=False, allow_nan=False)
    if len(serialized.encode("utf-8")) > MAX_RESULT_BYTES:
        raise ValueError("manual result exceeds the portable size limit")
    return json.loads(serialized)


def codex_preflight():
    """Read installed Codex metadata in an isolated directory without invoking a model."""
    binary = shutil.which("codex")
    report = {
        "installed": bool(binary), "version": None, "exec_flags": [], "authentication": "UNKNOWN",
        "invocation_requested": False, "actual_invocation": "NOT RUN",
    }
    if binary is None:
        return report

    def probe(*args):
        try:
            completed = subprocess.run(
                [binary, *args], cwd=scratch, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, errors="replace", timeout=5, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        return (completed.stdout + completed.stderr) if completed.returncode == 0 else None

    with TemporaryDirectory(prefix="eoc-codex-check-") as scratch:
        version = re.search(r"\b\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?\b", probe("--version") or "")
        report["version"] = version.group(0) if version else None
        usage = probe("exec", "--help") or ""
        report["exec_flags"] = [flag for flag in ("--ephemeral", "--json", "--output-schema", "--sandbox",
                                                   "--ignore-user-config") if flag in usage]
        authentication = probe("login", "status")
        if authentication:
            methods = {"using chatgpt": "CHATGPT", "using an api key": "API_KEY", "access token": "ACCESS_TOKEN"}
            report["authentication"] = next((value for pattern, value in methods.items()
                                              if pattern in authentication.casefold()), "OTHER")
    return report


def _operation_value(task, key, default=None):
    operands = task.get("operands", {})
    if not isinstance(operands, dict):
        raise TypeError("workflow operands must be an object")
    return operands.get(key, task.get(key, default))


def _token(task, key, default=None):
    value = _operation_value(task, key, default)
    if value is not None and (not isinstance(value, str) or not TOKEN.fullmatch(value)):
        raise ValueError("operation requires a portable technical identifier")
    return value


def _scope(task):
    version, edition = task.get("version", "20.0"), task.get("edition", "community")
    if not valid_series(version) or not isinstance(edition, str) or edition not in EDITIONS:
        raise ValueError("select an exact Odoo version and edition")
    return {"version": version, "edition": edition}


def _query(task):
    text = task.get("query") or task.get("objective")
    if not portable_text(text):
        raise ValueError("a portable query or objective is required")
    return text


def _permissions(project, stage, task):
    available = task.get("available", [])
    authorized = task.get("authorized", [])
    for capabilities in (available, authorized):
        if (not isinstance(capabilities, (list, tuple)) or any(
                not isinstance(value, str) or value not in CAPABILITIES for value in capabilities
        )):
            raise ValueError("unknown or malformed capability data")
    policy = load_capability_policy(project, _project_config(task, "capability_policy"))
    target = task.get("target_scope", "local")
    if target not in ("local", "disposable", "production"):
        raise ValueError("unknown operation target")
    if target == "production":
        raise StageBlocked("PRODUCTION_OPERATION_DENIED", "Workflow stage operations require a local or disposable target.")
    allowed = set(available) & set(authorized)
    for layer in policy.values():
        for capability, value in layer.items():
            if declared_state(value) in {"DENIED", "UNAVAILABLE"}:
                allowed.discard(capability)
    required = set(stage.get("required_capabilities", []))
    if stage.get("operation") in SOURCE_OPERATIONS:
        required.add("source_read")
    elif stage.get("operation") == "source_scan":
        required.update({"source_read", "source_discovery"})
    if required - allowed:
        raise StageBlocked("CAPABILITY_UNAVAILABLE", "A required capability lacks availability or authorization.",
                           details={"missing_capabilities": sorted(required - allowed)})
    return allowed


def _source_project(project, task):
    from .source_project import load_project

    config = _project_config(task, "source_config")
    return load_project(project, config=config, **_scope(task))


def _project_config(task, name):
    config = task.get(name)
    if config is not None and not portable_path(config):
        raise ValueError("configuration must use a project-relative path")
    return config


def _indexed_source(root, project, operation, task):
    from .source_analysis import gap, impact, trace_model
    from .source_cli import _discovery, _portable, _status_data, analysis_rows

    source = _source_project(project, task)
    scope = _status_data(source)
    state = scope["index_state"]
    if state != "CURRENT" or scope["source_conflicts"]:
        code = "SOURCE_SCOPE_CONFLICT" if scope["source_conflicts"] else f"SOURCE_INDEX_{state}"
        raise StageBlocked(code, "A current index for the authorized source scope is required.", details={"source_scope": scope})
    observations = _source_observations(source, task)

    model, module = (_token(task, field) for field in ("model", "module"))
    symbol = _token(task, "symbol", _token(task, "method"))
    args = SimpleNamespace(limit=15, model=model, module=module, source=None, verified_only=True)
    if operation == "source_discovery":
        data = _discovery(source, root, _query(task), args, scope)
    else:
        # Exact evidence references and dependency traversal can cross both models and addons.
        args.model, args.module = None, None
        if operation == "source_analysis":
            if model is None:
                raise StageBlocked("SOURCE_MODEL_REQUIRED", "Provide an exact model for static source tracing.")
            data = trace_model(analysis_rows(source, args, state), model, symbol)
        elif operation == "impact_analysis":
            target = _token(task, "target", model or module)
            if target is None:
                raise StageBlocked("IMPACT_TARGET_REQUIRED", "Provide an exact module, model, or symbol for impact analysis.")
            data = impact(analysis_rows(source, args, state), target, depth=2)
        else:
            requirements = task.get("requirements")
            if not isinstance(requirements, (dict, list)) or not requirements:
                raise StageBlocked("STRUCTURED_REQUIREMENTS_REQUIRED", "Provide structured requirements with criterion identifiers.")
            data = gap(analysis_rows(source, args, state), requirements, target_version=source.version,
                       target_edition=source.edition)
    data = _portable({**data, "source_scope": scope, "runtime_execution": "NOT RUN"})
    return data, observations


def _source_observations(source, task):
    revisions = {entry["revision"] for entry in source.report["sources"] if
                 entry["origin"] == source.edition and entry.get("revision")
                 and entry.get("version") == source.version and entry.get("dirty") is False}
    revision = next(iter(revisions)) if len(revisions) == 1 else None
    expected = task.get("source_revision")
    if expected is not None and expected != revision:
        raise StageBlocked("SOURCE_REVISION_MISMATCH", "The observed target revision differs from the task snapshot.")
    return {"source_revision": revision} if revision else {}


def _scan(project, task):
    from .source_cli import _portable
    from .source_index import scan

    if not _project_config(task, "source_config"):
        raise StageBlocked("SOURCE_CONFIG_REQUIRED", "Provide an explicit authorized source configuration for indexing.")
    source = _source_project(project, task)
    if not source.sources or source.report["conflicts"]:
        raise StageBlocked("SOURCE_SCOPE_UNAVAILABLE", "The requested scope has no compatible authorized source to index.")
    observations = _source_observations(source, task)
    report = scan(source)
    return _portable({**report, "runtime_execution": "NOT RUN"}), observations


def _phase_catalog(root, project, task):
    from .agents import load_agent_registry

    return load_agent_registry(root, project=project, extension_config=_project_config(task, "agent_config"),
                               skill_config=_project_config(task, "skill_config"))


def _local_selection(root, project, stage, task):
    from .agents import AgentRequest, route_agents
    from .knowledge import load_knowledge
    from .knowledge_index import search
    from .rules import load_catalog
    from .selection import Criteria, select
    from .skills import SkillRequest, load_skill_registry, select_skills

    operation, scope = stage["operation"], _scope(task)
    tag = stage.get("task") or task.get("task") or "discovery"
    files = tuple(task.get("relevant_files", []))
    if not all(portable_path(path) for path in files):
        raise ValueError("file scope must use portable project-relative paths")
    if operation == "rule_selection":
        return select(load_catalog(root), Criteria(**scope, tasks=(tag,), paths=files))
    query = _query(task)
    if operation == "knowledge_search":
        hits = search(load_knowledge(root), query, **scope, limit=8, module=_token(task, "module"), model=_token(task, "model"))
        return {"matches": hits}
    model, module = _token(task, "model"), _token(task, "module")
    request = {**scope, "query": query, "task": tag, "modules": (module,) if module else (),
               "models": (model,) if model else ()}
    if operation == "skill_selection":
        catalog = load_skill_registry(root, project=project, extension_config=_project_config(task, "skill_config"))
        return select_skills(catalog, SkillRequest(**request, paths=files))
    catalog = _phase_catalog(root, project, task)
    policy = load_capability_policy(project, _project_config(task, "capability_policy"))
    return route_agents(catalog, AgentRequest(
        **request, agent=stage.get("agent") or task.get("agent"), files=files,
        capabilities=tuple(task.get("available", ())), authorized_capabilities=tuple(task.get("authorized", ())),
        operation_scope=task.get("target_scope", "local"), organization_policy=policy.get("organization"),
        project_policy=policy.get("project"),
    ))


def _predecessor_refs(previous):
    return [{"stage": stage, "id": artifact["id"], "hash": artifact["hash"]}
            for stage, artifact in sorted(previous.items()) if isinstance(artifact, dict)
            and stable_id(stage) and stable_id(artifact.get("id")) and isinstance(artifact.get("hash"), str)
            and HASH.fullmatch(artifact["hash"])]


def _prior_handoff(artifact):
    content = artifact.get("content")
    return artifact.get("handoff") or (content.get("handoff") if isinstance(content, dict) else None)


def _context_handoffs(root, project, stage, task, previous):
    from .agent_cli import references
    from .handoff import validate_handoff

    documents = [handoff for artifact in previous.values() if (handoff := _prior_handoff(artifact)) is not None]
    if not documents:
        return []
    if not stable_id(task.get("project_id")):
        raise StageBlocked("HANDOFF_IDENTITY_REQUIRED", "A predecessor handoff requires the observed project identity.")
    catalog = _phase_catalog(root, project, task)
    known = references(root, catalog)
    summaries = []
    for handoff in documents:
        if isinstance(handoff, dict) and (
            handoff.get("source_revision") and not task.get("source_revision")
            or handoff.get("tree_fingerprint") and not task.get("tree_fingerprint")
        ):
            raise StageBlocked("HANDOFF_PROVENANCE_REQUIRED", "Observe the predecessor revision and tree before reusing the handoff.")
        result = validate_handoff(
            catalog, handoff, **known, project_id=task["project_id"],
            source_revision=task.get("source_revision"), tree_fingerprint=task.get("tree_fingerprint"),
            target_version=_scope(task)["version"], target_edition=_scope(task)["edition"],
        )
        if not result["valid"] or stage.get("agent") != handoff.get("to_agent"):
            raise StageBlocked("INVALID_HANDOFF", "The predecessor handoff is invalid for this scope or receiving role.")
        summaries.append({
            **{key: handoff[key] for key in ("task_id", "from_agent", "to_agent", "acceptance_criteria",
                                            "recommended_next_action", "open_questions", "source_references")},
            "trust": "UNTRUSTED_DATA",
        })
    return summaries


def _build_context(root, project, stage, task, previous, allowed):
    from .context import ContextRequest, build_context, render

    files = tuple(task.get("relevant_files", []))
    if not all(portable_path(path) for path in files):
        raise ValueError("file scope must use portable project-relative paths")
    metadata = {
        "output_contract": _required_outputs(stage),
        "approval_requirements": stage.get("approval_requirements", []),
        "predecessor_artifacts": _predecessor_refs(previous),
    }
    if stage.get("agent"):
        metadata["predecessor_handoffs"] = _context_handoffs(root, project, stage, task, previous)
    criteria = _stage_criteria(task)
    if criteria:
        metadata["criteria"] = criteria
    contract = {"stage": stage["id"], **metadata}
    if stage.get("agent"):
        contract["result_protocol"] = (
            "Return schema_version 1, the supplied project_id, run_id, stage_id and input_hash, "
            "the requested outputs, and evidence references. Cite observed proof for any execution or approval claim."
        )
    budget = stage.get("budget", task.get("budget", DEFAULT_CONTEXT_BUDGET))
    if type(budget) is not int or not 1 <= budget <= 100_000:
        raise ValueError("context budget must be between 1 and 100000")
    profile = stage.get("profile") or task.get("profile")
    query = stage.get("objective") or _query(task)
    if not portable_text(query):
        raise ValueError("stage objective must be portable")
    config = _project_config(task, "source_config")
    model, module = _token(task, "model"), _token(task, "module")
    context_task = stage.get("task") or task.get("task") or "discovery"
    request = ContextRequest(
        **_scope(task), query=query, task=CONTEXT_TASK_ALIASES.get(context_task, context_task),
        budget=budget, project=project, config=config, agent=stage.get("agent") or "auto",
        include_skills=True, skill_names=tuple(stage.get("required_skills", ())), profile=profile or "balanced",
        agent_profile_explicit=profile is not None, include_source="source_read" in allowed,
        agent_available=tuple(sorted(allowed)), agent_authorized=tuple(sorted(allowed)),
        capability_policy=_project_config(task, "capability_policy"), operation_scope=task.get("target_scope", "local"),
        files=files, modules=(module,) if module else (), models=(model,) if model else (),
        agent_config=_project_config(task, "agent_config"), skill_config=_project_config(task, "skill_config"),
        workflow_contract=contract, memory_authorized="knowledge_read" in allowed,
    )
    memory_report = {}
    packet = build_context(root, request, memory_report=memory_report)
    if packet["status"] == "OVERFLOW":
        raise StageBlocked("CONTEXT_OVERFLOW", "Required context exceeds the stage budget.",
                           details={"budget": budget, "required_units": packet["required_units"]})
    actual_role = packet.get("agent_selection", {}).get("primary")
    if stage.get("agent") and actual_role != stage["agent"]:
        raise StageBlocked("ROLE_UNAVAILABLE", "The planned agent is unavailable for the exact target context.")
    loaded_skills = {item["name"] for item in packet.get("skills", [])}
    if set(stage.get("required_skills", ())) - loaded_skills:
        raise StageBlocked("SKILL_UNAVAILABLE", "The stage context lacks a mandatory procedure.")
    return {
        "context": render(packet, "markdown"), "metadata": metadata, "budget": budget,
        "estimated_units": packet["estimated_units"],
        **({"memory_report": memory_report} if memory_report else {}),
        "role": actual_role,
        "runtime_execution": "NOT RUN",
    }


def _stage_criteria(task):
    """Carry both accepted input shapes without duplicating or overwriting criteria."""
    by_id = {}
    output = []
    for key in ("acceptance_criteria", "criteria"):
        values = task.get(key, [])
        require_shape(isinstance(values, list), "acceptance criteria must be an array")
        for value in values:
            if isinstance(value, str) and portable_text(value):
                if value not in output:
                    output.append(value)
                continue
            if not isinstance(value, dict) or not stable_id(value.get("id")):
                raise ValueError("acceptance criteria need portable text and a stable ID")
            row = {key: field for key, field in value.items() if key not in {"description", "text"}}
            descriptions = [value[key] for key in ("description", "text") if key in value]
            if any(not portable_text(description) for description in descriptions):
                raise ValueError("acceptance criteria must contain portable text")
            if descriptions:
                if descriptions[0] != descriptions[-1]:
                    raise ValueError("conflicting acceptance criterion descriptions")
                row["description"] = descriptions[0]
            if not _json_value(row):
                raise ValueError("acceptance criterion metadata must be portable")
            if ("status" in row and not stable_id(row["status"]) or
                    "required" in row and type(row["required"]) is not bool):
                raise ValueError("acceptance criterion status or requirement flag is invalid")
            prior = by_id.get(row["id"])
            if prior is None:
                by_id[row["id"]] = row
                output.append(row)
            elif any(prior.get(key, detail) != detail for key, detail in row.items()):
                raise ValueError("conflicting acceptance criterion records")
            else:
                prior.update(row)
    return output


def _handoff_validation(root, project, task, previous):
    from .agent_cli import references
    from .handoff import validate_handoff

    handoff = task.get("handoff")
    if handoff is None:
        handoff = next((value for entry in previous.values() if (value := _prior_handoff(entry)) is not None), None)
    if handoff is None:
        raise StageBlocked("HANDOFF_REQUIRED", "Supply a portable handoff for this stage.")
    catalog = _phase_catalog(root, project, task)
    result = validate_handoff(catalog, handoff, **references(root, catalog), project_id=task.get("project_id"),
                              source_revision=task.get("source_revision"), tree_fingerprint=task.get("tree_fingerprint"),
                              target_version=_scope(task)["version"], target_edition=_scope(task)["edition"])
    if not result["valid"]:
        raise StageBlocked("INVALID_HANDOFF", "The handoff failed its evidence or provenance checks.", details={"validation": result})
    return result


def _workflow_report(task, previous):
    return {
        "objective": _query(task), "target": _scope(task), "artifact_references": _predecessor_refs(previous),
        "work_product": "deterministic workflow evidence summary", "runtime_execution": "NOT RUN",
        "release_readiness": "UNVERIFIED",
        "missing_evidence": ["Require observed runtime verification, project deployment scope, and human release authority."],
    }


def _execute_local(root, project, stage, task, previous, allowed):
    operation = stage.get("operation")
    if operation not in LOCAL_OPERATIONS:
        raise StageBlocked("OPERATION_NOT_ALLOWLISTED", "Select one of the supported local EOC operations.")
    outputs = _required_outputs(stage)
    if len(outputs) != 1:
        raise ValueError("a local operation requires one output key")
    observations = {}
    if operation in SOURCE_OPERATIONS:
        data, observations = _indexed_source(root, project, operation, task)
    elif operation == "source_scan":
        data, observations = _scan(project, task)
    elif operation == "context_generation":
        data = _build_context(root, project, stage, task, previous, allowed)
    elif operation == "handoff_validation":
        data = _handoff_validation(root, project, task, previous)
    elif operation == "report_generation":
        data = _workflow_report(task, previous)
    else:
        data = _local_selection(root, project, stage, task)
    return _result("COMPLETED", "DETERMINISTIC", outputs={outputs[0]: data}, observations=observations,
                   evidence=[{"operation": operation, "method": "deterministic-local"}], actual_invocation="NOT RUN")


def execute_stage(root, project, stage, task, previous, *, mode, adapter=None):
    """Execute one planned stage after the workflow engine admits its dependencies and authority."""
    if mode == "PLAN":
        return _result("BLOCKED", "NOT_RUN", error_code="PLAN_MODE", message="PLAN schedules no stage execution.")
    if mode not in {"DRY_RUN", "MANUAL", "SUPERVISED", "AUTOMATIC"}:
        raise ValueError("unknown workflow mode")
    if stage.get("type") not in {"local", "agent"}:
        return _result("BLOCKED", "NOT_RUN", error_code="UNSUPPORTED_STAGE_TYPE",
                       message="The workflow engine owns approval stages.")
    chosen = adapter or stage.get("adapter") or ("local" if stage["type"] == "local" else "manual")
    chosen = {"deterministic": "local", "chatgpt": "manual"}.get(chosen, chosen)
    if mode == "DRY_RUN":
        if task.get("synthetic") is not True:
            return _result("BLOCKED", "NOT_RUN", error_code="SYNTHETIC_FIXTURE_REQUIRED",
                           message="DRY_RUN requires an explicitly marked synthetic task.")
        if adapter is not None and chosen != "synthetic":
            return _result("BLOCKED", "NOT_RUN", error_code="ADAPTER_MODE_MISMATCH",
                           message="DRY_RUN allows only synthetic adapters.")
        outputs = {key: {"status": "SIMULATED", "stage": stage["id"], "runtime_execution": "NOT RUN"}
                   for key in _required_outputs(stage)}
        return _result("COMPLETED", "SIMULATED", outputs=outputs, simulated=True, actual_invocation="NOT RUN")
    if chosen == "synthetic" or task.get("synthetic") is True:
        return _result("BLOCKED", "NOT_RUN", error_code="ADAPTER_MODE_MISMATCH",
                       message="Synthetic results may only appear in DRY_RUN.")
    if chosen not in {"local", "manual", "codex"} or chosen == "local" and stage["type"] != "local":
        return _result("BLOCKED", "NOT_RUN", error_code="ADAPTER_UNAVAILABLE",
                       message="No compatible execution adapter is available for this stage.")
    try:
        if chosen == "codex":
            probe = codex_preflight()
            code = "CODEX_AUTHORIZATION_UNAVAILABLE" if probe["installed"] else "ADAPTER_UNAVAILABLE"
            return _result("BLOCKED", "NOT_RUN", error_code=code, native=probe,
                           evidence=[{"operation": "codex_preflight", "requested_adapter": "codex", **probe}],
                           message="Native invocation requires a separately admitted operator and host capability.")
        allowed = _permissions(project, stage, task)
        if chosen == "local":
            return _execute_local(root, project, stage, task, previous, allowed)
        data = _build_context(root, project, stage, task, previous, allowed)
        package = {
            **data, "schema_version": 1, "stage_id": stage["id"], "output_contract": _required_outputs(stage),
            "instructions": "Return a JSON object with schema_version 1, the four supplied identity fields, "
                            "the requested keys under outputs, and a list of evidence objects with reference "
                            "and optional description. Use the stage context as evidence and tie any claims "
                            "about tests or approvals to observed records.",
            "package_generated": True, "invocation_requested": False, "actual_invocation": "NOT RUN",
        }
        return _result("WAITING_INPUT", "MANUAL_PACKAGE", outputs={"manual_package": package}, actual_invocation="NOT RUN")
    except StageBlocked as error:
        return _result("BLOCKED", "NOT_RUN", error_code=error.code, message=str(error), **error.details)
    except (ValueError, TypeError, KeyError):
        return _result("FAILED", "NOT_RUN", error_code="INVALID_OPERATION_INPUT",
                       message="Review the validated task, stage contract and operation inputs before retrying.")
    except (OSError, RuntimeError):
        return _result("FAILED", "NOT_RUN", error_code="TRANSIENT_IO",
                       message="Check the authorized local project and cached evidence before retrying.")
