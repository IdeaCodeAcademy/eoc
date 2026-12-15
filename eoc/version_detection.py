"""Local observations only. Never import Odoo, evaluate manifests or query a live service."""

import ast
import re
from pathlib import Path

from .distribution import VERSION
from .rules import EDITIONS, read_json, safe_path, valid_series
from .source_project import _directories, _read_config, _safe_under, _text, load_project
from .versions import profile, series

BRANCH = re.compile(r"(?:refs/heads/)?([1-9]\d?\.\d+)(?:[-_/].*)?$")
IMAGE = re.compile(r"""(?m)^[ \t]+image:[ \t]*["']?(?:[\w.:-]+/)*odoo:([1-9]\d?)(?:\.(\d+))?(?=[-@"'\s]|$)""")
MODULE = re.compile(r"[a-zA-Z0-9_]{1,100}")


def _metadata(project, path):
    if not path:
        return {}
    record = read_json(_text(safe_path(project, str(path))))
    if (not isinstance(record, dict) or set(record) - {"version", "edition", "installed_enterprise_modules"}
            or not valid_series(record.get("version")) or record.get("edition", "community") not in EDITIONS
            or not isinstance(record.get("installed_enterprise_modules", []), list)
            or not all(isinstance(key, str) and MODULE.fullmatch(key)
                       for key in record.get("installed_enterprise_modules", []))):
        raise ValueError("Supply a minimal authorized metadata record with a valid Odoo series.")
    return record


def _addons(project):
    versions, enterprise, dependencies = set(), set(), set()
    count = unresolved = 0
    for item in project.sources:
        if item.type == "community":
            continue
        for root in item.addons:
            for addon in [root, *_directories(root)]:
                path = _safe_under(root, addon / "__manifest__.py")
                if not path or not path.is_file():
                    continue
                if count >= 500:
                    return versions, dependencies & (enterprise | {"web_enterprise"}), count, unresolved, True
                count += 1
                if item.type == "enterprise":
                    enterprise.add(addon.name)
                try:
                    record = ast.literal_eval(_text(path))
                except (OSError, ValueError, SyntaxError, RecursionError, TypeError):
                    unresolved += 1
                    continue
                if not isinstance(record, dict):
                    unresolved += 1
                    continue
                match = re.fullmatch(r"([1-9]\d\.\d+)(?:\.\d+){1,3}", str(record.get("version", "")))
                if match:
                    versions.add(match[1])
                if item.type != "enterprise" and isinstance(record.get("depends"), (list, tuple)):
                    dependencies.update(d for d in record["depends"] if isinstance(d, str) and MODULE.fullmatch(d))
    return versions, dependencies & (enterprise | {"web_enterprise"}), count, unresolved, False


def hints(report):
    branches, images = set(), set()
    for entry in [*report["sources"], report["git"]]:
        match = BRANCH.fullmatch(entry.get("branch") or "")
        if match:
            branches.add(match[1])
    for entry in report["compose"]:
        images.update(entry.get("image_versions", []))
    return branches, images


