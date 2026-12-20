"""Temporary loopback-only browser validation for the isolated, network-internal web service."""

import base64
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from . import runner_runtime as runner
from .distribution import resource_root
from .runtime_environment import marker, require
from .runtime_tunnel import pump

CHECKS = frozenset({"login", "menu", "action_list", "search", "form", "required", "create", "edit",
                    "activate", "retire", "terminal", "company", "access", "frontend"})


@contextmanager
def loopback(data):
    name = data["compose_project"]
    owner = data["owner"]
    docker = runner._docker()
    runner._read_owned(docker, name, owner)
    ids = runner._probe(docker + ["ps", "-q", "--no-trunc", "--filter", f"label=com.docker.compose.project={name}",
                                   "--filter", f"label=eoc.runner.owner={owner}", "--filter",
                                   "label=com.docker.compose.service=odoo"]).decode().strip()
    require(re.fullmatch("[0-9a-f]{64}", ids), "Expected one owned matrix web service.")
    # Run the same framed protocol at each end of a single Docker exec session.
    program = Path(__file__).with_name("runtime_tunnel.py").read_text(encoding="utf-8")
    command = docker + ["exec", "-i", ids, "/usr/bin/python3", "-c", program]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(32)
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env=runner._environment()) as child:
            def bridge():
                try:
                    pump(child.stdout, child.stdin, listener)
                except OSError:
                    child.terminate()

            thread = threading.Thread(target=bridge, daemon=True)
            thread.start()
            try:
                yield "http://127.0.0.1:" + str(listener.getsockname()[1])
            finally:
                child.kill()
                thread.join(timeout=12)


def check_browser(env, info, password):
    node = shutil.which("node")
    require(node and Path(node).is_absolute(), "Node.js is required for the optional browser adapter.")
    template = resource_root() / "templates/runtime-browser.cjs"
    require(template.is_file(), "The reviewed browser adapter is unavailable.")
    env.run("web-up", ["up", "-d", "--no-deps", "odoo"])
    count = env.data["browser_iterations"]
    require(type(count) is int and count in (1, 3, 5), "Invalid browser cohort size.")
    attempts = []
    with loopback(env.data) as base:
        mapped = mapped_references(env.data)
        identity = {key: env.data[key] for key in ("id", "version", "database", "revision")}
        for iteration in range(1, count + 1):
            settings = {"base": base, "password": password, "info": {**info, "mappedReferences": mapped},
                        "identity": identity, "iteration": iteration, "delay": iteration == 2}
            start = time.monotonic()
            try:
                result = _attempt(env, settings, node, template)
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, runner.RuntimeFailure) as exc:
                result = {"status": "FAIL", "iteration": iteration, "error": type(exc).__name__,
                          "timeout": isinstance(exc, subprocess.TimeoutExpired), "retries": 0}
            result["duration_s"] = round(time.monotonic() - start, 3)
            attempts.append(result)
            # Persist each independent attempt even when a later process is interrupted.
            env.data["stages"]["browser"] = {"status": "RUNNING", "attempts": attempts, "planned": count}
            env.persist()
            if result["status"] != "PASS":
                break
    return summarize(attempts, count)


def _attempt(env, settings, node, template):
    context = {**runner._environment(), "NODE_PATH": os.environ.get("NODE_PATH", "")}
    process = subprocess.run([node, str(template)], cwd=env.work, env=context, capture_output=True,
                             input=json.dumps(settings).encode(), timeout=env.limits.timeout, check=False)
    require(process.returncode == 0 and len(process.stdout) < 65536, "Browser adapter failed or is unavailable.")
    result = marker(process.stdout.decode(), "EOC_BROWSER ")
    values = result.get("checks")
    require(result.get("status") in {"PASS", "FAIL", "BLOCKED"} and isinstance(values, dict)
            and settings["password"] not in process.stdout.decode()
            and (result["status"] != "PASS" or (values == dict.fromkeys(CHECKS, True)
                 and all(value is True for value in values.values())
                 and result.get("addon_errors") == result.get("page_errors") == 0)),
            "Missing or inconsistent browser evidence.")
    for index, row in enumerate(result.get("states", [])):
        image = row.pop("image", None)
        if image:
            png = base64.b64decode(image, validate=True)
            require(png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) <= 24000 and index < 2,
                    "Invalid status screenshot.")
            path = env.folder / f"{env.data['id']}-{settings['iteration']}-{index}.png"
            with path.open("xb") as file:
                file.write(png)
            row["screenshot"] = {"name": path.name, "sha256": hashlib.sha256(png).hexdigest()}
    if result["status"] == "PASS":
        confirm_console(result, settings["identity"]["version"])
        confirm(result, settings)
    return assess(result, len(settings["info"]["mappedReferences"]))


def summarize(attempts, count):
    failed = next((item for item in attempts if item["status"] != "PASS"), None)
    complete = len(attempts) == count and len({r.get("reference") for r in attempts}) == count
    status = failed["status"] if failed else "PASS" if complete else "FAIL"
    summary = {**(failed or attempts[0]), "status": status, "planned": count, "attempts": attempts}
    if failed or not complete:
        summary["reason"] = "Incomplete browser cohort. Inspect the original attempt before any new execution."
    return summary


