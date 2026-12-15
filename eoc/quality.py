"""Profile evaluation and portable evidence for EOC quality operations."""

from __future__ import annotations

import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import monotonic
from urllib.parse import quote

from .change_detection import ChangeSet, impact
from .compatibility import classification, static_rows
from .quality_catalog import ROOT, aggregate, load_quality_catalog
from .quality_operations import OPERATIONS, observation
from .quality_scope import prepare_scope
from .quality_store import get_report, save_report
from .quality_tools import ADAPTER_GATES, execute_tool
from .security_conventions import CATALOG
from .workflow_store import digest, redact, utc_now

STATIC_GATES = {"QG-03", "QG-04", "QG-05", "QG-06", "QG-07", "QG-09"}
MAX_RESULTS = 1000


def _authority(root):
    """Bind cached results to the executable validators, rules, and security catalog."""
    names = ("quality.py", "quality_operations.py", "quality_tools.py", "quality_scope.py", "quality_catalog.py",
             "source_parsers.py", "source_python.py", "source_xml.py", "source_parse_types.py",
             "compatibility.py", "versions.py", "security_conventions.py", "source_frontend.py", "source_project.py")
    paths = [Path(__file__).with_name(name) for name in names]
    paths.extend(ROOT / "versions" / name for name in ("registry.yaml", "facts.json", "sources.json"))
    paths.extend([CATALOG, root / "rules/registry.yaml", *sorted((root / "rules").rglob("*.md"))])
    return digest([sys.version, [sha256(path.read_bytes()).hexdigest() for path in paths
                                 if path.is_file() and not path.is_symlink()]])


def _runtime(scope, request_id, *, root, workflow_run_id, stage_id, strict):
    if not request_id:
        return None, "No trusted local runner result was selected."
    try:
        from .local_runner import runner_results_for_quality

        result = runner_results_for_quality(scope.project, request_id, root=root)
    except (ImportError, OSError, ValueError):
        return None, "Trusted runner result is unavailable, stale or outside the authorized project."
    binding = {"project_id": scope.project_id, "source_revision": scope.revision}
    environment = result.get("environment", {})
    if (environment.get("version"), environment.get("edition")) != (scope.version, scope.edition):
        return None, "Runner environment does not match the selected Odoo target."
    if workflow_run_id is not None or stage_id is not None:
        binding.update(workflow_run_id=workflow_run_id, stage_id=stage_id)
    if (any(result.get(key) != value for key, value in binding.items()) or len(scope.modules) != 1
            or result.get("module") not in scope.modules or result.get("module_sha256") is None
            or result["module_sha256"] != scope.module_digests.get(result["module"])):
        return None, "Runner evidence does not bind the selected module, target revision, or workflow stage."
    if strict and result.get("test_profile", "").upper() != "STRICT":
        return None, "Runner evidence must use the STRICT runtime profile for strict quality enforcement."
    return result, ""


def _row(gate, raw, *, scope, hook_id, required, duration):
    status = raw["status"]
    rules = [rule for rule in gate["rules"] if rule != "EOC-V20-001" or scope.version == "20.0" and scope.evidence]
    if raw["validation_method"] == "static" and status != "NOT_APPLICABLE":
        raw = {**raw, "compatibility_status": classification(raw, scope)}
    severity = {"FAIL": "error" if required else "warning", "BLOCKED": "error" if required else "warning",
                "WARNING": "warning"}.get(status, "note")
    return {**raw, "gate_id": gate["id"], "hook_id": hook_id, "required": required, "severity": severity,
            "related_rule": rules[0] if rules else None, "related_rules": rules, "source_revision": scope.revision,
            "content_fingerprint": scope.fingerprint, "timestamp": utc_now(), "duration_ms": round(duration * 1000, 3)}


def _operation(gate, scope, context):
    if gate == "QG-12" and context["purpose"] == "verification":
        return [observation("readiness", "NOT_APPLICABLE",
                            "Technical verification and release readiness have separate workflow criteria.",
                            method="workflow-ledger")]
    return [*OPERATIONS[gate](scope, context), *static_rows(gate, scope)]


