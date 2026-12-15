"""Offline diagnostics. Do not start peers, execute project scripts or initialize stores."""

import json
import platform
import shutil
import sqlite3
import sys
from contextlib import closing
from importlib import metadata
from pathlib import Path

from .distribution import NAME, PROFILES, SCHEMAS, VERSION, verify_resources
from .mcp_contract import SDK


def installation():
    from .installer import managed_root

    home = managed_root()
    if not home:
        return {}
    state = json.loads((home / "installation.json").read_text(encoding="utf-8"))
    if state["version"] != VERSION or state["schemas"] != SCHEMAS:
        raise ValueError("Incompatible installation. Inspect the local release manifest.")
    return {key: state[key] for key in ("version", "profile", "components", "scope", "mcp")}


def identity():
    from .versions import series

    return {"name": NAME, "executable": "eoc", "version": VERSION, "python": platform.python_version(),
            "platform": sys.platform, "architecture": platform.machine(), "odoo_target": "20.0",
            "odoo_profiles": list(series()), "schemas": SCHEMAS, "production_release": "BLOCKED"}


def _sdk():
    try:
        return metadata.version("mcp")
    except metadata.PackageNotFoundError:
        return None


def summary(project, *, profile=None):
    from .project_setup import project_policy

    settings = project_policy(project)
    state = installation()
    active = profile or settings.get("profile") or state.get("profile", "developer")
    selected = set(PROFILES[active] if profile and active != "custom" else
                   settings.get("components", state.get("components", PROFILES[active])))
    installed = set(PROFILES["full"])
    scope = installed.intersection(selected, state.get("components", installed))
    sdk = _sdk()
    available = installed - ({"mcp"} if sdk != SDK else set())
    return {**identity(), "managed": bool(state), "profile": active,
            "installation_profile": state.get("profile"), "installed_core": True,
            "installed_components": sorted(installed - ({"mcp"} if not sdk else set())),
            "enabled_components": sorted(scope), "available_components": sorted(available),
            "authorized_capabilities": "Separate project and operation grants required",
            "external_writes": "BLOCKED", "mcp_sdk": sdk, "initialized": bool(settings),
            "project": {k: settings[k] for k in ("project_id", "version", "edition", "profile", "scope",
                        "requires_eoc", "platform", "quality_profile", "git", "memory", "mcp", "docker",
                        "language", "required_rules") if k in settings}}


def _registries(root):
    from .agents import load_agent_registry
    from .hooks import EVENTS, load_registry
    from .knowledge import load_knowledge
    from .mcp_dispatch import PROMPTS, RESOURCES, catalog
    from .memory_schema import TYPES
    from .quality_catalog import load_quality_catalog
    from .rules import load_catalog
    from .skills import load_skill_registry
    from .workflow_catalog import load_workflow_catalog

    workflows = load_workflow_catalog(root)
    return {"rules": len(load_catalog(root).rules), "knowledge": len(load_knowledge(root).documents),
            "skills": len(load_skill_registry(root).skills), "agents": len(load_agent_registry(root).agents),
            "workflows": len(workflows.workflows), "commands": len(workflows.commands),
            "events": len(EVENTS), "hooks": len(load_registry(root).hooks),
            "quality_gates": len(load_quality_catalog(root).gates), "memory_types": len(TYPES),
            "tools": len(catalog()), "resources": len(RESOURCES), "prompts": len(PROMPTS)}


def _check_db(path):
    from . import knowledge_index, memory_database, source_index, workflow_store

    if path.resolve() != path or not path.is_file():
        raise ValueError("Unsafe database.")
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")):
        return "WARNING"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=1)) as db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("Database integrity error.")
        identities = {"source": (source_index._APPLICATION_ID, source_index._SCHEMA_VERSION),
                      "knowledge": (knowledge_index._APPLICATION_ID, knowledge_index._SCHEMA_VERSION),
                      "workflows": (workflow_store.APPLICATION_ID, workflow_store.SCHEMA_VERSION),
                      "memory": (memory_database.APPLICATION, memory_database.VERSION)}
        name = "source" if path.stem.startswith("source-") else path.stem
        if name in identities:
            observed = (db.execute("PRAGMA application_id").fetchone()[0], db.execute("PRAGMA user_version").fetchone()[0])
            if observed != identities[name]:
                raise ValueError("Database identity or version differs.")
    return "PASS"