def confirm_console(result, version):
    # Check both live results and replayed receipts. A clean console is
    # insufficient when a registration-capable client never activated its worker.
    expected = 0 if version == "16.0" else 3
    require(type(result.get("worker_activations")) is int and result["worker_activations"] == expected,
            "Missing Odoo service worker activation evidence.")
    offline, push = ("MATCH", "LOCAL_CDP") if expected else ("NOT_APPLICABLE", "NOT_APPLICABLE")
    require(result.get("offline_cache") == offline and result.get("push_delivery") == push,
            "Missing offline fallback or local push evidence.")
    require(type(result.get("console_errors")) is int and result["console_errors"] == 0
            and result.get("error_categories") == {}, "Browser console errors or missing evidence.")


def confirm(result, settings):
    identity, iteration = settings["identity"], settings["iteration"]
    ref = f"UI-{identity['id']}-{iteration}"
    company = settings["info"]["company_ids"][0]
    require(result.get("iteration") == iteration and result.get("reference") == ref and result.get("retries") == 0
            and result.get("actions") == ["action_activate", "action_retire"]
            and not result.get("blocked_duplicate_or_wrong_target") and not result.get("timeout"),
            "Browser execution identity or dispatch mismatch.")
    first, second = result["saves"]
    pk = first["orm"]["id"]

    def observed(data, expected):
        return data["state"] == expected and data["id"] == pk and data["company"] == company

    require(type(pk) is int and pk > 0 and first["kind"] == "create" and second["kind"] == "edit"
            and first["method"] in ("create", "web_save") and second["method"] in ("write", "web_save")
            and first["orm"]["ms"] <= second["start_ms"]
            and all(observed(s["orm"], "draft") and s["outcome"] == "PASS"
            and s["start_ms"] <= s["response_ms"] <= s["orm"]["ms"] for s in (first, second))
            and result["draft"]["value"] == "draft", "Invalid saved draft.")
    last = result["draft"]["ms"]
    require(second["orm"]["ms"] <= result["draft"]["first_ms"] <= last, "Invalid draft observation time.")
    for row, (action, previous, expected) in zip(result["states"], (
        ("activate", "draft", "active"), ("retire", "active", "retired")
    ), strict=True):
        require(all(row[k] == v for k, v in identity.items()) and row["record_id"] == pk and row["reference"] == ref
                and row["model"] == "eoc.matrix.asset" and row["company"] == company and row["role"] == "operator"
                and row["method"] == "action_" + action and row["action"] == action
                and row["expected"] == expected and row["previous"] == previous and row["outcome"] == "PASS"
                and row["result"] == "PASS" and observed(row["prior_orm"], previous)
                and observed(row["orm"], expected) and observed(row["final_orm"], expected)
                and all(row[key]["value"] == expected for key in ("rendered", "reload", "reopen"))
                and row["beforeReload"] == row["persisted"] == row["reopened"] == expected,
                "Browser identity, RPC or persistent state mismatch.")
        times = [last, row["start_ms"], row["prior_orm"]["ms"], row["intercepted_ms"], row["sent_ms"],
                 row["response_ms"], row["orm"]["ms"]]
        for key in ("rendered", "reload", "reopen"):
            times.extend([row[key]["first_ms"], row[key]["ms"]])
        times.extend([row["final_orm"]["ms"], row["end_ms"]])
        require(times == sorted(times), "Lifecycle events are out of order.")
        if identity["version"] in ("17.0", "18.0"):
            require(row["frames"] == 4, "Missing status bar layout evidence.")
        if settings["delay"] and action == "activate":
            require(row["sent_ms"] <= row["held_ms"] < row["released_ms"] <= row["response_ms"]
                    and row["released_ms"] - row["held_ms"] >= 340, "Delay not observed.")
        last = row["end_ms"]
    require(result["negative"]["denied"] is True and observed(result["negative"]["orm"], "retired")
            and result["negative"]["orm"]["ms"] >= last and company != settings["info"]["company_ids"][1]
            and result["company"] == {"east": company, "west": settings["info"]["company_ids"][1],
                                     "east_hidden": True, "west_visible": True}, "Negative or company outcome missing.")


def mapped_references(data):
    transfers = data["stages"]["transfer"].get("directions", {})
    prefixes = [item["reference_prefix"] for item in transfers.values() if item["status"] == "PASS"]
    require(all(re.fullmatch(r"MAP-[0-9]{3}-", prefix) for prefix in prefixes)
            and len(set(prefixes)) == len(prefixes), "Invalid import namespace.")
    return [prefix + "MAT-01" for prefix in prefixes]


def assess(result, mapped_count):
    if result["status"] != "PASS":
        return result
    total = mapped_count + 1
    require(result.get("search") == {"original": 1, "observed": total, "expected": total},
            "Missing original or mapped search results.")
    states = result.get("states")
    require(isinstance(states, list) and len(states) == 2 and all(
        isinstance(row, dict) and row.get("expected") == row.get("persisted") == expected
        and row.get("beforeReload") in ("draft", "active", "retired", "unresolved")
        for row, expected in zip(states, ("active", "retired"), strict=True)
    ), "Incomplete or inconsistent browser lifecycle.")
    stale = [row["expected"] for row in states if row["beforeReload"] != row["expected"]]
    if stale:
        return {**result, "status": "PARTIAL", "persisted_state": "PASS", "immediate_badge": "PARTIAL",
                "reason": "State verified after reload only for " + ", ".join(stale) + "."}
    return {**result, "persisted_state": "PASS", "immediate_badge": "PASS"}
