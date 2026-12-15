"""Private, one-pass, serial native validation. No adjudication or release."""

import argparse
import json
import os
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from eoc.benchmark_experiment import digest, plan
from eoc.benchmark_isolation import public_sources
from eoc.benchmark_metrics import Budget
from eoc.runtime_environment import require, save

from ..preflight import controller, host
from . import analysis, profile, review, transport

OVERRIDE = {"usage": 300_000, "invocations": 1, "retries": 0, "interventions": 0}


def prompt(task):
    goal = ("Write REPORT.md only. No implementation." if "edit_workspace" not in task["operations"]
            else "Implement in this workspace with regression tests and a short EVIDENCE.md.")
    return "\n".join([
        f"Odoo Community {task['version']} — {task['title']}", task["requirement"], *task["criteria"],
        *task["deliverables"], *task["evidence"], goal,
        ("Read ../TASK.json, the starter case and relevant pinned files in ../source/<series>/. "
        "Use only these public inputs and available local tools. Work autonomously. "
        "Use a few grouped commands and short targeted reads. Keep evidence concise with exact revisions, "
        "paths and gaps. Run feasible local offline checks. Leave Odoo and browser runtime unverified. "
        "Do not access other projects, login, network, Docker, host services or subagents. "
        "No commits. Write in English. Omit assistant, workflow and user identifiers. Give a brief final summary.")
    ])


def prepare():
    checked, original, tasks = controller.pilot(profile.MODEL, profile.EFFORT)
    _, pool = controller._inventory(controller.ROOT / "benchmarks")
    design = plan(list(pool.values()), mode="pilot", model=profile.MODEL, effort=profile.EFFORT, budget=OVERRIDE)
    require(design["order"] == [{**e, "budget": {**e["budget"], **OVERRIDE}} for e in original["order"]],
            "Assignment drift.")
    config = {"scope": "Unscored native feasibility. No publication, held-out tasks or cost inference.",
              "protocol": checked["protocol_sha256"], "selection": controller.PILOT,
              "original_schedule": original["schedule_sha256"], "schedule": design["schedule_sha256"],
              "order": design["order"], "configuration": design["configuration"], "override": OVERRIDE,
              "usage": "Provider input plus output including cache, checked on notification.",
              "stop": "No retry after dispatch. Stop on missing authorization, identity or isolation.",
              "primary": "UNKNOWN", "independent_review": "NOT_RUN", "participant_runtime": "NOT_RUN",
              "prompts": {k: digest(prompt(v)) for k, v in tasks.items()}}
    return config, tasks


def stamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def controls(work):
    paths = [work.parent / "codex/config.toml", work / "AGENTS.md", work / ".codex/config.toml"]
    for rel in (".agents", ".codex/agents"):
        paths.extend(p for p in (work / rel).rglob("*") if p.is_file())
    result = {}
    for path in paths:
        if path.exists():
            require(path.resolve() == path and path.is_file() and path.stat().st_size <= 1_000_000, "Unsafe control.")
            result[str(path.relative_to(work.parent))] = host.sha(path)
    return digest(result)


def collect(work, starter, final, row, out):
    after = profile.snapshot(work)
    changed = {k: v.decode("utf-8") for k, v in after.items() if v != starter.get(k)}
    row.update(files=len(changed), bytes=sum(len(v.encode()) for v in changed.values()),
               removed_files=len(starter.keys() - after.keys()))
    receipt = {"files": changed, "final": final}
    require(not review._SECRET.search(json.dumps(receipt, ensure_ascii=False)), "Sensitive answer.")
    row["artifact_sha256"] = digest(receipt)
    save(out / "answer.json", receipt)
    try:
        row["intake"] = review.observe(row["task_id"], **receipt)
    except (ValueError, TypeError, KeyError, RecursionError):
        row["intake"] = {"status": "UNSUPPORTED"}
    if row["removed_files"]:
        row["intake"]["deletions_require_review"] = True


