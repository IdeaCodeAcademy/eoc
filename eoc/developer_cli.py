"""Project-aware routing for the existing EOC command handlers."""

import json
from pathlib import Path

from .distribution import PROFILES, resource_root
from .doctor import diagnose, identity, installation, summary
from .project_setup import add_project_parser, project_policy, run_project
from .quality_catalog import BUILTINS

LIFECYCLE = ("install", "update", "repair", "rollback", "uninstall")
MANAGEMENT = ("benchmark", "platform", "runtime", "compare", "migration", "init", "setup", "project", "doctor", "version", "versions", "compatibility",
              "status", "configuration", "completion")
COMPONENT = {"scan": "source", "discover": "source", "gap": "source", "handoff": "agents", "task": "agents",
             "commands": "workflows", "checkpoint": "memory"}
COMMANDS = (*MANAGEMENT, *LIFECYCLE, "export", "scan", "discover", "rules", "knowledge", "source", "skills",
            "agents", "context", "workflows", "quality", "memory", "hooks", "runner", "mcp", "commands", "gap")


def register(groups):
    from . import benchmark_cli, migration_cli, runtime_cli, version_cli

    benchmark_cli.register(groups)
    runtime_cli.register(groups)
    migration_cli.register(groups)
    version_cli.register(groups)
    add_project_parser(groups)
    for action in ("version", "doctor", "status", "configuration", "completion"):
        sub = groups.add_parser(action, help=f"local {action} information")
        if action == "completion":
            sub.add_argument("shell", choices=("bash", "zsh", "fish"))
        elif action != "version":
            if action == "configuration":
                sub.add_argument("action", choices=("show",))
            sub.add_argument("--project", type=Path, default=Path.cwd())
            if action == "doctor":
                sub.add_argument("--offline", action="store_true", help="all diagnostics are read-only and local")
                sub.add_argument("--profile", choices=PROFILES, type=str.lower)
    groups.add_parser("scan", help="alias for source scan, use --project to select a root")
    groups.add_parser("export", help="export chatgpt --output PATH for manual use")
    for name in LIFECYCLE:
        groups.add_parser(name, help=f"{name} an isolated local installation")


def _completion(shell):
    names = " ".join(COMMANDS)
    if shell == "bash":
        return f"complete -W '{names}' eoc"
    if shell == "zsh":
        return f"compdef '_arguments \"1:command:({names})\"' eoc"
    return f"complete -c eoc -f -n '__fish_use_subcommand' -a '{names}'"


def manage(args):
    if args.group == "benchmark":
        from .benchmark_cli import run

        return run(args)
    if args.group == "runtime":
        from .runtime_cli import run

        return run(args)
    if args.group in {"compare", "migration"}:
        from .migration_cli import run

        settings = project_policy(args.project)
        for layer in (installation(), settings):
            if layer and "source" not in layer["components"]:
                raise ValueError("The selected profile does not enable source analysis.")
            if layer and getattr(args, "include_memory", False) and (
                    "memory" not in layer["components"] or layer.get("memory") == "off"):
                raise ValueError("Memory is disabled.")
        return run(args)
    if args.group == "platform":
        from .platform_support import run

        result = run(args)
    elif args.group in {"versions", "compatibility"}:
        from .version_cli import run

        if args.action in {"detect", "check", "report"}:
            active = installation()
            need = "source" if args.action == "detect" else "quality"
            if active and need not in active["components"]:
                raise ValueError(f"Installation profile does not enable {need}.")
        result = run(args)
    elif args.group == "version":
        result = identity()
    elif args.group == "completion":
        print(_completion(args.shell))
        return 0
    elif args.group == "doctor":
        result = diagnose(args.root, args.project, args.profile)
    elif args.group in ("configuration", "status"):
        result = summary(args.project)
    else:
        result = run_project(args)
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2 if args.verbose else None))
    return {"FAIL": 1, "CONFIRMED_INCOMPATIBILITY": 1, "CONFLICT": 3, "BLOCKED": 3,
            "CANCELLED": 130}.get(result.get("status"), 0)


def _project(args, argv):
    explicit = getattr(args, "project", None)
    project = Path(explicit or Path.cwd()).resolve()
    if not any(arg == "--project" or arg.startswith("--project=") for arg in argv):
        for parent in project.parents:
            if (project / ".eoc/installation.json").exists() or (project / ".git").exists():
                break
            if (parent / ".eoc/installation.json").exists():
                raise ValueError("Nested project directory. Select the intended root explicitly with --project.")
            if (parent / ".git").exists():
                break
    return project


