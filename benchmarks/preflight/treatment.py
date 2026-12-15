"""Operator-only offline condition B probes, independent of participant workspaces."""

import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from eoc import knowledge_index, source_index
from eoc.agents import AgentRequest, route_agents
from eoc.benchmark_experiment import FACTS
from eoc.benchmark_isolation import endpoints, fingerprint, safe_name
from eoc.distribution import resource_root
from eoc.knowledge import load_knowledge
from eoc.mcp_dispatch import registry as mcp_tools
from eoc.mcp_policy import load_host
from eoc.mcp_services import invoke
from eoc.memory_search import search
from eoc.memory_store import MemoryStore
from eoc.quality import run_quality
from eoc.rules import load_catalog
from eoc.runtime_environment import registry
from eoc.selection import Criteria, select
from eoc.skills import SkillRequest, select_skills
from eoc.source_analysis import discover
from eoc.source_project import load_project
from eoc.target_selection import agents_for
from eoc.versions import facts
from eoc.workflow_catalog import load_workflow_catalog, plan_workflow

# Explicit routing probes test the named catalogs independently of natural-language ranking.
PROFILES = {
    "module": ("backend", "module-architecture", "architect", "module-development"),
    "backend": ("backend", "orm", "backend-developer", "feature-development"),
    "frontend": ("frontend", "owl", "frontend-developer", "feature-development"),
    "discovery": ("discovery", "source-discovery", "source-researcher", "existing-feature-discovery"),
    "bugfix": ("backend", "debugging", "debugger", "bug-fixing"),
    "security": ("review", "security-review", "security-reviewer", "security-review"),
    "multi_company": ("review", "multi-company", "security-reviewer", "security-review"),
    "performance": ("performance", "performance-analysis", "performance-engineer", "performance-optimization"),
    "migration": ("migration", "version-migration", "migration-engineer", "migration-analysis"),
    "reporting": ("frontend", "qweb", "report-developer", "feature-development"),
    "integration": ("integration", "api-integration", "integration-engineer", "feature-development"),
    "testing": ("review", "regression-testing", "qa-engineer", "test-generation"),
    "business": ("discovery", "requirement-analysis", "business-analyst", "requirement-analysis"),
}


def _result(ok, **details):
    return {"status": "PASS" if ok else "FAIL", **details}


def _catalogs(task, checks):
    root = resource_root()
    version, revision = task["version"], task["source"]["revision"]
    profile, procedure, role, workflow = PROFILES[task["category"]]
    target = {"version": version, "edition": "community"}
    request = {**target, "query": task["title"], "modules": tuple(task["modules"])}
    rules = select(load_catalog(root), Criteria(**target, tasks=(profile,), community_revision=revision))
    checks["rules"] = _result(bool(rules["selected"]), profile=profile, selected=len(rules["selected"]))

    knowledge = load_knowledge(root)
    query = " ".join((task["title"], *task["modules"]))
    hits = knowledge_index.search(knowledge, query, **target, community_revision=revision)
    scoped = facts(**target, revision=revision)
    # A lexical miss on a fictional title is valid. Test a shared documented topic independently.
    control = knowledge_index.search(knowledge, "module access rights", **target, community_revision=revision)
    checks["knowledge"] = _result(bool(scoped and control), version=version, revision=revision,
                                  version_facts=len(scoped), topic_hits=len(hits), control_hits=len(control))

    catalog = load_workflow_catalog(root)
    agents = agents_for(catalog.agents, **target, revision=revision)
    skill = "odoo-" + procedure
    skills = select_skills(agents.skills, SkillRequest(**request, skills=(skill,)))
    order = skills["ordering"]
    ready = skills["primary"] == skill and skill in order and all(agents.skills.load_body(s) for s in order)
    checks["skills"] = _result(ready, primary=skill, bodies=len(order), guidance=skills["status"])

    request["agent"] = "odoo-" + role
    route = route_agents(agents, AgentRequest(**request))
    role_ok = route["primary"] == request["agent"] and bool(agents.load_body(route["primary"]))
    checks["agents"] = _result(role_ok, primary=route["primary"], guidance=route["status"], invocation="NOT_RUN")

    plan = plan_workflow(catalog, request, workflow=workflow)
    checks["workflows"] = _result(plan["status"] == "PLANNED" and plan["execution"] == "NOT RUN"
                                  and plan["workflow"] == workflow and bool(plan["included"])
                                  and plan["selection"]["primary_agent"] == request["agent"],
                                  workflow=workflow, stages=len(plan["included"]), execution="NOT_RUN")


