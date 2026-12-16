"""Reconcile a private study offline. No provider call, execution of submissions or scoring."""

import argparse
import csv
import json
import os
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from eoc.benchmark_experiment import digest
from eoc.distribution import resource_root
from eoc.runtime_environment import require, save
from eoc.target_selection import agents_for
from eoc.workflow_catalog import load_workflow_catalog

from ..preflight import host
from . import analysis, profile, review, run

IDENTIFIER = re.compile("[0-9a-f]{64}")
COLUMNS = ("task_id", "condition", "version", "status", "elapsed_s", "setup_s", "input_tokens",
           "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "above_original_usage",
           "tools", "failed_tools", "files", "bytes", "reason")


def read_json(file):
    require(file.is_file() and file.resolve() == file and file.stat().st_nlink == 1 and
            file.stat().st_uid == os.getuid() and not file.stat().st_mode & 0o077
            and file.stat().st_size <= 32_000_000, "Expected a private regular receipt.")
    return json.loads(file.read_bytes())


def verify_inventory(info, arm, version, edition):
    require(arm in ("A", "B"), "Unknown condition.")
    expected = (0, 0, 0)
    if arm == "B":
        catalog = agents_for(load_workflow_catalog(resource_root()).agents, version, edition)
        skills = sum(s.applies(version, edition) for s in catalog.skills.skills.values())
        roles = sum(a.applies(version, edition) for a in catalog.agents.values())
        expected = (skills, roles, 33)
    require((info["project_skills"], info["roles"], info["mcp_tools"]) ==
            (info["expected_skills"], info["expected_roles"], info["expected_tools"]) == expected,
            "Host inventory mismatch.")


def timing_gap(row):
    """Expose suspended clocks or slow teardown without inferring the cause."""
    seconds = (datetime.fromisoformat(row["ended"]) - datetime.fromisoformat(row["started"])).total_seconds()
    return round(seconds - row["setup_s"] - row["elapsed_s"], 3)


def verify_result(row, entry, task, answer):
    arm = entry["condition"]
    require(all(row[k] == value for k, value in entry.items()) and row["prompt_sha256"] == digest(run.prompt(task))
            and row["model"] == profile.MODEL and row["effort"] == profile.EFFORT, "Assignment mismatch.")
    info = row["host"]
    verify_inventory(info, arm, task["version"], task["edition"])
    require(info["status"] == "PASS" and info["version"] == "codex-cli 0.166.0" and info["checks"]
            and all(v is True for v in info["checks"].values())
            and info["denied_reads"] >= 8 and info["immutable_files"] > 1, "Host profile mismatch.")
    require(IDENTIFIER.fullmatch(row["session_sha256"]) and row["protection_ok"] is True and row["removed"] is True
            and row["invocations"] == 1 and 0 <= row["account_window_before"] < 99, "Session boundary mismatch.")
    require(set(answer) == {"files", "final"} and digest(answer) == row["artifact_sha256"]
            and len(answer["files"]) == row["files"]
            and sum(len(t.encode()) for t in answer["files"].values()) == row["bytes"], "Artifact mismatch.")
    limits = entry["budget"]
    reservation = row["reservation"]
    require(reservation["used"] == reservation["limits"] == limits and not reservation["exhausted"]
            and reservation["status"] == "PASS", "Reservation mismatch.")
    if row["status"] == "COMPLETED":
        require(row["turn_started"] is True and row["terminal"] is True and row["usage_updates"] > 0
                and not row["interrupt_requested"] and answer["final"].strip()
                and row["elapsed_s"] <= limits["seconds"] and row["tools"] <= limits["tools"]
                and row["workspace_peak_bytes"] <= limits["storage_mb"] * 1024**2
                and sum(row["tool_types"].values()) == row["observed_tools"] == row["tools"]
                and row["input_tokens"] + row["output_tokens"] <= limits["usage"], "Incomplete attempt.")
    if row.get("input_tokens") is not None:
        require(row["above_original_usage"] == (row["input_tokens"] + row["output_tokens"] > task["budget"]["usage"]),
                "Original usage comparison mismatch.")
    observed = review.observe(task["id"], **answer)
    if row["removed_files"]:
        observed["deletions_require_review"] = True
    require(observed == row["intake"], "Static observation drift.")


