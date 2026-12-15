"""Structured local runner CLI. The operator alone invokes authorization and execution."""

import json
import sqlite3
from pathlib import Path

from .local_runner import Runner
from .rules import read_json
from .runner_contract import PROFILES, REQUEST_OPERATIONS, validate_result
from .runner_runtime import preflight


def add_runner_parsers(groups):
    group = groups.add_parser("runner", help="Validate reviewed addons in an isolated local environment")
    commands = group.add_subparsers(dest="runner_command", required=True)

    def project_command(name, help_text, *, request_id=False):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--project", required=True, type=Path)
        if request_id:
            command.add_argument("request_id")
        return command

    command = project_command("request", "Create a scoped structured execution request")
    command.add_argument("--module", required=True)
    command.add_argument("--run", required=True, dest="run_id")
    command.add_argument("--stage", required=True, dest="stage_id")
    command.add_argument("--profile", default="standard", choices=sorted(PROFILES))
    command.add_argument("--operation", choices=sorted(REQUEST_OPERATIONS))
    command.add_argument("--proposal-artifact", help="Current native QA proposal artifact ID")
    command.add_argument("--ttl", default=1800, type=int, help="Request lifetime in seconds, at most 3600")

    command = project_command("register", "Register a portable request that carries no execution authority")
    command.add_argument("file", type=Path)
    command = project_command("authorize", "Allow execution of one reviewed request", request_id=True)
    command.add_argument("--expected-digest", required=True, help="Exact reviewed addon SHA-256")
    command.add_argument("--source-root", type=Path, help="Operator-selected pinned public Community source tree")
    command.add_argument("--source-git", type=Path, help="Operator-selected local Git cache containing the source commit")
    project_command("execute", "Run one authorized request", request_id=True)
    project_command("status", "Read request state and audit events", request_id=True)
    project_command("results", "Collect verified structured test results", request_id=True)
    project_command("cleanup", "Reconcile owned Docker resources and recover an interrupted request", request_id=True)
    command = project_command("verify-result", "Compare a portable result with its authoritative local record", request_id=True)
    command.add_argument("file", type=Path)
    commands.add_parser("preflight", help="Check local Docker and the pinned cached images")


def _read(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("runner input must be a bounded regular JSON file")
    return read_json(path.read_text(encoding="utf-8"))


def run_runner_cli(args):
    command = args.runner_command
    try:
        if command == "preflight":
            result = {"status": "PASS", "environment": preflight()}
        else:
            runner = Runner(args.root, args.project)
            identifier = getattr(args, "request_id", None)
            if command == "request":
                result = runner.request(module=args.module, profile=args.profile, run_id=args.run_id,
                                        stage_id=args.stage_id, operation=args.operation, ttl=args.ttl, proposal_artifact=args.proposal_artifact)
            elif command == "register":
                result = runner.register(_read(args.file))
            elif command == "authorize":
                result = runner.authorize(identifier, expected_digest=args.expected_digest,
                                          source_root=args.source_root, source_git=args.source_git)
            elif command == "verify-result":
                authoritative = runner.results(identifier)
                supplied = validate_result(runner.status(identifier)["request"], _read(args.file))
                if authoritative != supplied:
                    raise ValueError("supplied result differs from the trusted local result")
                result = {"status": authoritative["status"], "result_digest": authoritative["result_digest"]}
            else:
                result = getattr(runner, command)(identifier)
    except (KeyError, OSError, TypeError, ValueError, sqlite3.Error) as error:
        message = str(error) if isinstance(error, ValueError) else "Local runner state or input could not be read safely"
        print(json.dumps({"status": "BLOCKED", "reason": message}, sort_keys=True))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result.get("status", "PASS") == "PASS" else 1