def _quality(project, version):
    project.mkdir()
    (project / "__manifest__.py").write_text('{"name": "Syntax control"}\n', encoding="utf-8")
    (project / "__init__.py").write_text("", encoding="utf-8")
    path = project / "check.py"

    def run(text):
        path.write_text(text, encoding="utf-8")
        return run_quality(project, changes=[path.name], profile="FAST", version=version, edition="community",
                           catalog_root=resource_root())

    good = run('"""Disposable syntax control."""\n')
    bad = run('def broken(:\n')
    controls = all(report["status"] == state and any(
        row["check_id"] == "python-syntax" and row["status"] == state and row["path"] == path.name
        for row in report["results"]) for report, state in ((good, "PASS"), (bad, "FAIL")))
    return _result(controls,
                   profile="FAST", valid=good["status"], malformed=bad["status"],
                   applicable=good["summary"]["PASS"], executed=good["metrics"]["executed_gates"])


def _warm(project, task, checks):
    """Use a separate synthetic project. No cold session receives the rehearsal lesson."""
    project.mkdir()
    version = task["version"]
    (project / "FACTS.md").write_text(FACTS, encoding="utf-8")
    store = MemoryStore(project, root=resource_root(), allow_source=True, allow_organization=False)
    topic = "Reporting timezone"
    lesson = store.add({"schema_version": 1, "type": "engineering_lesson", "scope": "project",
                        "versions": [version], "editions": ["community"], "title": topic,
                        "problem": "Project conventions", "resolution": FACTS, "summary": FACTS,
                        "evidence": [{"origin": "project", "path": "FACTS.md"}]})

    def retrieve(series):
        return search(store, topic, version=series, edition="community")["selected"]

    hidden = not retrieve(version)
    for action in ("review", "approve", "activate"):
        store.transition(lesson["id"], action, actor="fixture-reviewer", reason="Predefined synthetic facts")
    hits = retrieve(version)
    outside = retrieve("19.0" if version == "20.0" else "20.0")
    checks["memory"] = _result(hidden and len(hits) == 1 and hits[0]["id"] == lesson["id"] and not outside,
                                scope="synthetic_warm_project", candidate_hidden=hidden, active_hits=len(hits),
                                other_series_hits=len(outside))

    grants = ["knowledge_read", "memory_read"]
    server = {"read_only": True, "profile": "developer", "capabilities": grants, "organization_memory": False,
              "version": version, "edition": "community", "revision": task["source"]["revision"]}
    path = project / ".eoc/mcp.json"
    path.write_text(json.dumps({"schema_version": 1, "mcp": {"enabled": True, "server": server}}), encoding="utf-8")
    path.chmod(0o600)
    host = load_host(resource_root(), project)
    names = mcp_tools(host)
    bound = (host.capabilities == set(grants) and host.transport == "stdio" and not host.connectors
             and not host.organization_memory and "eoc_memory_search" in names and "eoc_knowledge_search" in names
             and "eoc_memory_candidates" not in names and "eoc_source_status" not in names)
    # As in 12A, MCP cannot revalidate project-file evidence without a source grant.
    found = invoke(host, "eoc_memory_search", {"query": topic}) if bound else {}
    known = invoke(host, "eoc_knowledge_search", {"query": "module access rights"}) if bound else {}
    checks["mcp"] = _result(bound and found["trust"] == "UNTRUSTED_DATA" and found["total"] == 0
                            and known["total"] > 0, grants=grants, read_only=bound, knowledge_hits=known.get("total"),
                            project_memory_hits=found.get("total"), local_dispatch=bound,
                            transport_execution="NOT_RUN", external_connections=0)