def run_quality(project: Path, *, changes=None, module=None, profile="FAST", version=None, edition=None, revision=None,
                source_config=None, organization_config=None, project_config=None, runtime_request_id=None, staged=False,
                catalog_root=None, persist=False, changed=False, query=None, workflow_run_id=None, stage_id=None,
                purpose="release", _gate=None, _hook_id=None, _timeout=10) -> dict:
    """Evaluate only allowlisted quality operations against project-local inputs."""
    start = monotonic()
    root = Path(catalog_root or ROOT).resolve(strict=True)
    project = Path(project).resolve(strict=True)
    catalog = load_quality_catalog(root, project=project, organization_config=organization_config,
                                   project_config=project_config)
    profile = profile.upper()
    if profile not in catalog.profiles:
        raise ValueError(f"unknown quality profile: {profile}")
    if purpose not in {"release", "verification"} or purpose == "verification" and not (workflow_run_id and stage_id):
        raise ValueError("verification scope requires workflow and stage identities")
    if query is not None and (not isinstance(query, str) or not query.strip() or len(query) > 500
                              or any(ord(char) < 32 for char in query)):
        raise ValueError("quality discovery requires a short, nonempty feature query")
    scope = prepare_scope(project, changes=changes, changed=changed, staged=staged, module=module, version=version,
                          edition=edition, revision=revision, source_config=source_config)
    selection = catalog.profiles[profile]
    strict = selection["strict"]
    selected_gates = [_gate] if _gate else selection["gates"]
    runtime, reason = _runtime(scope, runtime_request_id, root=root, workflow_run_id=workflow_run_id, stage_id=stage_id,
                               strict=strict)
    context = {"strict": strict, "query": query, "runtime": runtime, "runtime_reason": reason,
               "runtime_requested": runtime_request_id, "workflow_run_id": workflow_run_id, "purpose": purpose,
               "stage_id": stage_id}
    fingerprint = digest([scope.fingerprint, profile, selection, catalog.gates, _authority(root), query, purpose,
                          workflow_run_id, stage_id, runtime_request_id, (runtime or {}).get("result_digest"),
                          _gate, _hook_id, source_config])
    cache_key = fingerprint if (persist and not runtime_request_id and not selection["tools"]
                                and scope.source_state["state"] != "CURRENT" and set(selected_gates) <= STATIC_GATES) else None
    if cache_key:
        cached = get_report(project, cache_key=cache_key)
        if cached is not None:
            report = {**cached, "metrics": {**cached["metrics"], "cache_hits": len(selected_gates), "executed_gates": 0,
                                           "duration_ms": round((monotonic() - start) * 1000, 3)}}
            save_report(project, report, cache_key=cache_key)
            return report
    findings, durations = [], {}
    for gate_id in selected_gates:
        gate = catalog.gates[gate_id]
        required = gate_id in selection["required_gates"] or bool(_hook_id)
        began = monotonic()
        raw = _operation(gate_id, scope, context)
        elapsed = monotonic() - began
        if len(raw) > MAX_RESULTS:
            fixed = [item for item in raw if item["status"] in {"FAIL", "BLOCKED"}]
            head = (fixed + [item for item in raw if item["status"] not in {"FAIL", "BLOCKED"}])[:MAX_RESULTS - 1]
            raw = [*head, observation(gate["checks"][0], "BLOCKED", "Result limit reached before complete reporting.")]
        findings.extend(_row(gate, item, scope=scope, hook_id=_hook_id, required=required, duration=elapsed)
                        for item in raw)
        for tool in selection["tools"]:
            if ADAPTER_GATES[tool] != gate_id:
                continue
            tool_start = monotonic()
            raw = execute_tool(tool, scope, root, timeout=_timeout)
            findings.extend(_row(gate, item, scope=scope, hook_id=_hook_id,
                                 required=tool in selection.get("required_tools", []), duration=monotonic() - tool_start)
                            for item in raw)
        durations[gate_id] = round((monotonic() - began) * 1000, 3)
    if scope.issues:
        gate = catalog.gates[selected_gates[0]]
        findings.extend(_row(gate, observation(gate["checks"][0], "BLOCKED", "Selected input could not be verified.",
                                              path=None if path == "." else path, evidence=[{"reason": issue}]),
                             scope=scope, hook_id=_hook_id, required=True, duration=0) for path, issue in scope.issues)
    findings.sort(key=lambda row: (row["gate_id"], row["path"] or "", row["line"] or 0,
                                   row["check_id"], row["status"], row["validation_method"], row["explanation"]))
    result = aggregate(findings)
    relationship_evidence = None
    if scope.change_set and not _hook_id and selection["strict"]:
        relationship_evidence = impact(project, scope.change_set, config=source_config, version=scope.version,
                                       edition=scope.edition)
    report = redact({"schema_version": 1, "profile": profile, **result, "fingerprint": fingerprint,
                     "scope": {"project_id": scope.project_id, "paths": list(scope.paths), "modules": scope.modules,
                               "module_digests": scope.module_digests, "content_fingerprint": scope.fingerprint,
                               "version": scope.version, "edition": scope.edition, "source_revision": scope.revision,
                               "observed_revision": scope.source_state["observed_revision"],
                               "evidence_revision": scope.source_state["evidence_revision"],
                               "staged": scope.staged, "mode": "changed" if changes is not None or changed or staged
                               else "module" if module else "project", "purpose": purpose,
                               "workflow_run_id": workflow_run_id, "stage_id": stage_id, "impact": relationship_evidence},
                     "results": findings, "timestamp": utc_now(),
                     "metrics": {"selected_files": len(scope.paths), "read_files": len(scope.data), "cache_hits": 0,
                                 "executed_gates": len(selected_gates), "gate_duration_ms": durations,
                                 "duration_ms": round((monotonic() - start) * 1000, 3)}})
    if persist:
        save_report(project, report, cache_key=cache_key)
        from .memory_learning import auto_collect

        auto_collect(project, "quality", fingerprint)
    return report