def detect(project, *, version=None, edition=None, config=None, runtime_metadata=None, mcp_metadata=None):
    from .project_setup import project_policy

    project = Path(project).resolve(strict=True)
    settings = project_policy(project) if (project / ".eoc").exists() else {}
    if settings and config and config != settings["config"]:
        raise ValueError("Use the registered project source configuration.")
    config = settings.get("config", config)
    declared, _ = _read_config(project, config)
    local = load_project(project, version=version, edition=edition, config=config)
    report = local.report
    runtime = _metadata(project, runtime_metadata)
    mcp = _metadata(project, mcp_metadata)
    addon, dependencies, count, unresolved, limited = _addons(local)
    branches, images = hints(report)
    configured = settings.get("version", declared.get("version"))
    target_edition = settings.get("edition", declared.get("edition"))
    versions = {s.version for s in local.sources if s.version}
    pins = {profile(v)["revision"]: v for v in series()}
    revisions = {s.revision for s in local.sources if s.type == "community" and s.revision}
    commits = {pins[r] for r in revisions if r in pins}
    observations = [("release", v) for v in sorted(versions)] + [("pinned_commit", v) for v in sorted(commits)]
    observations.extend((key, value) for key, value in (
        ("runtime", runtime.get("version")), ("mcp", mcp.get("version")),
        ("configured", configured), ("requested", version)) if value)
    candidates = {v for _, v in observations}
    conflicts, warnings, missing = [], [], []
    if len(candidates) > 1:
        conflicts.append("Target, source or supplied runtime evidence disagrees.")
    for label, values in (("branch", branches), ("image", images)):
        if values and (len(values | candidates) > 1 or (not candidates and len(images | branches) > 1)):
            conflicts.append(f"Review the {label} series against active declarations.")
    if candidates and addon - candidates:
        warnings.append("Addon compatibility differs from the target. Check each manifest.")
    if not versions:
        missing.append("core release metadata")
    if not revisions:
        missing.append("core Git revision")
    if not runtime and not mcp:
        missing.append("authorized runtime metadata")
    origins = {s.type for s in local.sources}
    enterprise = "enterprise" in origins
    installed = set(runtime.get("installed_enterprise_modules", [])) | set(mcp.get("installed_enterprise_modules", []))
    reported = {record["edition"] for record in (runtime, mcp) if record.get("edition")}
    editions = {value for value in (target_edition, edition, *reported) if value}
    if installed:
        editions.add("enterprise")
    if len(editions) > 1:
        conflicts.append("Requested and observed editions differ.")
    if dependencies and ("community" in editions or not editions and not enterprise and "community" in origins):
        conflicts.append("A Community target declares an Enterprise dependency.")
    if (dependencies or "enterprise" in editions) and not enterprise:
        missing.append("authorized Enterprise source")
    layout = ("mixed" if enterprise and (origins - {"enterprise"}) else "enterprise-capable" if enterprise
              else "community" if "community" in origins else "unknown")
    effective = next(iter(editions)) if len(editions) == 1 else "unknown"
    if not editions and layout == "community":
        effective = "community"
    resolved = None if conflicts else observations[0][1] if observations else None
    status = "CONFLICT" if conflicts else "RESOLVED" if resolved else "UNKNOWN"
    basis = ("CONFLICT" if conflicts else observations[0][0] if observations else
             "HINT_ONLY" if branches or images or addon else "NONE")
    return {"status": status, "project_id": local.identity, "product_version": VERSION,
            "requested": version, "configured": configured, "version": resolved,
            "detected_source": sorted(versions), "runtime_version": runtime.get("version"),
            "mcp_version": mcp.get("version"), "addon_versions": sorted(addon), "git_versions": sorted(branches),
            "docker_versions": sorted(images), "source_revisions": sorted(revisions),
            "matched_pins": sorted(commits), "confidence_basis": basis,
            "evidence": [{"origin": key, "version": val} for key, val in observations],
            "sources": report["sources"], "git": report["git"], "compose": report["compose"],
            "edition": effective, "source_layout": layout, "enterprise_source": enterprise,
            "enterprise_dependencies": sorted(dependencies), "enterprise_installed_reported": sorted(installed),
            "enterprise_claims": "UNVERIFIED", "license_authorization": "UNKNOWN",
            "runtime_editions": sorted(reported), "runtime_verification": "NOT RUN",
            "manifest_sample": {"count": count, "unresolved": unresolved, "truncated": limited},
            "missing": missing, "conflicts": conflicts, "warnings": warnings,
            "recommendation": ("Align source, configuration and runtime before proceeding." if conflicts
                               else "Select a verified core or configure the intended target." if not resolved
                               else "Check the exact source revision and runtime before implementation.")}