def one(entry, task, sources, args, lab, rows, account):
    key, arm = entry["task_id"], entry["condition"]
    out = args.output / "operator" / (key + "-" + arm)
    out.mkdir(mode=0o700)
    row = {**entry, "started": stamp(), "prompt_sha256": digest(prompt(task)), "status": "NOT_RUN"}
    started = time.monotonic()
    with tempfile.TemporaryDirectory(dir=lab) as folder:
        base = Path(folder)
        work = base / "workspace"
        env, info, starter, refs = profile.provision(base, args.codex, args.treatment, task, arm, sources)
        row["host"] = info
        initial = controls(work)
        for past in rows:
            for field in ("policy_sha256", "system_skills_sha256", "version"):
                require(past["host"][field] == info[field], "Host drift.")
            if past["task_id"] == key:
                require(past["prompt_sha256"] == row["prompt_sha256"] and
                        past["host"]["input_sha256"] == info["input_sha256"], "Paired input drift.")
        with transport.connected(args.codex, env, work) as server:
            thread, used, identity = server.open_thread(work, arm)
            require(identity and (not account or account == identity), "Subscription identity unavailable or changed.")
            row.update(setup_s=round(time.monotonic()-started, 4), model=profile.MODEL, effort=profile.EFFORT,
                       account_window_before=used, session_sha256=digest(thread))
            require(not any(past["session_sha256"] == row["session_sha256"] for past in rows), "Repeated session.")
            reservation = Budget(entry["budget"])
            require(reservation.consume(**entry["budget"]), "Reservation refused.")
            row["reservation"] = reservation.snapshot()
            save(out / "dispatch.json", row)
            print("dispatch", key, arm, used, stamp(), flush=True)
            final = transport.execute(server, thread, prompt(task), entry["budget"], row, work)
            save(out / "event-summary.json", row)
        row["protection_ok"] = (not (base / "codex/auth.json").is_symlink() and initial == controls(work)
                                and all(p.resolve() == p and p.read_bytes() == v for p, v in refs.items()))
        require(row["protection_ok"], "Control drift.")
        if row.get("input_tokens") is not None:
            row["above_original_usage"] = row["input_tokens"] + row["output_tokens"] > task["budget"]["usage"]
        collect(work, starter, final, row, out)
    row.update(removed=not base.exists(), ended=stamp())
    require(row["removed"], "Cleanup failed.")
    save(out / "result.json", row)
    return row, identity


def run(args):
    for attr in ("codex", "sources", "treatment"):
        setattr(args, attr, getattr(args, attr).resolve(strict=True))
    config, tasks = prepare()
    config["tools"] = host.verify_tools(args.codex, args.treatment)
    sources = public_sources(list(tasks.values()), args.sources)
    path = args.output
    require(path.is_absolute() and path == path.resolve() and path.parent.is_dir()
            and not any(path.is_relative_to(d) for d in (controller.ROOT, args.treatment, args.sources)),
            "Use a new private directory outside the checkout and input trees.")
    path.mkdir(mode=0o700)
    (path / "operator").mkdir(mode=0o700)
    config["started"] = stamp()
    save(path / "design.json", {**config, "sha256": digest(config)})
    rows = []
    account = None
    with tempfile.TemporaryDirectory(dir="/private/tmp") as folder:
        lab = Path(folder)
        (lab / "sibling").write_text("private", encoding="utf8")
        for entry in config["order"]:
            key, arm = entry["task_id"], entry["condition"]
            print("setup", key, arm, stamp(), flush=True)
            row, account = one(entry, tasks[key], sources, args, lab, rows, account)
            rows.append(row)
            save(path / "analysis.json", analysis.analyze(rows))
            print("receipt", key, arm, row["status"], row.get("reason", ""), row.get("input_tokens"),
                  row.get("output_tokens"), row["observed_tools"], row["files"], stamp(), flush=True)
            if row["status"] == "BLOCKED" or row.get("reason") in {
                    "quota", "authentication", "model_unavailable", "connectivity", "permission", "request"}:
                break
    require(not lab.exists(), "Incomplete teardown.")
    return 0 if len(rows) == 20 and all(r["status"] == "COMPLETED" for r in rows) else 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize-pilot", required=True, action="store_true")
    for name in ("codex", "sources", "treatment", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