def quality_hook_handlers(project, *, source_config=None, organization_config=None, project_config=None,
                          runtime_request_id=None, catalog_root=None, profile="FAST", query=None):
    """Bind hook event observations to fixed gate identifiers."""
    from .hooks import _QUALITY_ADAPTER

    def handler(gate):
        def evaluate(event, hook, timeout):
            if gate in {"QG-01", "QG-02", "QG-08", "QG-10", "QG-11", "QG-12"} and not event.files:
                changes = None
            else:
                changes = ChangeSet(event.project_id, event.files, "git-index" if event.staged else "hook", digest(
                    [asdict(item) for item in event.files]))
            report = run_quality(project, changes=changes, profile=profile, staged=event.staged,
                                 version=event.version, edition=event.edition, revision=event.revision,
                                 source_config=source_config, organization_config=organization_config,
                                 project_config=project_config, runtime_request_id=runtime_request_id,
                                 workflow_run_id=event.workflow_id, stage_id=event.stage_id, catalog_root=catalog_root,
                                 query=query, _gate=gate, _hook_id=hook.id, _timeout=timeout)
            return {"status": report["status"], "findings": report["results"], "fingerprint": report["fingerprint"]}
        evaluate._adapter = _QUALITY_ADAPTER
        return evaluate

    return {f"quality:{gate}": handler(gate) for gate in OPERATIONS}


def _sarif(report):
    findings = [row for row in report["results"] if row["status"] in {"FAIL", "WARNING", "BLOCKED"}]
    rules = {}
    results = []
    for row in findings:
        rule = f"{row['gate_id']}-{row['check_id']}"
        rules[rule] = {"id": rule, "name": row["check_id"], "properties": {"gateId": row["gate_id"]}}
        item = {"ruleId": rule, "level": row["severity"], "message": {"text": row["explanation"]},
                "properties": {"status": row["status"], "sourceRevision": row["source_revision"],
                               "contentFingerprint": row["content_fingerprint"]}}
        if row["path"]:
            location = {"artifactLocation": {"uri": quote(row["path"], safe="/")}}
            if row["line"]:
                location["region"] = {"startLine": row["line"]}
            item["locations"] = [{"physicalLocation": location}]
        results.append(item)
    return {"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
            "runs": [{"tool": {"driver": {"name": "Everything Odoo Code", "rules": list(rules.values())}},
                      "results": results}]}


def render_report(report, format="text"):
    """Return a complete portable report, preserving distinct results."""
    from json import dumps

    if format in {"json", "sarif"}:
        return dumps(_sarif(report) if format == "sarif" else report, ensure_ascii=False, indent=2)
    heading = f"{report['profile']} quality — {report['status']}"
    lines = [f"# {heading}", ""] if format == "markdown" else [heading]
    for row in report["results"]:
        file = row["path"] or ""
        if file and row["line"]:
            file += f":{row['line']}"
        label = f"{row['gate_id']} {row['check_id']} {row['status']}"
        suffix = f" ({file})" if file else ""
        entry = f"{label}{suffix} — {row['explanation']}"
        lines.append(f"- {entry}" if format == "markdown" else entry)
        if row["recommended_correction"]:
            lines.append(("  " if format == "markdown" else "    ") + row["recommended_correction"])
    return "\n".join(lines)