def _source(project, sources, version, source, required):
    """Copy only this task's allowlisted regular files into a private discovery root."""
    base = project / version
    files = {}
    for name in source["files"]:
        relative = safe_name(name)
        src = sources / version / relative
        if (relative.parts[0] not in ("odoo", "addons") or src.resolve(strict=True) != src
                or not src.is_file() or src.stat().st_size > 8_000_000):
            raise ValueError("Unsafe source input.")
        dest = base / "community" / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        files[name] = src.read_bytes()
        dest.write_bytes(files[name])
    config = {"sources": [{"name": "community", "type": "community", "path": "community"}]}
    (base / "eoc.discovery.yaml").write_text(json.dumps(config), encoding="utf-8")
    project_info = load_project(base, version=version, edition="community")
    if project_info.report["conflicts"] or project_info.report["target"]["confidence"] != "source-match":
        return _result(False, reason="series_evidence")
    before = source_index.status(project_info)
    source_index.scan(project_info)
    after = source_index.status(project_info)
    modules = source_index.entities(project_info, kinds=["module"])
    declared = {m["name"] for m in modules if m["manifest_valid"]}
    matches = sum(any(row["name"] == name for row in discover(modules, name)["candidates"])
                  for name in required if name in declared)
    return _result(before["state"] == "MISSING" and after["state"] == "CURRENT" and matches == len(required) > 0,
                   version=version, files=len(files), sha256=fingerprint(files),
                   modules=len(modules), candidates=matches, diagnostics=len(after["diagnostics"]),
                   index=after["state"], functional_fit="UNVERIFIED")


def verify(project: Path, task: dict, sources: Path | None) -> dict:
    """Check disposable offline capabilities on one validation case. Never invoke a participant."""
    checks = {k: {"status": "BLOCKED"} for k in ("rules", "knowledge", "skills", "agents", "workflows",
                                                "quality_gates", "memory", "mcp", "source_discovery")}
    report = {"status": "FAIL", "capabilities": checks, "native_codex": "NOT_RUN"}
    try:
        if project.is_symlink() or not project.is_dir() or any(project.iterdir()):
            return {**report, "reason": "fresh_project_required"}
        if (task["split"] != "validation" or task["edition"] != "community"
                or task["category"] not in PROFILES or ("origin" in task["source"]) != (task["category"] == "migration")
                or any(source["revision"] != registry()[v]["revision"] for v, source in endpoints(task))):
            return {**report, "reason": "invalid_scope"}
        with TemporaryDirectory(dir=project.resolve(strict=True)) as workspace:
            lab = Path(workspace)
            _catalogs(task, checks)
            checks["quality_gates"] = _quality(lab / "quality", task["version"])
            _warm(lab / "warm", task, checks)
            if sources is not None:
                if sources.is_symlink():
                    raise ValueError("Unsafe source directory.")
                try:
                    root = sources.resolve(strict=True)
                    rows = [_source(lab, root, version, src, task["modules"]) for version, src in endpoints(task)]
                    checks["source_discovery"] = _result(all(row["status"] == "PASS" for row in rows),
                                                        partial=True, endpoints=rows)
                except FileNotFoundError:
                    checks["source_discovery"]["reason"] = "missing_input"
            else:
                checks["source_discovery"]["reason"] = "sources_not_supplied"
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error):
        return {**report, "reason": "probe_error"}
    statuses = {c["status"] for c in checks.values()}
    report["status"] = "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "PASS"
    return report
