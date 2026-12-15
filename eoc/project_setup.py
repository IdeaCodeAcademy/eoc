"""Initialize a single selected project and validate its portable and private settings."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from .change_detection import project_identity
from .distribution import PROFILES, VERSION, components
from .installer import version_key
from .memory_schema import clean_text
from .platform_support import WINDOWS, windows_local
from .project_files import (
    apply_files,
    detach_files,
    digest,
    encode,
    ownership,
    read_file,
)
from .quality_catalog import BUILTINS
from .rules import EDITIONS, load_catalog, read_json, valid_series
from .source_project import SOURCE_NAME, _automatic, _compose, _read_config, _version

PROJECT = ".eoc/project.yaml"
LOCAL = ".eoc/local.yaml"
INSTALL = ".eoc/installation.json"
MCP = ".eoc/mcp.json"
CHOICES = {
    "scope": ("shared", "project", "venv"),
    "profile": tuple(PROFILES),
    "platform": ("manual", "codex", "chatgpt"),
    "edition": tuple(sorted(EDITIONS)),
    "docker": ("auto", "native", "compose"),
    "git": ("none", "ignore"),
    "mcp": ("off", "local"),
    "memory": ("manual", "off"),
    "quality_profile": BUILTINS,
    "language": ("en", "my"),
}
SOURCES = ("community", "custom", "enterprise", "oca")
ORG_FIELDS = {
    "name", "schema_version", "default_odoo_version", "allowed_versions", "default_profile",
    "allowed_profiles", "minimum_quality_profile", "preferred_quality_profile", "standards",
    "required_rules", "approved_skills", "approved_agents", "approved_agent_extensions",
    "git_conventions", "templates", "connectors",
}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def add_project_parser(groups):
    for name, help_text in (("init", "initialize an existing project"), ("setup", "run the project setup wizard"),
                            ("project", "manage a local project integration")):
        parser = groups.add_parser(name, help=help_text)
        if name == "project":
            parser.add_argument("action", choices=("detach",))
        parser.add_argument("--project", type=Path, default=Path.cwd())
        parser.add_argument("--dry-run", action="store_true", help="preview without local edits")
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--non-interactive", "--yes", action="store_true")
        mode.add_argument("--interactive", action="store_true")
        if name == "project":
            continue
        for key, choices in CHOICES.items():
            parser.add_argument("--" + key.replace("_", "-"), choices=choices,
                                type=str.upper if key == "quality_profile" else str.lower)
        parser.add_argument("--organization", type=Path, help="approved JSON-compatible YAML policy")
        parser.add_argument("--version-tools", action=argparse.BooleanOptionalAction, default=None,
                            help="opt in to the local version MCP tools with --mcp local")
        parser.add_argument("--requires-eoc", help="EOC release constraints, e.g. >=0.1.0,<1.0.0")
        parser.add_argument("--component", action="append", help="explicit component for the custom profile")
        parser.add_argument("--odoo-version", "--version", dest="version")
        parser.add_argument("--community", "--odoo-source", "--source", action="append", metavar="DIR")
        parser.add_argument("--custom-addons", "--addons", action="append", dest="custom", metavar="DIR")
        parser.add_argument("--enterprise", action="append", metavar="DIR", help="explicitly authorize this Enterprise root")
        parser.add_argument("--oca", action="append", metavar="DIR")


def _compatible(spec):
    _require(isinstance(spec, str) and 0 < len(spec) <= 128, "Invalid EOC product version constraint.")
    current = version_key(VERSION)
    for part in spec.split(","):
        match = re.fullmatch(r"(>=|<=|==|>|<)(.+)", part.strip())
        _require(match, "Use EOC release constraints, e.g. >=0.1.0,<1.0.0")
        op, value = match.groups()
        version = version_key(value)
        valid = {">=": current >= version, "<=": current <= version, "==": current == version,
                 ">": current > version, "<": current < version}
        _require(valid[op], "Installed EOC version is incompatible with this project.")


def _validate_policy(settings):
    for key, choices in CHOICES.items():
        _require(settings.get(key) in choices, f"Invalid project option {key}.")
    _require(valid_series(settings.get("version")), "Use an exact major.minor Odoo version.")
    _compatible(settings.get("requires_eoc"))
    org = settings.get("organization")
    _require(isinstance(org, dict), "Invalid organization policy.")
    _require(settings["profile"] in org.get("allowed_profiles", PROFILES), "Organization disallows this profile.")
    _require(settings["version"] in org.get("allowed_versions", [settings["version"]]),
             "Organization disallows this Odoo version.")
    _require(BUILTINS.index(settings["quality_profile"]) >= BUILTINS.index(org.get("minimum_quality_profile", "FAST")),
             "Quality profile falls below the organization minimum.")
    enabled = settings.get("components")
    _require(isinstance(enabled, list) and all(isinstance(item, str) for item in enabled)
             and enabled == components(settings["profile"], enabled if settings["profile"] == "custom" else ()),
             "Profile components differ from the active EOC release.")
    _require(settings["mcp"] != "local" or "mcp" in enabled, "Select a profile with MCP before enabling local MCP.")


def project_policy(project: Path) -> dict:
    """Uninitialized projects retain their original CLI behavior. Never adopt a copied identity."""
    project = Path(project).resolve(strict=True)
    ledger, _ = ownership(project)
    if INSTALL not in ledger and read_file(project, INSTALL) is None:
        _require(not any(row["owner"] == "init" for row in ledger.values()),
                 "Missing project installation record. Restore the original configuration.")
        return {}
    values = {}
    for name in (PROJECT, LOCAL, INSTALL):
        raw = read_file(project, name)
        row = ledger.get(name, {})
        _require(raw is not None and row.get("owner") == "init" and row.get("hash") == digest(raw),
                 f"Unmanaged or modified {name}. Review the change and restore your local configuration.")
        value = read_json(raw.decode("utf-8"))
        _require(isinstance(value, dict), f"Invalid project configuration {name}.")
        values[name] = value
    settings, identity = values[PROJECT], values[INSTALL]
    _require(settings.get("schema_version") == identity.get("schema_version") == 1,
             "Unsupported project schema. Use a compatible installation.")
    _require(identity.get("project_id") == project_identity(project), "Project moved or duplicated.")
    _validate_policy(settings)
    discovery = values[LOCAL].get("discovery")
    _require(isinstance(discovery, dict) and all(discovery.get(k) == settings[k] for k in ("version", "edition")),
             "Source target does not match project settings.")
    return {**settings, "config": LOCAL, "project_id": identity["project_id"],
            "installed_with": identity.get("installed_with"),
            "required_rules": settings["organization"].get("required_rules", [])}


def _organization(root, path):
    from .agents import load_agent_registry
    from .skills import load_skill_registry

    _require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 65536,
             "Supply a regular, approved organization configuration up to 64 KiB.")
    org = read_json(path.read_text(encoding="utf-8"))
    _require(isinstance(org, dict) and not org.keys() - ORG_FIELDS and type(org.get("schema_version")) is int
             and org["schema_version"] == 1, "Unsupported organization keys or schema version.")
    clean_text(org.get("name"), 100)
    for key in ("allowed_profiles", "allowed_versions", "standards", "required_rules", "approved_agents",
                "approved_skills", "git_conventions", "templates", "approved_agent_extensions"):
        if key in org:
            items = org[key]
            _require(isinstance(items, list) and 0 < len(items) <= 100 and all(isinstance(x, str) for x in items)
                     and len(items) == len(set(items)), f"Invalid organization list {key}.")
            for item in items:
                _require(clean_text(item, 512) == item, f"Invalid portable text in {key}.")
    _require(set(org.get("allowed_profiles", [])) <= PROFILES.keys()
             and isinstance(org.get("default_profile", "organization"), str)
             and org.get("default_profile", "organization") in PROFILES, "Invalid organization profile.")
    _require(all(map(valid_series, org.get("allowed_versions", [])))
             and valid_series(org.get("default_odoo_version", "20.0")), "Invalid organization Odoo series.")
    _require(all(org.get(key, "FAST") in BUILTINS for key in ("preferred_quality_profile", "minimum_quality_profile")),
             "Invalid organization quality profile.")
    _require(set(org.get("required_rules", [])) <= {rule.id for rule in load_catalog(root).rules},
             "Unknown required engineering rule.")
    _require(set(org.get("approved_skills", [])) <= load_skill_registry(root).skills.keys(),
             "Unknown approved skill.")
    _require(set(org.get("approved_agents", [])) <= load_agent_registry(root).agents.keys(),
             "Unknown approved agent.")
    _require(all(re.fullmatch(r"[a-z][a-z0-9_.-]{1,95}", entry) for entry in org.get("approved_agent_extensions", [])),
             "Invalid organization extension reference.")
    if "connectors" in org:
        from .mcp_connectors import validate_connectors

        entries = validate_connectors(org["connectors"])
        _require(all(not item["enabled"] and item["transport"] == "streamable-http" and "token_env" not in item
                     and not item.get("fixed") for item in entries.values()),
                 "Organization connector declarations must be disabled HTTP references without credentials.")
    return org


def _observe(project):
    files = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".codex/config.toml", ".codex/agents", ".codex/hooks.json",
             ".agents/skills", ".claude/skills", "skills", ".gitignore", ".mcp.json", ".editorconfig",
             ".idea", ".vscode", "rules", "eoc.discovery.yaml", "eoc.local.yaml", "odoo.conf",
             ".eoc/toolkit/installation.json", ".eoc/installation.json", ".eoc/rules", MCP)
    existing = [name for name in files if (project / name).resolve() == project / name and (project / name).exists()]
    hooks = project / ".git/hooks"
    has_hooks = (hooks.resolve() == hooks and hooks.is_dir() and any(
        not item.name.endswith(".sample") and not item.is_symlink() and item.is_file() for item in hooks.iterdir()))
    return {"existing": existing, "git": (project / ".git").exists(), "git_hooks": has_hooks,
            "compose": [item["path"] for item in _compose(project)[0]]}


def _defaults(args, project, old, org, observed):
    from .installer import managed_root

    base = managed_root()
    install = read_json((base / "installation.json").read_text(encoding="utf-8")) if base else {}
    scope = install.get("scope", "shared")
    config, _ = _read_config(project, None)
    declarations = (read_json(read_file(project, LOCAL).decode())["discovery"]["sources"] if old
                    else config.get("sources"))
    if declarations is None:
        declarations = _automatic(project)
        for name in ("custom_addons", "custom", "extra-addons", "OCA"):
            directory = project / name
            if directory.resolve() == directory and directory.is_dir() and not any(
                    directory.samefile(project / item["path"]) for item in declarations):
                declarations.append({"name": name, "type": "oca" if name == "OCA" else "custom", "path": name})
    _require(isinstance(declarations, list) and all(
        isinstance(entry, dict) and entry.keys() <= {"name", "path", "type", "optional", "addons"}
        and entry.get("type") in SOURCES and isinstance(entry.get("path"), str)
        and type(entry.get("optional", False)) is bool for entry in declarations), "Invalid discovery source list.")
    selected = {}
    for kind in SOURCES:
        roots = getattr(args, kind)
        if roots is None:
            roots = [entry["path"] for entry in declarations if entry["type"] == kind
                     and (old or (kind != "enterprise" and not Path(entry["path"]).is_absolute()))
                     and (not entry.get("optional") or (project / entry["path"]).is_dir())]
        selected[kind] = roots
    profile = org.get("default_profile", "organization" if org else install.get("profile", "developer"))
    preferred = org.get("preferred_quality_profile", org.get("minimum_quality_profile", "STANDARD"))
    values = {
        "scope": scope if scope in CHOICES["scope"] else "shared", "profile": profile,
        "language": "en", "platform": "manual", "git": "none", "mcp": "off",
        "quality_profile": preferred, "memory": "manual", "requires_eoc": ">=0.1.0,<1.0.0",
        "edition": "enterprise" if selected["enterprise"] else config.get("edition", "community"),
        "docker": "compose" if observed["compose"] else "native",
    }
    for key, suggested in values.items():
        values[key] = getattr(args, key, None) or old.get(key, suggested)
    detected = {_version(_directory(project, path))[0] for path in selected["community"]} - {None}
    values["version"] = (args.version or old.get("version") or config.get("version")
                         or org.get("default_odoo_version") or next(iter(detected), "20.0"))
    if args.version_tools is not None or (old.get("version_tools") and values["mcp"] == "local"):
        values["version_tools"] = old.get("version_tools", False) if args.version_tools is None else args.version_tools
    previous = (old or install)
    custom = previous.get("components", []) if previous.get("profile") == values["profile"] == "custom" else []
    values["component"] = args.component or custom
    return values, selected, declarations


def _directory(project, value):
    _require(isinstance(value, str) and value.strip(), "Supply a nonempty source root.")
    path = Path(value)
    if WINDOWS:
        _require(windows_local(project / path), "Choose a local source directory without links or junctions.")
    if not path.is_absolute():
        candidate = project / path
        _require(candidate.resolve() == candidate and candidate.is_relative_to(project),
                 "Relative source paths must stay inside the project without links.")
    else:
        candidate = path.resolve()
    _require(candidate.is_dir() and candidate != Path(candidate.anchor), "Supply an authorized source directory.")
    return candidate


def _sources(project, selected, declarations, version):
    sources, seen = [], set()
    for kind, paths in selected.items():
        for i, path in enumerate(paths, 1):
            directory = _directory(project, path)
            identity = (directory.stat().st_dev, directory.stat().st_ino)
            _require(identity not in seen, "Each source root may be registered only once.")
            seen.add(identity)
            _require(_version(directory)[0] in (None, version), "Source series differs from the requested Odoo version.")
            value = str(directory.relative_to(project)) if directory.is_relative_to(project) else str(directory)
            row = next((d for d in declarations if d["type"] == kind and d["path"] == path), {})
            entry = {"name": row.get("name", kind if i == 1 else f"{kind}_{i}"), "type": kind, "path": value}
            _require(isinstance(entry["name"], str) and SOURCE_NAME.fullmatch(entry["name"]),
                     "Invalid source name. Use an ASCII identifier.")
            if "addons" in row:
                _require(isinstance(row["addons"], list) and row["addons"], "Invalid addon list.")
                for part in row["addons"]:
                    _require(isinstance(part, str) and not Path(part).is_absolute(), "Invalid addon root.")
                    _directory(directory, part)
                entry["addons"] = row["addons"]
            sources.append(entry)
    _require(len({s["name"] for s in sources}) == len(sources), "Duplicate source names. Review root order.")
    return sources



def _wizard(values, selected):
    print("EOC project setup • Type ! to cancel at any prompt. Press Enter to keep the default.",
          file=sys.stderr)
    for key in ("language", "scope", "profile", "platform", "version", "edition", *SOURCES, "docker",
                "git", "mcp", "memory", "quality_profile"):
        if key in SOURCES:
            default = os.pathsep.join(selected[key])
            hint = f" directories separated by {os.pathsep}, '-' to omit"
        else:
            default = values[key]
            hint = " " + "/".join(CHOICES.get(key, ()))
        prompt = "ရွေးချယ်ပါ" if values["language"] == "my" else "Choose"
        answer = input(f"{prompt} {key}{hint} [{default}] > ").strip()
        if answer == "!":
            return False
        if key in SOURCES:
            if answer:
                selected[key] = [] if answer == "-" else answer.split(os.pathsep)
        elif answer:
            values[key] = answer.upper() if key == "quality_profile" else answer
        if key == "profile" and values["profile"] == "custom":
            choice = input("Components, separated by commas > ").strip()
            if choice == "!":
                return False
            if choice:
                values["component"] = [v.strip() for v in choice.split(",")]
    return True


def _plans(args, project, interactive):
    old = project_policy(project)
    org = old.get("organization", {})
    if args.organization:
        provided = _organization(args.root, args.organization)
        _require(not org or provided == org, "Review and detach the current policy before switching organizations.")
        org = provided
    observed = _observe(project)
    values, selected, declarations = _defaults(args, project, old, org, observed)
    if interactive and not _wizard(values, selected):
        return None
    custom = values.pop("component")
    values.update(schema_version=1, organization=org, components=components(values["profile"], custom))
    _require(not values.get("version_tools") or values["mcp"] == "local", "Version tools require local MCP.")
    _validate_policy(values)
    _require(not selected["enterprise"] or values["edition"] == "enterprise",
             "Explicit Enterprise roots require the enterprise edition.")
    sources = _sources(project, selected, declarations, values["version"])
    discovery = {key: values[key] for key in ("version", "edition")}
    identity = {"schema_version": 1, "project_id": project_identity(project),
                "installed_with": old.get("installed_with", VERSION)}
    files = {PROJECT: encode(values), LOCAL: encode({"discovery": {**discovery, "sources": sources}}),
             INSTALL: encode(identity)}
    if values["mcp"] == "local":
        grants = ["knowledge_read"]
        if "source" in values["components"]:
            grants += ["source_read", "source_discovery"]
        files[MCP] = encode({"schema_version": 1, "mcp": {"enabled": True, "server": {
            **({"version_tools": True} if values.get("version_tools") else {}),
            "profile": "developer", "read_only": True, "source_config": LOCAL, "capabilities": grants, **discovery
        }, "connectors": {}}})
    sections = {".gitignore": "/.eoc/"} if values["git"] == "ignore" else {}
    details = {"project_id": identity["project_id"], "profile": values["profile"],
               "target": discovery, "source_types": [s["type"] for s in sources],
               "scope": values["scope"], "platform": values["platform"], "quality_profile": values["quality_profile"],
               "organization": bool(org), "detected": observed, "language": values["language"],
               "config": LOCAL, "components": values["components"], "git_ignore_recommendation": "/.eoc/",
               "next": "Run eoc doctor --offline before eoc scan."}
    return files, sections, details


def run_project(args):
    """Never initialize a runtime ledger or perform remote actions from the wizard."""
    project = args.project.resolve(strict=True)
    interactive = args.interactive or ((args.group == "setup" or sys.stdin.isatty())
                                       and not args.non_interactive and not args.dry_run)
    try:
        if args.group == "project":
            def apply(preview):
                return detach_files(project, dry_run=preview)
            details = {"retained": ["source", "workflow evidence", "memory", "private backups", "indexes", "audit"]}
        else:
            plan = _plans(args, project, interactive)
            if plan is None:
                return {"status": "CANCELLED"}
            files, sections, details = plan

            def apply(preview):
                return apply_files(project, "init", files, sections=sections, dry_run=preview, replace_owner=True)

        preview = apply(True)
        if args.dry_run or preview["status"] == "CONFLICT":
            return {**details, **preview}
        if interactive:
            print(json.dumps({**details, **preview}, ensure_ascii=False, indent=2), file=sys.stderr)
            prompt = "ပြောင်းလဲမှုများကို အတည်ပြုရန် yes ဟုရိုက်ပါ" if details.get("language") == "my" else "Apply these changes?"
            if input(f"{prompt} [yes/N] > ").strip().lower() != "yes":
                return {"status": "CANCELLED"}
        return {**details, **apply(False)}
    except (EOFError, KeyboardInterrupt):
        return {"status": "CANCELLED"}