def bind(args, argv):
    """Use only the active project's validated target. Profiles select features, never authority."""
    project = _project(args, argv)
    state = installation()
    settings = project_policy(project) if (project / ".eoc").exists() else {}
    needed = COMPONENT.get(args.group, args.group)
    for layer in (state, settings):
        if not layer:
            continue
        enabled = set(layer["components"])
        if needed == "mcp" and getattr(args, "action", "") not in ("serve", "test"):
            continue
        if needed == "mcp" and layer is state and state["mcp"]:
            continue
        if needed not in enabled:
            raise ValueError(f"The selected profile does not enable {needed}. Review eoc configuration show.")
        if any(getattr(args, "include_" + key, False) and key not in enabled for key in ("source", "skills", "memory")):
            raise ValueError("Requested context component is disabled by profile.")
    if args.group == "knowledge":
        args.cache_root = project if settings or getattr(args, "project", None) or resource_root().name == "_data" else args.root
    if args.group in ("source", "discover", "gap") and args.project is None:
        args.project = args.root if "--root" in argv and not settings else project
    if needed in {"knowledge", "rules", "agents", "skills", "context", "workflows", "memory"} and (
            hasattr(args, "version") or args.group in ("commands", "workflows")):
        _bind_observation(args, argv, project, settings)
    if not settings:
        return
    if settings["memory"] == "off" and (needed == "memory" or getattr(args, "include_memory", False)):
        raise ValueError("Project memory is disabled.")
    if hasattr(args, "project"):
        args.project = project
    for key in ("version", "edition"):
        if hasattr(args, key):
            if any(s == "--" + key or s.startswith("--" + key + "=") for s in argv) and getattr(args, key) != settings[key]:
                raise ValueError("Requested Odoo target conflicts with the initialized project.")
            setattr(args, key, settings[key])
    uses_source = needed == "source" or getattr(args, "include_source", False)
    if uses_source and hasattr(args, "config"):
        if args.config and args.config != settings["config"]:
            raise ValueError("Source configuration differs from the initialized project.")
        args.config = settings["config"]
    if hasattr(args, "source_config") and args.group in {"memory", "quality", "commands", "workflows"}:
        if args.source_config and args.source_config != settings["config"]:
            raise ValueError("Review and reinitialize changed source settings.")
        if args.group in {"memory", "quality"} or (
            args.group == "workflows" and args.action in {"plan", "run"}
        ) or (args.group == "commands" and args.action == "invoke" and not getattr(args, "run_id", None)):
            args.source_config = settings["config"]
    if args.group in ("workflows", "commands"):
        args.project_target = {k: settings[k] for k in ("version", "edition")}
        floor = settings["organization"].get("minimum_quality_profile")
        quality = getattr(args, "quality_profile", None)
        if floor and quality and (quality not in BUILTINS or BUILTINS.index(quality) < BUILTINS.index(floor)):
            raise ValueError("Workflow quality profile falls below the organization minimum.")
    if args.group == "rules" and args.action == "select":
        args.id = sorted(set(args.id) | set(settings["required_rules"]))
    if args.group == "context":
        args.rule_id = sorted(set(args.rule_id) | set(settings["required_rules"]))
    if args.group == "quality" and args.quality_command == "check":
        if not any(x == "--profile" or x.startswith("--profile=") for x in argv):
            args.profile = settings["quality_profile"]
        minimum = settings["organization"].get("minimum_quality_profile")
        if minimum and (args.profile not in BUILTINS or BUILTINS.index(args.profile) < BUILTINS.index(minimum)):
            raise ValueError("Quality checks must meet the organization minimum.")


def _bind_observation(args, argv, project, settings):
    """An explicit project target outranks a parser default. Do not invent source proof."""
    from .source_project import _read_config, load_project

    configured = settings.get("config") or getattr(args, "source_config", None)
    if not (settings or configured or any((project / name).is_file() for name in (
            "odoo/release.py", "release.py", "odoo/odoo/release.py", "eoc.discovery.yaml", "eoc.local.yaml"))):
        return
    observed = load_project(project, config=configured)
    declared, _ = _read_config(project, configured)
    if observed.report["conflicts"]:
        raise ValueError("Conflicting Odoo declarations. Inspect eoc versions detect before proceeding.")
    revisions = {s.revision for s in observed.sources if s.type == "community" and s.revision}
    if len(revisions) > 1:
        raise ValueError("Multiple Community revisions. Choose one authorized checkout.")
    args.community_revision = next(iter(revisions), None)
    if settings:
        return
    if not declared.get("version") and not any(s.version for s in observed.sources):
        return
    for key in ("version", "edition"):
        if hasattr(args, key):
            explicit = any(arg == "--" + key or arg.startswith("--" + key + "=") for arg in argv)
            if explicit and getattr(args, key) != getattr(observed, key) and (key == "version" or key in declared):
                raise ValueError("Requested target conflicts with the detected Odoo project.")
            if not explicit:
                setattr(args, key, getattr(observed, key))
    if args.group in ("commands", "workflows"):
        args.project_target = {"version": observed.version, "edition": observed.edition}


def forward(argv):
    if argv and argv[0] in LIFECYCLE:
        from .installer import main

        return main(argv)
    if argv[:2] in (["setup", "codex"], ["setup", "chatgpt"], ["export", "chatgpt"]):
        from .platform_setup import main

        return main(argv)
    return None
