"""Arguments and output for EOC quality inspection."""

import argparse
import json
import sys
from pathlib import Path

from .quality import render_report, run_quality
from .quality_catalog import ROOT, load_quality_catalog
from .quality_store import get_report

FORMATS = ("text", "json", "markdown", "sarif")


def add_quality_parser(groups):
    quality = groups.add_parser("quality", help="inspect and run local quality gates")
    quality.add_argument("--project", type=Path, default=Path.cwd(), help="explicit local project root")
    subgroups = quality.add_subparsers(dest="quality_command", required=True)
    listing = subgroups.add_parser("list", help="list quality operations and profiles")
    check = subgroups.add_parser("check", help="run an allowlisted validation profile")
    explain = subgroups.add_parser("explain", help="show one quality gate's scope and requirements")
    report = subgroups.add_parser("report", help="read the latest or a selected historical report")
    for item in (listing, check, explain, report):
        item.add_argument("--project", type=Path, default=argparse.SUPPRESS, help="explicit local project root")
        item.add_argument("--format", choices=FORMATS if item in {check, report} else ("text", "json"), default="text")
    for item in (listing, check, explain):
        item.add_argument("--organization-config", help="organization quality extension in the selected project")
        item.add_argument("--project-config", help="quality profile extension in the selected project")
    selection = check.add_mutually_exclusive_group()
    selection.add_argument("--changed", action="store_true")
    selection.add_argument("--staged", action="store_true")
    selection.add_argument("--module")
    check.add_argument("--profile", default="FAST")
    check.add_argument("--version")
    check.add_argument("--edition", choices=("community", "enterprise"))
    check.add_argument("--revision")
    check.add_argument("--source-config", help="Phase 3 source configuration in the selected project")
    check.add_argument("--query", help="feature query for the discovery gate")
    check.add_argument("--runtime-request", "--runtime-request-id", dest="runtime_request")
    check.add_argument("--workflow-run")
    check.add_argument("--stage")
    check.add_argument("--no-store", action="store_true")
    explain.add_argument("gate")
    report.add_argument("--fingerprint")
    return quality


def run_quality_command(args):
    try:
        command = args.quality_command
        root = Path(getattr(args, "root", ROOT))
        if command == "check":
            report = run_quality(args.project, changes=None, module=args.module, profile=args.profile, version=args.version,
                                 edition=args.edition, revision=args.revision, source_config=args.source_config,
                                 organization_config=args.organization_config, project_config=args.project_config,
                                 catalog_root=root, runtime_request_id=args.runtime_request, staged=args.staged,
                                 changed=args.changed, query=args.query, workflow_run_id=args.workflow_run,
                                 stage_id=args.stage, persist=not args.no_store)
            print(render_report(report, args.format))
            return 1 if report["status"] == "FAIL" else 2 if report["blocking"] else 0
        if command == "report":
            report = get_report(args.project, fingerprint=args.fingerprint)
            if report is None:
                raise ValueError("no matching local quality report")
            print(render_report(report, args.format))
            return 0
        registry = load_quality_catalog(root, project=args.project, organization_config=args.organization_config,
                                        project_config=args.project_config)
        if command == "list":
            if args.format == "json":
                print(json.dumps({"gates": registry.gates, "profiles": registry.profiles}, indent=2))
            else:
                for gate in registry.gates.values():
                    print(f"{gate['id']} {gate['name']}")
                print("Profiles " + ", ".join(registry.profiles))
            return 0
        gate = registry.gates.get(args.gate.upper())
        if gate is None:
            raise ValueError("unknown quality gate")
        if args.format == "json":
            print(json.dumps(gate, indent=2))
        else:
            print(f"{gate['id']} {gate['name']}\n{gate['scope']}\nChecks " + ", ".join(gate["checks"]))
        return 0
    except (OSError, ValueError) as error:
        print(f"Quality check unavailable. {error}", file=sys.stderr)
        return 2