def reconcile(study):
    config, tasks = run.prepare()
    design = read_json(study / "design.json")
    recorded = design.pop("sha256")
    require(recorded == digest(design) and all(design[k] == v for k, v in config.items())
            and design["tools"]["binary_sha256"] == host.BINARY_SHA
            and design["tools"]["inventory_sha256"] == host.INVENTORY_SHA
            and design["tools"]["modules_sha256"] == host.MODULES_SHA, "Design drift.")
    rows, pairs, files = [], {}, {}
    pending = []
    end = datetime.fromisoformat(design["started"])
    for entry in config["order"]:
        key, arm = entry["task_id"], entry["condition"]
        directory = study / "operator" / (key + "-" + arm)
        if not (directory / "result.json").exists():
            if directory.exists():
                pending.append({"task_id": key, "condition": arm,
                                "dispatch_recorded": (directory / "dispatch.json").exists()})
            continue
        require(len(rows) == config["order"].index(entry), "Skipped assignment.")
        data = {name: read_json(directory / f"{name}.json") for name in
                ("dispatch", "event-summary", "result", "answer")}
        row, answer = data["result"], data["answer"]
        require(data["dispatch"]["status"] == "NOT_RUN" and
                all(row[k] == v for k, v in data["dispatch"].items() if k != "status") and
                all(row[k] == v for k, v in data["event-summary"].items()), "Receipt drift.")
        verify_result(row, entry, tasks[key], answer)
        require(end <= datetime.fromisoformat(row["started"]) <= datetime.fromisoformat(row["ended"]),
                "Nonserial timing.")
        end = datetime.fromisoformat(row["ended"])
        for prior in rows:
            require(prior["session_sha256"] != row["session_sha256"], "Reused session.")
            for field in ("policy_sha256", "system_skills_sha256", "version"):
                require(row["host"][field] == prior["host"][field], "Host drift.")
            if prior["task_id"] == key:
                require(row["host"]["input_sha256"] == prior["host"]["input_sha256"], "Paired inputs differ.")
        rows.append(row)
        for name in data:
            file = directory / f"{name}.json"
            files[file.relative_to(study).as_posix()] = host.sha(file)
        if answer["files"] or answer["final"]:
            pairs.setdefault(key, {})[arm] = answer
    report = analysis.analyze(rows)
    if rows:
        require(report == read_json(study / "analysis.json"), "Analysis drift.")
    info = {"design_sha256": recorded, "receipts": files, "completed_receipts": len(rows),
            "pending": pending, "status": report["status"], "review": "NOT_RUN", "runtime": "NOT_RUN",
            "distinct_sessions": len({r["session_sha256"] for r in rows}),
            "timing_flags": [{"task_id": r["task_id"], "condition": r["condition"],
                              "unaccounted_wall_seconds": gap}
                             for r in rows if abs(gap := timing_gap(r)) > 10],
            "pairs_with_artifacts": sum(len(items) == 2 for items in pairs.values())}
    info["arms"] = {}
    for arm in "AB":
        group = [r for r in rows if r["condition"] == arm]
        info["arms"][arm] = {
            "tool_types": dict(sum((Counter(r["tool_types"]) for r in group), Counter())),
            "over_original_usage": [r["task_id"] for r in group if r.get("above_original_usage")],
            "static": dict(Counter(r["intake"]["status"] for r in group)),
            "checks": {k: sum(r["intake"]["checks"].get(k) is True for r in group)
                       for k in ("relative_source_mentioned", "revision_mentioned", "tests_identified")},
        }
    return info, rows, pairs, report


def export(study, out):
    info, rows, pairs, report = reconcile(study)
    require(not out.resolve().is_relative_to(study) and not out.resolve().is_relative_to(run.controller.ROOT),
            "Select a separate private directory.")
    out.mkdir(mode=0o700)
    save(out / "audit.json", info)
    save(out / "analysis.json", report)
    with (out / "measurements.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    for folder in ("keys", "packets"):
        (out / folder).mkdir(mode=0o700)
    for task_id, items in pairs.items():
        packet, key = review.packets(task_id, items)
        save(out / "keys" / f"{task_id}.json", key)
        save(out / "packets" / f"{task_id}.json", packet)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    result = export(args.study.resolve(strict=True), args.output)
    print(result["status"], result["completed_receipts"])
    raise SystemExit(0 if result["status"] == "COMPLETE" else 3)
