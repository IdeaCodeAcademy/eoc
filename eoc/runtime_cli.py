"""Local matrix commands. Inputs select closed scenarios, never command fragments."""

from pathlib import Path

from .distribution import VERSION


def register(groups):
    platform = groups.add_parser("platform", help="local platform identity and capabilities")
    platform.add_argument("action", choices=("detect", "doctor"))
    group = groups.add_parser("runtime", help="isolated synthetic Odoo validation")
    subs = group.add_subparsers(dest="action", required=True)
    for key in ("list", "status", "doctor", "matrix", "validate", "report", "evidence", "cleanup"):
        cmd = subs.add_parser(key, allow_abbrev=False)
        if key not in ("list", "doctor"):
            cmd.add_argument("--project", type=Path, default=Path.cwd())
        if key in ("doctor", "validate"):
            cmd.add_argument("--sources", type=Path, required=key == "validate")
        if key in ("validate", "cleanup"):
            cmd.add_argument("--authorize-disposable", action="store_true")
        if key in ("cleanup", "evidence"):
            cmd.add_argument("--run-id", required=key == "cleanup")
        if key == "evidence":
            cmd.add_argument("--compact", action="store_true", help="Stage outcomes without raw observations")
        if key == "report":
            cmd.add_argument("--format", choices=["json", "csv", "markdown", "html"], default="json")
        if key == "validate":
            from .runtime_environment import Limits

            selection = cmd.add_mutually_exclusive_group(required=True)
            selection.add_argument("--recover-transfer", metavar="RUN_ID",
                                   help="Rebuild 19/18/16 Community receipts and retest 20 on fresh databases")
            selection.add_argument("--version")
            selection.add_argument("--versions", help="comma-separated exact series")
            cmd.add_argument("--browser", action="store_true")
            cmd.add_argument("--stability", action="store_true", help="Serial browser cohorts with fresh databases")
            for name, default in vars(Limits()).items():
                cmd.add_argument("--" + name.replace("_", "-"), type=int, default=default)


def doctor(rows, sources):
    import hashlib

    from .runtime_environment import dependencies, images, require, source_archive

    checks = {}
    for version, row in rows.items():
        try:
            identity = images(row)
            if sources:
                require(sources.is_absolute(), "Supply an absolute source directory.")
                dependencies(sources, row)
                with source_archive(sources, row).open("rb") as stream:
                    require(hashlib.file_digest(stream, "sha256").hexdigest() == row["archive_sha256"],
                            "Archive digest mismatch.")
            checks[version] = {"status": "PASS", "identity": identity, "archive": "PASS" if sources else "NOT_RUN"}
        except (OSError, ValueError):
            checks[version] = {"status": "BLOCKED", "reason": "Verify local Docker, image pins and source archive."}
    return {"status": "PASS" if all(v["status"] == "PASS" for v in checks.values()) else "BLOCKED",
            "scope": "Local prerequisite checks only", "checks": checks}


def report(runs, platforms=None):
    from .platform_support import detect
    from .runtime_environment import registry
    from .runtime_reconcile import coverage, reconcile

    if platforms is None:
        host = detect()
        platforms = [{"name": host["system"] + " " + host["machine"], "status": "UNVERIFIED",
                      "mode": "CLI host detection only", "identity": host}]
    return {"schema": 1, "product": VERSION, "production": "BLOCKED", "registry": registry(), "runs": runs,
            "platforms": list(platforms), "coverage": coverage(), "reconciliation": reconcile(runs)}


