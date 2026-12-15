"""The product command is singular. Plural commands describe Odoo evidence."""

from pathlib import Path

from . import versions
from .project_setup import project_policy
from .version_detection import detect


def register(groups):
    for label, actions in (("versions", ("list", "show", "support", "evidence", "detect", "validate")),
                           ("compatibility", ("check", "explain", "report", "coverage", "reconcile"))):
        group = groups.add_parser(label, help="inspect target Odoo series and static evidence")
        subs = group.add_subparsers(dest="action", required=True)
        for name in actions:
            cmd = subs.add_parser(name)
            cmd.add_argument("--format", choices=["json"], default="json")
            if name in {"coverage", "reconcile"}:
                if name == "reconcile":
                    cmd.add_argument("--project", type=Path, default=Path.cwd())
                continue
            if name == "explain":
                cmd.add_argument("id", help="exact fact ID from versions evidence")
            if name in {"show", "evidence", "support"}:
                cmd.add_argument("series", nargs="?" if name == "support" else None)
            if name not in {"list", "validate", "explain"}:
                cmd.add_argument("--edition", choices=["community", "enterprise"])
            if name in {"detect", "check", "report"}:
                cmd.add_argument("--project", type=Path, default=Path.cwd())
                cmd.add_argument("--config")
                cmd.add_argument("--version", help="requested Odoo series, never proof of runtime state")
                cmd.add_argument("--runtime-metadata", help="authorized project-relative JSON observation")
                cmd.add_argument("--mcp-metadata", help="authorized project-relative MCP observation")
                if name != "detect":
                    cmd.add_argument("--module")
                    cmd.add_argument("--revision", help="expected core revision")


def evidence(version, edition):
    return {"profile": versions.profile(version, edition), "source": versions.source(version),
            "facts": versions.facts(version, edition)}


def evaluate(observation, project, *, config=None, module=None, revision=None):
    from .compatibility import check

    version, edition = observation["version"], observation["edition"]
    revisions = observation["source_revisions"]
    if observation["conflicts"] or len(revisions) > 1 or (revision and revisions and revision not in revisions):
        return {"status": "CONFLICT", "detection": observation,
                "recommendation": "Resolve incompatible declarations or revisions first."}
    if not version or edition == "unknown" and observation["source_layout"] != "unknown":
        return {"status": "MISSING_EVIDENCE", "detection": observation}
    policy = project_policy(project)
    if policy and "quality" not in policy["components"]:
        raise ValueError("Project profile does not enable this compatibility check.")
    result = check(project, version=version, edition=edition if edition != "unknown" else "community",
                   module=module, revision=revision or next(iter(revisions), None), config=policy.get("config", config))
    result["detection"] = observation
    if edition == "unknown":
        result["scope_note"] = "Community comparison only. Project edition is unknown."
    return result


def run(args):
    action = args.action
    if action in {"coverage", "reconcile"}:
        from .runtime_environment import history
        from .runtime_reconcile import coverage, reconcile

        return coverage() if action == "coverage" else reconcile(history(args.project))
    if action == "validate":
        return versions.validate(args.root)
    if action == "explain":
        return versions.explain(args.id)
    edition = getattr(args, "edition", None) or "community"
    if action == "show":
        return versions.details(args.series, edition)
    if action == "evidence":
        return evidence(args.series, edition)
    if action in ("list", "support"):
        results = [versions.profile(v, edition) for v in versions.series()]
        if action == "list":
            results = [{key: row[key] for key in ("series", "tier", "status", "revision")} for row in results]
        elif args.series:
            return versions.profile(args.series, edition)
        return {"versions": results, "scope": "EOC static coverage, independent of vendor support."}
    observation = detect(args.project, config=args.config, version=args.version, edition=args.edition,
                         runtime_metadata=args.runtime_metadata, mcp_metadata=args.mcp_metadata)
    if action == "detect":
        return observation
    result = evaluate(observation, args.project, config=args.config, module=args.module, revision=args.revision)
    if action == "report" and observation["version"]:
        from .target_selection import matrix

        target = edition if observation["edition"] == "unknown" else observation["edition"]
        result["support"] = versions.details(observation["version"], target)
        if result["status"] != "CONFLICT":
            revision = args.revision or next(iter(observation["source_revisions"]), None)
            result["catalog"] = matrix(args.root, observation["version"], target, revision=revision)
    return result