def diagnose(root, project, profile=None):
    from .mcp_policy import load_host
    from .source_index import index_relative, status
    from .source_project import load_project

    project = project.resolve()
    checks = []

    def check(name, state, required=False, hint=None, detail=None):
        row = {"check": name, "status": state, "required": required}
        if hint and state != "PASS":
            row["remedy"] = hint
        if detail is not None:
            row["detail"] = detail
        checks.append(row)

    check("python", "PASS" if sys.version_info >= (3, 11) else "FAIL", True, "Use Python 3.11 or newer.")
    check("core_dependencies", "PASS", True, detail={"sqlite": sqlite3.sqlite_version})
    try:
        check("resources", "PASS", True, detail=verify_resources(root))
        check("registries", "PASS", True, detail=_registries(root))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        check("package", "FAIL", True, "Verify the release hashes and reinstall or repair the application.")
    info = identity()
    try:
        info = summary(project, profile=profile)
        check("installation", "PASS", True, detail="managed" if info["managed"] else "source or direct Python install")
        check("project_identity", "PASS" if info["initialized"] else "NOT_CONFIGURED",
              info["initialized"], "Use eoc init in the authorized project.")
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        check("configuration", "FAIL", True, "Check ownership, project location, EOC version and local policy.")
    sdk = _sdk()
    check("mcp_sdk", "PASS" if sdk == SDK else "NOT_CONFIGURED" if not sdk else "WARNING",
          False, "Use the pinned optional wheels for protocol sessions.", sdk)
    folder = project / ".eoc"
    source_path = folder / "source.sqlite3"
    if info.get("initialized"):
        try:
            target = load_project(project, config=".eoc/local.yaml")
            source_path = project / index_relative(target.version, target.edition)
            conflicts = target.report["conflicts"]
            check("source_directories", "FAIL" if conflicts else "PASS" if target.sources else "WARNING",
                  True, "Check configured roots and target series.", {"roots": len(target.sources)})
            if not Path(str(source_path) + "-wal").exists():
                index = status(target)["state"]
                check("source_index", {"MISSING": "NOT_CONFIGURED", "CURRENT": "PASS"}.get(index, "WARNING"),
                      False, "Review authorized roots and run eoc scan.", index)
            else:
                check("source_index", "WARNING", False, "Retry when the source index is idle.")
        except (OSError, ValueError, RuntimeError, sqlite3.Error):
            check("source", "FAIL", True, "Check source configuration, paths and index ownership.")
    else:
        check("source_index", "NOT_APPLICABLE")
    stores = {name: folder / f"{name}.sqlite3" for name in ("memory", "workflows", "quality", "source", "knowledge")}
    stores["source"] = source_path
    if info.get("initialized"):
        from .local_runner import Runner

        try:
            stores["runner"] = Runner(root, project).ledger
        except (ValueError, OSError):
            check("runner_store", "BLOCKED", False, "Review project and operator runner storage separation.")
    for name, path in stores.items():
        if not path.exists() and not path.is_symlink():
            check(name + "_store", "NOT_CONFIGURED")
            continue
        try:
            result = _check_db(path)
        except (OSError, sqlite3.Error, ValueError):
            result = "FAIL"
        check(name + "_store", result, True, "Check ownership and schema. Back up data before any recovery.")
    try:
        if (folder / "mcp.json").exists() or (folder / "mcp.json").is_symlink():
            from .mcp_dispatch import registry

            check("mcp_configuration", "PASS", False, detail={"tools": len(registry(load_host(root, project)))})
        else:
            check("mcp_configuration", "NOT_CONFIGURED")
    except (ValueError, OSError, KeyError, TypeError):
        check("mcp_configuration", "BLOCKED", False, "Check the private file mode and explicit host grants.")
    for name in ("git", "docker", "codex", "ruff"):
        check(name, "PASS" if shutil.which(name) else "NOT_CONFIGURED", False,
              "Install separately if needed.", "executable lookup only")
    check("git_project", "PASS" if (project / ".git").exists() else "NOT_CONFIGURED")
    check("controlled_runner", "BLOCKED" if shutil.which("docker") else "NOT_CONFIGURED", False,
          "Use a separate runner preflight and obtain approval for a disposable target.")
    failed = any(row["required"] and row["status"] in {"FAIL", "BLOCKED"} for row in checks)
    return {**info, "status": "FAIL" if failed else "PASS", "offline": True, "checks": checks}