def run(args):
    from .doctor import installation
    from .project_setup import project_policy
    from .runtime_environment import (
        Limits,
        cleanup,
        history,
        names,
        registry,
        require,
        runner,
    )
    from .runtime_report import render

    action = args.action
    if action == "list":
        result = {"community": registry(), "postgres": runner.POSTGRES_IMAGE, "enterprise": "BLOCKED"}
    elif action == "doctor":
        result = doctor(registry(), args.sources)
    elif action == "cleanup":
        result = cleanup(args.project, args.run_id, authorized=args.authorize_disposable)
    elif action == "validate":
        from .runtime_matrix import validate

        for policy in (installation(), project_policy(args.project)):
            require(not policy or "runner" in policy["components"], "Enable runner in the installation and project.")
        limits = Limits(**{key: getattr(args, key) for key in vars(Limits())})
        versions = args.versions.split(",") if args.versions is not None else [args.version]
        try:
            if args.recover_transfer is not None:
                result = _recover_transfer(args, limits, validate)
            else:
                result = validate(args.project, args.sources, versions, limits, browser=args.browser,
                                  authorized=args.authorize_disposable, stability=args.stability)
        except KeyboardInterrupt:
            result = {"status": "CANCELLED", "reason": "Inspect runtime status for cleanup receipts."}
    else:
        runs = history(args.project)
        if action == "status":
            keys = ("id", "version", "status", "started", "seconds", "cleanup")
            result = {"runs": [{k: row.get(k) for k in keys} for row in runs]}
        elif action == "evidence":
            if args.run_id is not None:
                names(args.run_id)
                runs = [row for row in runs if row["id"] == args.run_id]
                require(runs, "No local evidence for this ID.")
            if args.compact:
                from .runtime_report import compact_receipt

                runs = [compact_receipt(row) for row in runs]
            result = {"runs": runs}
        else:
            result = report(runs)
    import sys

    output = render(result, getattr(args, "format", "json"))
    if not sys.stdout.isatty() and hasattr(sys.stdout, "buffer"):
        sys.stdout.buffer.write((output + "\n").encode("utf-8"))
    else:
        print(output)
    return {"BLOCKED": 3, "FAIL": 1, "PARTIAL": 4, "CANCELLED": 130}.get(result.get("status"), 0)


def _recover_transfer(args, limits, validate):
    """One bounded recovery. Never use a receipt to authorize execution."""
    from .runtime_environment import history, names, registry, require
    from .runtime_matrix import MAPPING, STAGES

    require(args.authorize_disposable and args.browser and limits.concurrency == 1,
            "Recovery requires --authorize-disposable, --browser and serial execution.")
    names(args.recover_transfer)
    prior = next((r for r in history(args.project) if r["id"] == args.recover_transfer), None)
    pins = registry()
    require(prior and prior["version"] == "20.0" and prior["edition"] == "community"
            and prior["revision"] == pins["20.0"]["revision"] and prior["status"] == "PARTIAL"
            and prior["cleanup"]["status"] == "PASS" and prior["browser_iterations"] == (3 if args.stability else 1),
            "Select a cleaned partial pinned 20.0 run and match its browser cohort.")
    stages = prior["stages"]
    require(all(stages.get(k, {}).get("status") == ("BLOCKED" if k == "transfer" else "PASS") for k in STAGES)
            and all(stages["transfer"].get("directions", {}).get(v, {}).get("reason")
                    == "No cleaned, upgraded source receipt." for v in MAPPING),
            "Only a missing transfer source set can be recovered automatically.")
    directions = stages["transfer"]["directions"]
    attempts = stages["browser"].get("attempts", [])
    require(all(directions[v].get("status") == "BLOCKED" for v in MAPPING)
            and len(attempts) == prior["browser_iterations"]
            and all(item.get("status") == "PASS" for item in attempts),
            "Inspect incomplete browser or mixed transfer results separately.")
    require(doctor({v: pins[v] for v in (*MAPPING, "20.0")}, args.sources)["status"] == "PASS",
            "Verify all four pinned archives, wheels and images before recovery.")
    result = {"recovery_of": prior["id"], "runs": [], "status": "BLOCKED"}
    for version in (*MAPPING, "20.0"):
        batch = validate(args.project, args.sources, [version], limits, browser=True,
                         authorized=True, stability=args.stability and version == "20.0")
        result["runs"].extend(batch["runs"])
        result["status"] = batch["status"]
        if batch["status"] != "PASS":
            return result
    from .runtime_reconcile import audit_transfer_recovery

    result.update(audit_transfer_recovery(prior, result["runs"]))
    return result
